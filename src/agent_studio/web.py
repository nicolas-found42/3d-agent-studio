"""Serve the local Studio workbench and adapt browser requests to the job pipeline."""
import json
import math
import mimetypes
import re
import subprocess
import tempfile
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

from . import assets, authoring, formats, ingest, observability, pipeline, scriptcheck

STATIC = Path(__file__).resolve().with_name('web_static')
MAX_JSON = 2 * 1024 * 1024
COPY_CHUNK = 1024 * 1024
COMPARISON_BOARDS = frozenset(pipeline.review_boards({'loop': True}, True))
FRAME = re.compile(r'frame-[0-9]{4}\.png')
STATIC_SUFFIXES = frozenset({'.html', '.css', '.js', '.mjs', '.json', '.svg', '.ico', '.png', '.webp',
                             '.jpg', '.jpeg', '.woff', '.woff2', '.ttf', '.otf'})
INLINE_MEDIA = {
    '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp',
    '.gif': 'image/gif', '.bmp': 'image/bmp', '.tif': 'image/tiff', '.tiff': 'image/tiff',
    '.mp4': 'video/mp4', '.mov': 'video/quicktime', '.webm': 'video/webm',
    '.json': 'application/json; charset=utf-8',
    '.log': 'text/plain; charset=utf-8', '.txt': 'text/plain; charset=utf-8',
}


class RequestError(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def media_url(*parts):
    return '/media/' + '/'.join(quote(str(part), safe='') for part in parts)


def local_path(base, *parts):
    """Resolve only ordinary descendants; managed files must never follow symlinks."""
    path = base
    for part in parts:
        if part in ('', '.', '..') or '/' in part or '\\' in part or '\x00' in part:
            raise RequestError(404, 'File not found')
        path /= part
        if path.is_symlink():
            raise RequestError(404, 'File not found')
    return path


def config(root):
    sizes = {name: {'aspect': formats.ASPECT_LABELS[name],
                    **{stage: dict(zip(('width', 'height'), formats.stage_size({'orientation': name}, stage)))
                       for stage in ('preview', 'master')}} for name in formats.MASTER_SIZES}
    return {'output_root': str(root), 'orientations': sizes, 'fps': list(formats.FPS_CHOICES),
            'brief_schema': {'type': 'object', 'required': ['prompt'], 'additionalProperties': False,
                             'properties': pipeline.FIELDS},
            'defaults': pipeline.DEFAULTS, 'samples': pipeline.DEFAULT_SAMPLES,
            'reference_kinds': {kind: {'extensions': extensions, 'roles': ingest.ROLES[kind]}
                                for kind, extensions in ingest.KINDS.items()},
            'gif_handling': 'Animated GIFs are videos and use the scene-frame cap. Single-frame GIFs are images.',
            'asset_sources': assets.SOURCES, 'examples': len(pipeline.example_index()),
            'script_contract': 'Python defining build(kit); see the skill and studio_examples.'}


def job_list(root):
    jobs = []
    if not root.is_dir():
        return {'jobs': jobs}
    for job in root.iterdir():
        if not pipeline.JOB.fullmatch(job.name) or job.is_symlink() or not job.is_dir():
            continue
        try:
            manifest = pipeline.read(local_path(job, 'job.json'))
            brief = manifest['brief']
            created_at = manifest['created_at']
            if type(created_at) not in (int, float) or not math.isfinite(created_at):
                continue
            entry = {'job_id': job.name, 'brief': brief, 'parent': brief.get('parent'),
                     'created_at': created_at, 'poster': None}
        except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
            continue  # A CLI or worker may still be committing the directory.
        for stage in formats.STAGES:
            try:
                entry[stage] = pipeline.read(local_path(job, stage, 'state.json'))['state']
            except FileNotFoundError:
                entry[stage] = None
            except (OSError, ValueError, KeyError, TypeError):
                entry[stage] = 'unknown'
        for stage, poster in (('master', 'cover.png'), ('preview', 'cover.png'), ('probe', 'probe.jpg')):
            if entry[stage] == 'ready':
                entry['poster'] = media_url('job', job.name, stage, poster)
                break
        jobs.append(entry)
    return {'jobs': sorted(jobs, key=lambda job: (job['created_at'], job['job_id']), reverse=True)}


def job_status(root, job_id):
    info = pipeline.status(root, job_id)
    info['script_url'] = media_url('job', job_id, 'scene.py')
    info['credits_url'] = media_url('job', job_id, 'CREDITS.txt')
    info['editable_blend_url'] = media_url('job', job_id, 'scene.blend') if info['editable_blend'] else None
    for stage in formats.STAGES:
        state = info[stage]
        if state is None:
            continue
        state['artifact_urls'] = {name: media_url('job', job_id, stage, name)
                                  for name in state.get('artifacts', {})}
        state['log_url'] = media_url('job', job_id, stage, 'run.log') if 'log' in state else None
        state['frames_url'] = f'/api/jobs/{job_id}/frames/{stage}' if state.get('frames_directory') else None
    return info


def ready_manifest(job, stage):
    info = pipeline.read(local_path(job, stage, 'state.json'))
    if info.get('state') != 'ready':
        raise RequestError(404, f'{stage} is not ready')
    return info


def job_media(root, job_id, *parts):
    job = pipeline.job_path(root, job_id)
    if len(parts) == 1 and parts[0] in ('scene.py', 'scene.blend', 'CREDITS.txt'):
        return local_path(job, *parts)
    if len(parts) < 2 or parts[0] not in formats.STAGES:
        raise RequestError(404, 'Unknown job artifact')
    stage, name, *tail = parts
    if name == 'run.log' and not tail:
        return local_path(job, stage, name)
    state = ready_manifest(job, stage)
    if name == 'frames' and stage in ('preview', 'master') and len(tail) == 1 and FRAME.fullmatch(tail[0]):
        return local_path(job, stage, name, tail[0])
    brief = pipeline.job_manifest(job)['brief']
    expected = pipeline.evidence(stage, brief, pipeline.has_image_refs(job))
    if not tail and name in expected and name in state.get('sha256', {}):
        return local_path(job, stage, name)
    raise RequestError(404, 'Unknown job artifact')


def job_frames(root, job_id, stage, after, limit):
    if stage not in ('preview', 'master'):
        raise RequestError(404, 'Unknown frame set')
    if after < 0 or not 1 <= limit <= 200:
        raise ValueError('Use an after cursor >= 0 and a page size from 1 to 200')
    job = pipeline.job_path(root, job_id)
    ready_manifest(job, stage)
    directory = local_path(job, stage, 'frames')
    names = sorted(file.name for file in directory.iterdir()
                   if FRAME.fullmatch(file.name) and not file.is_symlink() and file.is_file())
    return {'frames': [{'name': name, 'url': media_url('job', job_id, stage, 'frames', name)}
                       for name in names[after:after + limit]], 'total': len(names),
            'next_after': after + limit if after + limit < len(names) else None}


def example_metadata(entry, include_script=False):
    slug = entry['slug']
    folder = local_path(pipeline.EXAMPLES, slug)
    poster = local_path(folder, 'poster.jpg')
    clip = local_path(folder, 'clip.mp4')
    result = {**entry, 'poster_url': media_url('example', slug, poster.name) if poster.is_file() else None,
              'clip_url': media_url('example', slug, clip.name) if clip.is_file() else None,
              'source_url': media_url('example', slug, 'scene.py')}
    if include_script and 'script' not in result:
        result['script'] = local_path(folder, 'scene.py').read_text(encoding='utf-8')
    return result


def example_detail(slug):
    for entry in pipeline.example_index():
        if entry['slug'] == slug:
            return example_metadata(entry, include_script=True)
    raise RequestError(404, 'Unknown example')


def reference_metadata(info):
    ref_id = info['id']
    result = {**info, 'file_url': None, 'poster_url': None}
    if info.get('path'):
        result['file_url'] = media_url('reference', ref_id, Path(info['path']).name)
        if info['kind'] == 'image' and Path(info['path']).suffix in INLINE_MEDIA:
            result['poster_url'] = result['file_url']
    if info.get('frames'):
        result['frames'] = [{**frame, 'url': media_url('reference', ref_id, Path(frame['path']).name)}
                            for frame in info['frames']]
        result['poster_url'] = result['frames'][0]['url']
    return result


def reference_list(root):
    base = ingest.store(root)
    refs = []
    if not base.is_symlink() and base.is_dir():
        for child in sorted(base.iterdir()):
            if not ingest.REF.fullmatch(child.name) or child.is_symlink():
                continue
            try:
                info = pipeline.read(local_path(child, 'input.json'))
                refs.append(reference_metadata(ingest.describe(child, info, info['default_role'])))
            except (OSError, ValueError, KeyError, TypeError):
                continue
    return {'references': refs}


def get_media(root, parts):
    if len(parts) >= 3 and parts[0] == 'job':
        return job_media(root, *parts[1:])
    if len(parts) == 3:
        kind, key, name = parts
        if kind == 'example' and name in ('poster.jpg', 'clip.mp4', 'scene.py') and any(
                entry['slug'] == key for entry in pipeline.example_index()):
            return local_path(pipeline.EXAMPLES, key, name)
        if kind == 'comparison' and pipeline.JOB.fullmatch(key) and name in COMPARISON_BOARDS:
            return local_path(root, 'comparisons', key, name)
        if kind == 'reference' and ingest.REF.fullmatch(key):
            directory = local_path(root, 'inputs', key)
            info = pipeline.read(local_path(directory, 'input.json'))
            if name == info.get('file') or any(name == frame['file'] for frame in info.get('frames', [])):
                return local_path(directory, name)
    raise RequestError(404, 'Unknown media')


def byte_range(header, size):
    match = re.fullmatch(r'bytes=([0-9]{0,20})-([0-9]{0,20})', header)
    if not match or not any(match.groups()) or size == 0:
        return None
    first, last = match.groups()
    if not first:
        count = int(last)
        return (max(0, size - count), size - 1) if count else None
    start = int(first)
    end = min(int(last), size - 1) if last else size - 1
    return (start, end) if start <= end else None


def object_fields(body, required, optional=()):
    """Report malformed transport envelopes before calling the shared operation."""
    missing = set(required) - body.keys()
    if missing:
        raise ValueError('Missing fields: ' + ', '.join(sorted(missing)))
    unknown = body.keys() - set(required) - set(optional)
    if unknown:
        raise ValueError('Unsupported fields: ' + ', '.join(sorted(unknown)))
    return body


class StudioHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    server_version = 'Studio'
    sys_version = ''

    def setup(self):
        self.request.settimeout(30)
        super().setup()

    def log_message(self, format, *args):
        pass

    @property
    def root(self):
        return self.server.root

    def headers_for(self, status, content_type, length, extra=()):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(length))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data: blob:; "
                         "media-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
                         "font-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if self.close_connection:
            self.send_header('Connection', 'close')
        for name, value in extra:
            self.send_header(name, value)
        self.end_headers()

    def json(self, value, status=HTTPStatus.OK):
        encoded = json.dumps(value, allow_nan=False).encode('utf-8')
        self.headers_for(status, 'application/json; charset=utf-8', len(encoded))
        if self.command != 'HEAD':
            self.wfile.write(encoded)

    def send_file(self, path):
        if path.is_symlink() or not path.is_file():
            raise RequestError(404, 'File not found')
        content_type = INLINE_MEDIA.get(path.suffix.lower(), 'application/octet-stream')
        with path.open('rb') as file:
            self.send_content(file, path.name, content_type, download=content_type == 'application/octet-stream')

    def send_static(self, route):
        path = '/index.html' if route == '/' else route
        content = self.server.static_assets.get(path)
        if content is None:
            raise RequestError(404, 'File not found')
        content_type = mimetypes.guess_type(path)[0] or 'application/octet-stream'
        self.send_content(BytesIO(content), path.rsplit('/', 1)[-1], content_type)

    def send_content(self, file, filename, content_type, *, download=False):
        extra = [('Accept-Ranges', 'bytes')]
        if download or 'download' in self.query:
            extra.append(('Content-Disposition', "attachment; filename*=UTF-8''" + quote(filename, safe='')))
        size = file.seek(0, 2)
        requested = self.headers.get('Range')
        bounds = byte_range(requested, size) if requested is not None else (0, size - 1)
        if bounds is None:
            self.headers_for(416, 'application/octet-stream', 0, [*extra, ('Content-Range', f'bytes */{size}')])
            return
        first, last = bounds
        count = last - first + 1
        if requested is not None:
            extra.append(('Content-Range', f'bytes {first}-{last}/{size}'))
        self.headers_for(206 if requested is not None else 200, content_type, count, extra)
        if self.command == 'HEAD':
            return
        file.seek(first)
        while count:
            chunk = file.read(min(count, COPY_CHUNK))
            if not chunk:
                self.close_connection = True
                break
            self.wfile.write(chunk)
            count -= len(chunk)

    def content_length(self, maximum, content_type):
        if self.headers.get_content_type() != content_type or self.headers.get('Transfer-Encoding') is not None:
            raise RequestError(415, f'Use {content_type} with a Content-Length')
        values = self.headers.get_all('Content-Length', [])
        if len(values) != 1 or not re.fullmatch(r'[0-9]{1,20}', values[0]):
            raise RequestError(411, 'A valid Content-Length is required')
        count = int(values[0])
        if not count:
            raise ValueError('Request body is empty')
        if count > maximum:
            raise RequestError(413, 'Request body exceeds the maximum size for this file type')
        return count

    def request_object(self):
        count = self.content_length(MAX_JSON, 'application/json')
        raw = self.rfile.read(count)
        if len(raw) != count:
            raise ValueError('Incomplete request body')
        value = json.loads(raw.decode('utf-8'))
        if not isinstance(value, dict):
            raise TypeError('Request body must be a JSON object')
        return value

    def param(self, name, default=None):
        values = self.query.get(name)
        return values[-1] if values else default

    def int_param(self, name, default):
        value = self.param(name)
        if value is None:
            return default
        if not re.fullmatch(r'-?[0-9]{1,18}', value):
            raise ValueError(f'{name} must be an integer')
        return int(value)

    def flag(self, name):
        return self.param(name) in ('true', '1')

    def examples(self):
        include_script = self.flag('include_script')
        if self.flag('all'):
            entries = pipeline.example_index()
            search, tags = self.param('query', ''), self.query.get('tag')
            matches = pipeline.ranked_examples(entries, search, tags, matches_only=True) if search or tags else entries
            return {'results': [example_metadata(entry, include_script) for entry in matches],
                    'categories': sorted({entry['category'] for entry in entries}), 'total': len(entries)}
        result = pipeline.examples(query=self.param('query', ''), tags=self.query.get('tag'),
                                   limit=self.int_param('limit', 12), include_script=include_script)
        result['results'] = [example_metadata(entry) for entry in result['results']]
        return result

    def read_api(self, route):
        root = self.root
        if route == '/api/config':
            return config(root)
        if route == '/api/doctor':
            return pipeline.doctor(root)
        if route == '/api/jobs':
            return job_list(root)
        if route == '/api/references':
            return reference_list(root)
        if route == '/api/examples':
            return self.examples()
        if route == '/api/diagnostics':
            return pipeline.diagnostics(root, job_id=self.param('job_id') or None,
                                        operation_id=self.param('operation_id') or None,
                                        since=self.param('since') or None, until=self.param('until') or None,
                                        after=self.int_param('after', 0), limit=self.int_param('limit', 100))
        parts = route.split('/')[2:]
        if parts[0] == 'examples' and len(parts) == 2:
            return example_detail(parts[1])
        if parts[0] == 'jobs' and len(parts) >= 2:
            job_id = parts[1]
            if len(parts) == 2:
                return job_status(root, job_id)
            if parts[2:] == ['source']:
                source = job_media(root, job_id, 'scene.py')
                generated = pipeline.job_manifest(source.parent).get('scene_author') == 'codex'
                return {'script': source.read_text(encoding='utf-8'), 'generated': generated}
            if len(parts) == 4 and parts[2] == 'frames':
                return job_frames(root, job_id, parts[3], self.int_param('after', 0), self.int_param('limit', 100))
        raise RequestError(404, 'Unknown Studio endpoint')

    def ingest_reference(self, path, role=None, max_frames=ingest.DEFAULT_MAX_FRAMES):
        if not isinstance(path, str) or not path:
            raise ValueError('Choose a readable local reference file')
        with self.server.reference_lock:
            info = ingest.ingest(self.root, str(Path(path).expanduser()), role, max_frames)
        return reference_metadata(info)

    def upload(self):
        filename = self.param('filename', '')
        if (not filename or filename in ('.', '..') or '/' in filename or '\\' in filename
                or re.search(r'[\x00-\x1f\x7f]', filename)):
            raise ValueError('Upload needs a local filename without directories')
        kind = ingest.kind_of(Path(filename))
        maximum = ingest.LIMITS['video' if filename.lower().endswith('.gif') else kind]
        count = self.content_length(maximum, 'application/octet-stream')
        max_frames = self.int_param('max_frames', ingest.DEFAULT_MAX_FRAMES)
        if not 1 <= max_frames <= 200:
            raise ValueError('max_frames must be an integer from 1 to 200')
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.TemporaryDirectory(prefix='.upload-', dir=self.root) as folder:
            path = Path(folder) / filename
            with path.open('xb') as target:
                while count:
                    chunk = self.rfile.read(min(count, COPY_CHUNK))
                    if not chunk:
                        raise ValueError('Incomplete reference upload')
                    target.write(chunk)
                    count -= len(chunk)
            return self.ingest_reference(str(path), self.param('role') or None, max_frames)

    def write_api(self, route):
        root = self.root
        if route == '/api/upload':
            return self.upload()
        body = self.request_object()
        if route == '/api/brief':
            object_fields(body, ('brief',))
            return pipeline.validate_brief(body['brief'])
        if route == '/api/check':
            object_fields(body, ('script',))
            problems = scriptcheck.check(body['script'])
            return {'ok': not problems, 'problems': problems}
        if route == '/api/ingest':
            return self.ingest_reference(**object_fields(body, ('path',), ('role', 'max_frames')))
        if route == '/api/draft' and 'job_id' in body:
            object_fields(body, ('job_id',))
            return pipeline.start_draft(root, job_id=body['job_id'])
        if route in ('/api/probe', '/api/draft'):
            object_fields(body, ('brief',), ('script',))
            generated = 'script' not in body
            script = (pipeline.author_scene(body['brief'], authoring.generate)
                      if generated else body['script'])
            start = pipeline.start_draft if route == '/api/draft' else pipeline.start_probe
            with self.server.reference_lock:
                return start(root, body['brief'], script, generated=generated)
        if route == '/api/finalize':
            object_fields(body, ('job_id', 'hashes', 'notes'), ('budget_minutes', 'quality', 'samples'))
            job_id = body.pop('job_id')
            review = {'hashes': body.pop('hashes'), 'notes': body.pop('notes')}
            return pipeline.finalize(root, job_id, review, **body)
        if route == '/api/compare':
            object_fields(body, ('before', 'after'))
            result = pipeline.compare(root, **body)
            comparison_id = Path(result['directory']).name
            return {**result, 'artifact_urls': {name: media_url('comparison', comparison_id, name)
                                                for name in result['artifacts']}}
        raise RequestError(404, 'Unknown Studio endpoint')

    def dispatch(self):
        if self.headers.get_all('Host', []) != [self.server.studio_host]:
            raise RequestError(403, 'Use the Studio loopback URL shown when the server starts')
        if self.command == 'POST' and self.headers.get_all('Origin', []) != [self.server.studio_url]:
            raise RequestError(403, 'Only the Studio workbench can submit local operations')
        request = urlsplit(self.path)
        if request.scheme or request.netloc:
            raise RequestError(400, 'Use a relative request path')
        route = unquote(request.path, errors='strict')
        self.query = parse_qs(request.query, max_num_fields=40)
        if self.command == 'POST':
            self.json(self.write_api(route))
        elif route.startswith('/api/'):
            self.json(self.read_api(route))
        elif route.startswith('/media/'):
            self.send_file(get_media(self.root, route.split('/')[2:]))
        else:
            self.send_static(route)

    @observability.frontend('web')
    def serve_request(self):
        try:
            self.dispatch()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except (RequestError, OSError, ValueError, KeyError, RuntimeError, TypeError, subprocess.SubprocessError) as exc:
            if self.command == 'POST':
                self.close_connection = True  # Malformed or refused bodies may be unread.
            status = exc.status if isinstance(exc, RequestError) else 404 if isinstance(exc, FileNotFoundError) else 400
            try:
                self.json({'error': str(exc)}, status=status)
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                self.close_connection = True

    do_GET = serve_request
    do_HEAD = serve_request
    do_POST = serve_request


def make_server(root, port=0):
    """Build a server bound exclusively to IPv4 loopback; port zero selects a free port."""
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError('The Studio port must be an integer from 0 to 65535')
    root = pipeline.output_root(root)
    # Keep browser assets and the imported API on the same version until restart.
    static_assets = {'/' + path.relative_to(STATIC).as_posix(): path.read_bytes()
                     for path in STATIC.rglob('*')
                     if path.suffix.lower() in STATIC_SUFFIXES and not path.is_symlink() and path.is_file()}
    server = ThreadingHTTPServer(('127.0.0.1', port), StudioHandler)
    server.root = root
    server.static_assets = static_assets
    server.studio_host = f'127.0.0.1:{server.server_port}'
    server.studio_url = f'http://{server.studio_host}'
    server.reference_lock = threading.Lock()
    return server


def serve(root, port=8765, *, open_browser=True):
    with make_server(root, port) as server:
        print(f'Studio is running at {server.studio_url}', flush=True)
        if open_browser:
            webbrowser.open(server.studio_url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0
