"""Bounded local renderer, encoder, and media verifier. Run only through pipeline/CLI."""
from contextvars import ContextVar
from fractions import Fraction
import json
from math import ceil, sqrt
from pathlib import Path
import shutil
from statistics import mean
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from . import pipeline as p
from . import observability as obs
from . import scene_sandbox
from .formats import stage_size

BG = '0x141920'
STAGE_DEADLINE = ContextVar('stage_deadline', default=None)


class StageBudgetExceeded(RuntimeError):
    pass


def remaining_budget():
    deadline = STAGE_DEADLINE.get()
    if deadline is None:
        return float('inf')
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise StageBudgetExceeded
    return remaining


def run(argv, *, tool, capture=False, timeout=120, env=None):
    print('RUN', tool if env is not None else list(map(str, argv)), flush=True)
    remaining = remaining_budget()
    started = time.monotonic()
    limit = min(timeout, remaining)
    obs.mark('dependency_started', tool=tool, timeout_seconds=round(limit, 3))
    try:
        r = subprocess.run(list(map(str, argv)), stdin=subprocess.DEVNULL, check=False,
                           capture_output=capture, text=capture, timeout=limit,
                           cwd='/' if env is not None else None,
                           env=env if env is not None else p.render_env())
    except subprocess.TimeoutExpired as exc:
        obs.mark('dependency_finished', tool=tool,
                 outcome='stage_budget' if remaining <= timeout else 'timeout',
                 duration_ms=round((time.monotonic() - started) * 1000))
        if remaining <= timeout:
            raise StageBudgetExceeded from exc
        raise
    except OSError as exc:
        obs.mark('dependency_finished', tool=tool, outcome=obs.error_kind(exc),
                 duration_ms=round((time.monotonic() - started) * 1000))
        raise
    obs.mark('dependency_finished', tool=tool, outcome='exit', returncode=r.returncode,
             duration_ms=round((time.monotonic() - started) * 1000))
    if r.returncode:
        suffix = ': ' + r.stderr[-850:].strip() if capture else '; see run.log'
        raise RuntimeError(f'{Path(argv[0]).name} exited {r.returncode}' + suffix)
    return r.stdout if capture else None


def ff(bins, *args, capture=False, timeout=600):
    return run([bins['ffmpeg'], '-nostdin', '-hide_banner', '-v', 'error', '-xerror', *args], tool='ffmpeg',
               capture=capture, timeout=timeout)


def hashes(bins, clip):
    lines = ff(bins, '-i', clip, '-map', '0:v:0', '-threads', '1', '-f', 'framemd5', '-', capture=True).splitlines()
    return [line.rsplit(',', 1)[1].strip() for line in lines if line and not line.startswith('#')]


def fast_start(path):
    total = path.stat().st_size
    found = []
    with path.open('rb') as f:
        pos = 0
        while pos < total:
            f.seek(pos)
            header = f.read(8)
            if len(header) != 8:
                return False
            size, kind = struct.unpack('>I4s', header)
            minimum = 8
            if size == 1:
                buf = f.read(8)
                if len(buf) != 8:
                    return False
                size, minimum = struct.unpack('>Q', buf)[0], 16
            if size == 0:
                size = total - pos
            if size < minimum or pos + size > total:
                return False
            found.append(kind)
            pos += size
    return b'moov' in found and b'mdat' in found and found.index(b'moov') < found.index(b'mdat')


VIDEO_FORMATS = {
    'h264': ('.mp4', 'mov,mp4,m4a,3gp,3g2,mj2', ('yuv420p',), 'High'),
    # FFmpeg's ProRes decoder expands 4444 to 12-bit planes on newer builds.
    'prores': ('.mov', 'mov,mp4,m4a,3gp,3g2,mj2', ('yuva444p10le', 'yuva444p12le'), '4444'),
    'vp9': ('.webm', 'matroska,webm', ('yuva420p',), 'Profile 0'),
}


def verify_video(bins, path, count, size, fps, *, codec='h264'):
    suffix, container, pixel_formats, profile = VIDEO_FORMATS[codec]
    # The native VP9 decoder ignores WebM's alpha layer.
    decoder = ['-codec:v', 'libvpx-vp9'] if codec == 'vp9' else []
    cmd = [bins['ffprobe'], '-v', 'error', *decoder, '-show_streams', '-show_frames', '-show_entries',
           'stream=codec_type,codec_name,profile,width,height,pix_fmt,avg_frame_rate,duration_ts,time_base,'
           'sample_aspect_ratio,color_range,color_space,color_transfer,color_primaries:stream_side_data=rotation:'
           'stream_tags=alpha_mode:frame=best_effort_timestamp:format=format_name,duration:format_tags=major_brand',
           '-of', 'json', path]
    data = json.loads(run(cmd, tool='ffprobe', capture=True, timeout=300))
    fmt = data['format']
    if path.suffix != suffix or fmt['format_name'] != container:
        raise ValueError(f'Expected a {suffix} video container')
    if codec in ('h264', 'prores') and (fmt.get('tags', {}).get('major_brand') == 'qt  ') != (codec == 'prores'):
        raise ValueError(f'Unexpected QuickTime brand for {suffix}')
    streams = data['streams']
    if len(streams) != 1 or streams[0]['codec_type'] != 'video':
        raise ValueError('Expected one silent video stream')
    s = streams[0]
    expected = dict(codec_name=codec, profile=profile, width=size[0], height=size[1],
                    avg_frame_rate=f'{fps}/1', sample_aspect_ratio='1:1')
    if codec == 'h264':
        expected.update(color_range='tv', color_space='bt709', color_transfer='bt709', color_primaries='bt709')
    for k, v in expected.items():
        if s.get(k) != v:
            raise ValueError(f'Unexpected video {k}: {s.get(k)!r} != {v!r}')
    if s.get('pix_fmt') not in pixel_formats:
        raise ValueError(f'Unexpected {codec} pixel format: {s.get("pix_fmt")!r}')
    if codec == 'vp9' and s.get('tags', {}).get('alpha_mode') != '1':
        raise ValueError('WebM is missing its alpha layer')
    tick = Fraction(s['time_base'])
    step = Fraction(1, fps) / tick
    timestamps = [int(f['best_effort_timestamp']) for f in data['frames']]
    # WebM timestamps are rounded to milliseconds by the muxer.
    tolerance = Fraction(1, 2) if codec == 'vp9' else 0
    if len(timestamps) != count or any(abs(t - i * step) > tolerance for i, t in enumerate(timestamps)):
        raise ValueError('Unexpected frame count or cadence')
    duration = Fraction(fmt['duration']) if codec == 'vp9' else int(s['duration_ts']) * tick
    if abs(duration - Fraction(count, fps)) > (tick if codec == 'vp9' else 0) or \
            any(d.get('rotation', 0) for d in s.get('side_data_list', [])):
        raise ValueError('Video timing or orientation check failed')
    info = {'frames': count, 'duration_seconds': float(duration), 'fps': fps, 'width': size[0], 'height': size[1],
            'codec': codec, 'profile': profile, 'pixel_format': s['pix_fmt'], 'silent': True, 'size_bytes': path.stat().st_size}
    if codec == 'h264':
        if not fast_start(path):
            raise ValueError('MP4 fast-start check failed')
        info.update(color='bt709/tv', fast_start=True)
    return info


def frame_paths(stage, count, size, *, transparent=False):
    files = stage / 'frames'
    expect = [files / f'frame-{f:04d}.png' for f in range(1, count + 1)]
    if set(files.glob('*.png')) != set(expect):
        raise ValueError('Numbered PNG sequence is incomplete or contains unexpected plates')
    color_type = 6 if transparent else 2
    for path in expect:
        with path.open('rb') as f:
            header = f.read(26)
        if len(header) != 26 or header[:16] != b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' or struct.unpack('>II', header[16:24]) != size:
            raise ValueError(f'Not a PNG plate of the required size: {path.name}')
        if header[25] != color_type:
            raise ValueError(f'{path.name}: expected {"RGBA" if transparent else "RGB"} PNG (color type {color_type}), found {header[25]}')
    return expect


THUMB = "scale='if(gte(iw,ih),400,-2)':'if(gte(iw,ih),-2,400)'"
# Boards stay within 280-1568 px per side so vision judges (e.g. Jev) accept them as they are.
FIT = "scale='min(iw,1560)':'min(ih,1560)':force_original_aspect_ratio=decrease,pad='max(iw,280)':'max(ih,280)':(ow-iw)/2:(oh-ih)/2:color={color}"


def checkerboard(source, output, index, *, tail=''):
    """Overlay a scaled RGBA tile on 32 px checker cells."""
    shade = '58+18*mod(floor(X/32)+floor(Y/32),2)'
    return (f'{source}format=rgba,split[fg{index}][seed{index}];'
            f"[seed{index}]format=gbrp,geq=r='{shade}':g='{shade}':b='{shade}'[bg{index}];"
            f'[bg{index}][fg{index}]overlay=shortest=1:format=rgb:alpha=straight{tail}{output}')


def strip(bins, paths, target, height=360, *, matte=None):
    """Side-by-side images scaled to one height."""
    flags = [token for path in paths for token in ('-i', path)]
    fit = FIT.format(color=matte or BG)
    scale = f'scale=-2:{height},setsar=1'
    tiles = [checkerboard(f'[{i}:v]{scale},', f'[t{i}]', i) if matte else f'[{i}:v]{scale}[t{i}]'
             for i in range(len(paths))]
    stack = ''.join(f'[t{i}]' for i in range(len(paths)))
    stack += f'hstack=inputs={len(paths)}' if len(paths) > 1 else 'null'
    chain = ';'.join([*tiles, f'{stack},{fit}'])
    ff(bins, *flags, '-filter_complex_threads', '1', '-filter_complex', chain, '-frames:v', '1', '-update', '1', target)


def reference_tiles(bins, pairs, target, cols, width, height, suffix, matte):
    flags, filters = [], []
    color = matte or BG
    cell_w, cell_h = 2 * width + 24, height + 12
    scale = f'scale={width}:{height}:force_original_aspect_ratio=decrease'
    pad = f',pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color={color},setsar=1'
    for i, pair in enumerate(pairs):
        flags.extend(('-i', pair['reference_path'], '-i', pair['frame_path']))
        for index, label in ((2 * i, f'[r{i}]'), (2 * i + 1, f'[f{i}]')):
            source = f'[{index}:v]{scale}'
            filters.append(checkerboard(source + ',', label, index, tail=pad) if matte else source + pad + label)
        filters.append(f'[r{i}][f{i}]hstack=inputs=2,pad=iw+24:ih+12:12:6:color={color}[p{i}]')
    if len(pairs) == 1:
        filters.append(f'[p0]{suffix}')
    else:
        layout = '|'.join(f'{(i % cols) * cell_w}_{(i // cols) * cell_h}' for i in range(len(pairs)))
        pieces = ''.join(f'[p{i}]' for i in range(len(pairs)))
        filters.append(f'{pieces}xstack=inputs={len(pairs)}:layout={layout}:fill={color},{suffix}')
    ff(bins, *flags, '-filter_complex_threads', '1', '-filter_complex', ';'.join(filters),
       '-frames:v', '1', '-update', '1', target)


def reference_board(bins, pairs, target, *, matte=None):
    """Place every reference beside its nearest render frame, within the vision board dimensions."""
    color = matte or BG
    fit = FIT.format(color=color)
    if len(pairs) <= 16:
        reference_tiles(bins, pairs, target, 2, 300, 168, fit, matte)
        return
    cols = max(3, ceil(sqrt(len(pairs) / 3.5)))
    rows = ceil(len(pairs) / cols)
    width = (1560 // cols - 24) // 4 * 2
    height = (min(width * 9 // 16, 1560 // rows - 12)) // 2 * 2
    board_width = cols * (2 * width + 24)
    with TemporaryDirectory(prefix='.reference-rows-', dir=target.parent) as temp:
        strips = [Path(temp) / f'row-{row:03d}.png' for row in range(rows)]
        for row, strip in enumerate(strips):
            tiles = pairs[row * cols:(row + 1) * cols]
            reference_tiles(bins, tiles, strip, cols, width, height, f'pad={board_width}:ih:0:0:color={color}', matte)
        flags = [arg for strip in strips for arg in ('-i', strip)]
        inputs = ''.join(f'[{i}:v]' for i in range(rows))
        ff(bins, *flags, '-filter_complex_threads', '1', '-filter_complex', f'{inputs}vstack=inputs={rows},{fit}',
           '-frames:v', '1', '-update', '1', target)


def plate_input(stage, fps):
    return ('-framerate', str(fps), '-start_number', '1', '-i', stage / 'frames' / 'frame-%04d.png')


def encode(bins, stage, count, fps, size, target, *, matte=None):
    part = stage / ('.encoding-' + target.name)
    video_filter = ('scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p,setsar=1,'
                    'setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv')
    filters = ('-vf', video_filter, '-map', '0:v:0')
    if matte:
        w, h = size
        graph = (f'color=c={matte}:s={w}x{h}:r={fps},format=rgb24[matte];'
                 f'[matte][0:v]overlay=shortest=1:format=rgb:alpha=straight,{video_filter}[video]')
        filters = ('-filter_complex', graph, '-map', '[video]')
    ff(bins, *plate_input(stage, fps), *filters, '-frames:v', str(count), '-an', '-fps_mode', 'cfr',
       '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'medium', '-crf', '17', '-g', str(fps * 2),
       '-movflags', '+faststart', part, timeout=3600)
    info = verify_video(bins, part, count, size, fps)
    part.replace(target)
    return info


def encode_extra(bins, stage, count, fps, size, codec, *, transparent):
    if codec == 'prores':
        target = stage / 'master.mov'
        # Premultiply in RGB at the master plate precision before converting to 10-bit ProRes input.
        filters = 'format=gbrap16le,premultiply=inplace=1,setsar=1' if transparent else 'setsar=1'
        options = ('-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le')
    else:
        target = stage / 'master.webm'
        filters = 'setsar=1'
        options = ('-c:v', 'libvpx-vp9', '-pix_fmt', 'yuva420p', '-auto-alt-ref', '0', '-b:v', '0', '-crf', '30')
    part = stage / ('.encoding-' + target.name)
    ff(bins, *plate_input(stage, fps), '-frames:v', str(count), '-vf', filters, *options, '-an', part, timeout=3600)
    info = verify_video(bins, part, count, size, fps, codec=codec)
    part.replace(target)
    return info


def export(bins, stage, brief, kind):
    fps = brief['fps']
    count = fps * brief['seconds']
    size = stage_size(brief, kind)
    transparent = brief['transparent']
    matte = '0x' + brief['matte'][1:] if transparent else None
    color = matte or BG
    fit = FIT.format(color=color)
    frames = frame_paths(stage, count + (1 if brief['loop'] else 0), size, transparent=transparent)
    clip = stage / 'reel.mp4'
    info = encode(bins, stage, count, fps, size, clip, matte=matte)
    single = hashes(bins, clip)
    if len(single) != count:
        raise ValueError('Clip did not fully decode')
    warnings = []
    if len(set(single)) < len(single) * .5:
        warnings.append(f'Only {len(set(single))} of {count} decoded frames are distinct; motion may be missing or held')
    qc = {'passed': True, 'stage': kind, 'orientation': brief['orientation'], 'video': info}
    if brief['loop']:
        repeat = stage / 'two-cycles.mp4'
        ff(bins, '-stream_loop', '1', '-i', clip, '-c:v', 'copy', '-an', '-movflags', '+faststart', repeat)
        qc['two_cycles'] = verify_video(bins, repeat, 2 * count, size, fps)
        if hashes(bins, repeat) != single * 2:
            raise ValueError('Two-cycle file pixels differ from two copies of the sequence')
        ff(bins, '-i', repeat, '-vf', f'select=between(n\\,{count - 2}\\,{count + 1}),{THUMB},tile=4x1:padding=8:margin=8:color={color},{fit}',
           '-frames:v', '1', '-update', '1', stage / 'seam.jpg')
        qc['seam_frames'] = [count - 1, count, 1, 2]
    ids = [0, count // 5, 2 * count // 5, 3 * count // 5, 4 * count // 5, count - 1]
    selected = '+'.join(f'eq(n\\,{n})' for n in ids)
    cover_idx = count // 3
    layout = f',tile=3x2:padding=8:margin=8:color={color},{fit}'
    one_image = ('-frames:v', '1', '-update', '1')
    if transparent:
        inputs = [arg for i in ids for arg in ('-i', frames[i])]
        labels = ''.join(f'[{i}:v]' for i in range(len(ids)))
        tiles = f'{labels}concat=n={len(ids)}:v=1:a=0,setpts=N/({fps}*TB),{THUMB},'
        timeline = checkerboard(tiles, '', 0, tail=layout)
        ff(bins, *inputs, '-filter_complex_threads', '1', '-filter_complex', timeline,
           *one_image, stage / 'timeline.jpg')
        ff(bins, '-i', frames[cover_idx], '-filter_complex', checkerboard('[0:v]', '', 0),
           *one_image, stage / 'cover.png')
    else:
        ff(bins, '-i', clip, '-vf', f'select={selected},{THUMB}{layout}', *one_image, stage / 'timeline.jpg')
        ff(bins, '-i', clip, '-vf', f'select=eq(n\\,{cover_idx})', *one_image, stage / 'cover.png')
    proofs = sorted((stage / 'proofs').glob('angle-*.png'))
    if len(proofs) != 3:
        raise ValueError('Missing angle proofs')
    strip(bins, proofs, stage / 'angles.jpg', matte=matte)
    pairs = json.loads((stage / 'pairs.json').read_text())
    if pairs:
        reference_board(bins, pairs, stage / 'references.jpg', matte=matte)
    stats = json.loads((stage / 'render-stats.json').read_text())
    samples = stats['frame_stats']
    if transparent:
        qc['flattened'] = True
        qc['matte'] = brief['matte']
        qc['alpha'] = {key: round(mean(s[key] for s in samples), 5)
                       for key in ('mean_alpha', 'alpha_std', 'alpha_nonzero_fraction')}
    warnings += frame_warnings(samples, transparent=transparent)
    seam = stats.get('loop_seam')
    if seam and seam['typical_sampled_change'] is not None and \
            seam['first_vs_extra_frame'] > max(0.01, 3 * seam['typical_sampled_change']):
        warnings.append('Loop seam: the frame after the last differs from frame 1 more than typical motion; '
                        'the loop will visibly jump')
    if kind == 'master' and 'prores' in brief['extras']:
        qc['prores'] = encode_extra(bins, stage, count, fps, size, 'prores', transparent=transparent)
    if kind == 'master' and 'webm' in brief['extras']:
        qc['webm'] = encode_extra(bins, stage, count, fps, size, 'vp9', transparent=transparent)
    qc.update(timeline_frames=[i + 1 for i in ids], cover_frame=cover_idx + 1, proof_frame=1 + (count - 1) // 3,
              angle_order=['wide (same camera, half focal length)', 'three-quarter set view', 'top-down overview with camera path'],
              reference_pairs=[{k: v for k, v in pr.items() if k not in ('reference_path', 'frame_path')} | {
                  'frame': Path(pr['frame_path']).name} for pr in pairs],
              render=stats, loop_seam=seam, warnings=warnings,
              notes='Machine checks verify files, timing and coarse pixel statistics only. They are not a visual review.')
    return qc


def frame_warnings(stats, *, transparent=False):
    out = []
    dark = [s['file'] for s in stats if s['mean_luminance'] < 0.012]
    if not transparent and dark:
        out.append(f'{len(dark)} sampled frames are nearly black (e.g. {dark[0]})')
    if transparent and mean(s['alpha_std'] for s in stats) < .005:
        out.append('frames carry no transparency')
    blown = [s['file'] for s in stats if s['clipped_fraction'] > 0.3]
    if blown:
        out.append(f'{len(blown)} sampled frames have over 30% clipped pixels (e.g. {blown[0]})')
    changes = [s['change_from_previous'] for s in stats if 'change_from_previous' in s]
    if changes and max(changes) < 0.0015:
        out.append('Sampled frames barely change; the animation may be missing')
    return out


def probe_outputs(bins, job, stage, brief):
    timing = json.loads((stage / 'timing.json').read_text())
    mp = timing['width'] * timing['height'] / 1e6
    high_times = timing['seconds_high']
    hi = high_times[len(high_times) // 2]
    lo = timing['seconds_low']
    k = max(1e-4, (hi - lo) / ((timing['samples_high'] - timing['samples_low']) * mp))
    overhead = max(0.02, sum(high_times) / len(high_times) - k * mp * timing['samples_high'])
    blend_mb = (job / 'scene.blend').stat().st_size / 1e6
    estimate = {'device': timing['device'], 'engine': timing['engine'],
                'seconds_per_megapixel_sample': round(k, 6), 'overhead_seconds': round(overhead, 3),
                'scene_load_seconds': round(5 + 0.08 * blend_mb + 0.2 * timing['build_seconds'], 1),
                'measured': {k2: timing[k2] for k2 in ('width', 'height', 'samples_high', 'samples_low', 'seconds_high', 'seconds_low', 'build_seconds')}}
    if 'preview_throughput' in timing:
        estimate['preview_throughput'] = {**timing['preview_throughput'], 'pixels': timing['width'] * timing['height']}
    if 'master_calibration' in timing:
        estimate['master_calibration'] = timing['master_calibration']
    frames = brief['fps'] * brief['seconds'] + (1 if brief['loop'] else 0)
    pw, ph = stage_size(brief, 'preview')
    preview_samples = brief['samples'].get('preview', p.DEFAULT_SAMPLES['preview'])
    draft = p.predict(estimate, pw * ph, preview_samples, frames, loop=brief['loop'])
    estimate['draft'] = {'samples': preview_samples, 'frames': frames, 'predicted_minutes': round(draft / 60, 2),
                         'budget_minutes': brief['budget_minutes']['draft'],
                         'fits': draft <= brief['budget_minutes']['draft'] * 60 * .9}
    mw, mh = stage_size(brief, 'master')
    ms = brief['samples'].get('master', p.DEFAULT_SAMPLES['master'])
    master = p.predict(estimate, mw * mh, ms, frames, loop=brief['loop'], prores='prores' in brief['extras'])
    estimate['master'] = {'samples': ms, 'predicted_minutes': round(master / 60, 2),
                          'budget_minutes': brief['budget_minutes']['master'],
                          'fits': master <= brief['budget_minutes']['master'] * 60 * .9}
    p.write(stage / 'estimate.json', estimate)
    raw = json.loads((stage / 'checks-raw.json').read_text())
    scene = raw['scene']
    transparent = brief['transparent']
    matte = '0x' + brief['matte'][1:] if transparent else None
    warnings = frame_warnings(raw['stills'], transparent=transparent)
    if not scene['lights'] and not scene['emissive_materials'] and not scene['sky_or_hdri']:
        warnings.append('No lights, emissive materials, sky or HDRI: the scene is lit only by the flat world color')
    if scene.get('toon_materials') and scene['engine'] == 'CYCLES':
        warnings.append('kit.toon materials need EEVEE (kit.render(engine="EEVEE")); Cycles renders them as plain diffuse')
    if not scene['animated']:
        warnings.append('Nothing in the scene is keyframed; the video will be a still image')
    if not estimate['draft']['fits']:
        warnings.append('Draft is predicted to exceed its budget; simplify, lower samples.preview or raise budget_minutes.draft')
    p.write(stage / 'checks.json', {**raw, 'warnings': warnings})
    stills = sorted((stage / 'stills').glob('still-*.png'))
    strip(bins, stills, stage / 'probe.jpg', matte=matte)
    pairs = json.loads((stage / 'pairs.json').read_text())
    if pairs:
        reference_board(bins, pairs, stage / 'references.jpg', matte=matte)


def work(job, kind):
    if kind not in ('probe', 'preview', 'master'):
        raise ValueError('Invalid stage')
    stage = job / kind
    root = job.parent
    state_file = stage / 'state.json'
    original = p.read(state_file)
    if original['state'] != 'queued' or (stage / 'frames').exists():
        raise ValueError('Refusing to resume or render over preexisting output')

    def state(value, **extra):
        p.write(state_file, {**original, **extra, 'state': value, 'updated_at': time.time()})

    trace = obs.Observation(root, 'worker', job_id=job.name, stage=kind, origin='worker',
                            operation_id=original.get('operation_id'), attempt_id=original.get('attempt_id'))
    token = obs.ACTIVE.set(trace)
    trace.record('worker_started')
    budget_token = None
    phase = 'preflight'
    try:
        manifest_path = job / 'job.json'
        identity = p.digest(manifest_path)
        manifest = p.read(manifest_path)
        if manifest['code'] != p.code_identity():
            raise ValueError('Studio code changed since the job was created; start a new job')
        if p.digest(job / 'scene.py') != manifest['script_sha256']:
            raise ValueError('scene.py changed since the job was created; start a new job')
        brief = p.validate_brief(manifest['brief'])
        bins = manifest['binaries']
        if bins != p.executables():
            raise ValueError('Runtime executable paths changed since the job was created; start a new job')
        b = bins['blender']
        version = run([b, '--version'], tool='blender_version', capture=True, timeout=30).splitlines()[0]
        if p.blender_version(version) < p.MIN_BLENDER:
            raise ValueError('Blender {}.{} or newer is required'.format(*p.MIN_BLENDER))
        major, minor = p.blender_version(version)
        trace.record('manifest_validated', manifest_sha256=identity, manifest_format=manifest.get('format'),
                     blender_major=major, blender_minor=minor)
        runner = ['--python-exit-code', '1', '--python', p.HERE / 'runner.py', '--']
        budget_key = 'draft' if kind == 'preview' else kind
        budget = brief['budget_minutes'][budget_key] * 60
        if kind == 'probe':
            cmd = [b, '-b', '--factory-startup', '--disable-autoexec', *runner, 'probe', job]
        else:
            p.checked_stage(job, 'probe')
            estimate = p.read(job / 'probe' / 'estimate.json')
            if kind == 'preview':
                samples = brief['samples'].get('preview', p.DEFAULT_SAMPLES['preview'])
                if not estimate['draft']['fits']:
                    raise ValueError('Draft predicted to take {predicted_minutes} min. The {budget_minutes} min budget '
                                     'reserves 10% for estimation uncertainty. Raise budget_minutes.draft, lower '
                                     'samples.preview, shorten the shot or simplify the scene.'
                                     .format(**estimate['draft']))
            else:
                approved, _ = p.checked_stage(job, 'preview')
                if original['preview_review']['hashes'] != {k: approved['sha256'][k] for k in original['preview_review']['hashes']}:
                    raise ValueError('Approved preview no longer matches')
                if approved['blender_version'] != version:
                    raise ValueError('Blender version changed since the draft; start a new job')
                samples = original['plan']['samples']
                budget = original['plan']['budget_minutes'] * 60
            (stage / 'frames').mkdir()
            cmd = [b, '-b', job / 'scene.blend', '--disable-autoexec', *runner, 'render', job, kind, samples]
        phase = 'gpu_queue'
        state('running', step='waiting for the GPU lock')
        trace.record('waiting_for_gpu')
        waiting = time.monotonic()
        with p.GpuLock(root):
            started = time.monotonic()
            budget_token = STAGE_DEADLINE.set(started + budget)
            deadline_at = time.time() + budget
            state('running', deadline_at=deadline_at,
                  step='running scene script and probe renders' if kind == 'probe' else 'rendering frames and proofs')
            phase = 'blender'
            trace.record('gpu_acquired', wait_ms=round((started - waiting) * 1000),
                         budget_seconds=budget)
            env = None
            if manifest.get('scene_author') == 'codex':
                cmd, env = scene_sandbox.wrap(cmd, job, stage, p.HERE, p.render_env())
            try:
                run(cmd, tool='blender', timeout=budget, env=env)
            except StageBudgetExceeded:
                raise
            except RuntimeError as exc:
                err = stage / 'script-error.txt'
                if err.is_file():
                    trace.record('scene_script_failed', traceback_available=True)
                    raise ValueError('Scene script failed:\n' + err.read_text()[-2500:]) from exc
                raise
            if env is not None and kind == 'probe':
                scene = stage / '.runtime' / 'scene.blend'
                if scene.is_symlink() or not scene.is_file():
                    raise ValueError('Sandboxed Blender did not produce an editable scene')
                scene.replace(job / 'scene.blend')
        phase = 'review_evidence'
        state('running', step='assembling review evidence', deadline_at=deadline_at)
        trace.record('assembling_evidence')
        if kind == 'probe':
            probe_outputs(bins, job, stage, brief)
        else:
            qc = export(bins, stage, brief, kind)
            if kind == 'master' and 'png' not in brief['extras']:
                shutil.rmtree(stage / 'frames')
            predicted = estimate['draft']['predicted_minutes'] if kind == 'preview' else original['plan']['predicted_minutes']
            actual = (time.monotonic() - started) / 60
            qc['timing'] = {'predicted_minutes': predicted, 'actual_minutes': round(actual, 3),
                            'budget_minutes': budget / 60, 'excludes_gpu_queue': True,
                            'relative_error': round((predicted - actual) / actual, 3)}
            p.write(stage / 'qc.json', qc)
        scene_hash = p.digest(job / 'scene.blend')
        if identity != p.digest(manifest_path) or manifest['code'] != p.code_identity():
            raise ValueError('Manifest or studio code changed during the render')
        if kind != 'probe' and scene_hash != p.read(job / 'probe' / 'state.json')['scene_sha256']:
            raise ValueError('Saved scene changed during the render')
        names = p.evidence(kind, brief, p.has_image_refs(job))
        checksums = {name: p.digest(stage / name) for name in names}
        remaining_budget()
        state('ready', sha256=checksums, scene_sha256=scene_hash, job_sha256=identity, blender_version=version)
        trace.record('stage_ready', artifact_count=len(checksums))
        print('STAGE_READY', kind, job.name, flush=True)
        if kind == 'probe' and original.get('then') == 'preview':
            try:
                p.launch(job, 'preview', operation_id=trace.operation_id)
            except OSError as exc:
                trace.record('chained_launch_failed', successor='preview', reason=obs.error_kind(exc))
                print('CHAINED_STAGE_LAUNCH_FAILED', 'preview', flush=True)
    except StageBudgetExceeded as exc:
        error = f'{budget_key} exceeded its {budget / 60:g} min budget; raise budget_minutes or simplify'
        trace.record('stage_failure_observed', phase=phase, reason='stage_budget')
        state('failed', error=error)
        trace.record('stage_failed', phase=phase, reason='stage_budget')
        raise ValueError(error) from exc
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired) as e:
        trace.record('stage_failure_observed', phase=phase, reason=obs.error_kind(e))
        state('failed', error=str(e))
        trace.record('stage_failed', phase=phase, reason=obs.error_kind(e))
        raise
    finally:
        obs.ACTIVE.reset(token)
        if budget_token is not None:
            STAGE_DEADLINE.reset(budget_token)


if __name__ == '__main__':
    work(Path(sys.argv[1]), sys.argv[2])
