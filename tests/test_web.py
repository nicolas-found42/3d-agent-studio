"""Exercise the local web interface through HTTP without launching Blender."""
import json
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit

from agent_studio import pipeline, scene_sandbox, web

SCRIPT = """def build(kit):
    kit.box('Cube', 1, (0, 0, 0.5))
    kit.camera((0, -5, 2), (0, 0, 0))
"""
CLIP = b'0123456789'
FIXTURE_BINARIES = {'blender': '/blender', 'ffmpeg': '/ffmpeg', 'ffprobe': '/ffprobe'}


class WebInterface(unittest.TestCase):
    def setUp(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = tmp / 'test jobs'
        self.input_file = tmp / 'shot notes.txt'
        self.input_file.write_text('Frame the cube from the front.', encoding='utf-8')
        self.server = self.enterContext(web.make_server(self.root, port=0))
        self.url = urlsplit(self.server.studio_url)
        worker = Thread(target=self.server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 5)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, *, body=None, headers=None):
        connection = HTTPConnection(self.url.hostname, self.url.port, timeout=5)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()

    def get_json(self, path):
        status, _, body = self.request('GET', path)
        self.assertEqual(status, 200, body)
        return json.loads(body)

    def post_json(self, path, payload, *, success=True):
        status, _, body = self.request('POST', path, body=json.dumps(payload), headers={
            'Content-Type': 'application/json',
            'Origin': self.server.studio_url,
        })
        if success:
            self.assertIn(status, range(200, 300), body)
        else:
            self.assertIn(status, range(400, 500), body)
        return json.loads(body)

    def test_running_server_keeps_its_browser_assets_until_restart(self):
        status, _, original = self.request('GET', '/forms.js')
        self.assertEqual(status, 200)
        with patch.object(web, 'STATIC', self.input_file.parent):
            changed = b'// Bundle from the next workbench version\n'
            (web.STATIC / 'forms.js').write_bytes(changed)
            status, _, served = self.request('GET', '/forms.js')
            self.assertEqual((status, served), (200, original))
            with web.make_server(self.root) as restarted:
                self.assertEqual(restarted.static_assets['/forms.js'], changed)

    def mark_ready(self, job_id, stage):
        job = self.root / job_id
        target = job / stage
        target.mkdir(exist_ok=True)
        (job / 'scene.blend').write_bytes(b'Synthetic Blender artifact')
        (job / 'CREDITS.txt').write_text('Test credits', encoding='utf-8')
        (target / 'run.log').write_text('Fixture stage log', encoding='utf-8')
        (target / 'unlisted.txt').write_text('Private local source', encoding='utf-8')
        brief = pipeline.job_manifest(job)['brief']
        hashes = {}
        for name in pipeline.evidence(stage, brief, image_refs=False):
            path = target / name
            if name == 'estimate.json':
                pipeline.write(path, {'overhead_seconds': 0.1, 'seconds_per_megapixel_sample': 0.00001,
                                      'scene_load_seconds': 0.5})
            elif name.endswith('.json'):
                pipeline.write(path, {'warnings': []})
            else:
                path.write_bytes(CLIP if name.endswith('.mp4') else b'Synthetic image')
            hashes[name] = pipeline.digest(path)
        pipeline.write(target / 'state.json', {
            'state': 'ready',
            'sha256': hashes,
            'job_sha256': pipeline.digest(job / 'job.json'),
            'scene_sha256': pipeline.digest(job / 'scene.blend'),
        })
        return hashes

    def test_configuration_validation_and_examples_work_without_renderer(self):
        with patch.object(pipeline, 'executables', side_effect=ValueError('Missing local runtime: Blender')):
            config = self.get_json('/api/config')
            self.assertEqual(set(config['brief_schema']['properties']), set(pipeline.FIELDS))
            normalized = self.post_json('/api/brief', {'brief': {
                'prompt': '  Cubes with soft shadows  ', 'orientation': 'ultrawide', 'fps': 120,
                'samples': {'master': 97}, 'budget_minutes': {'draft': 17}, 'extras': ['png', 'prores'],
            }})
            self.assertEqual(normalized['prompt'], 'Cubes with soft shadows')
            self.assertEqual(normalized['budget_minutes'], {'probe': 5, 'draft': 17, 'master': 10})
            self.assertEqual(normalized['samples'], {'master': 97})
            self.assertEqual(normalized['extras'], ['png', 'prores'])
            invalid = self.post_json('/api/brief', {'brief': {'prompt': 'x', 'fps': 25}}, success=False)
            self.assertIn('fps', invalid['error'])
            self.assertTrue(self.post_json('/api/check', {'script': SCRIPT})['ok'])
            self.assertFalse(self.post_json('/api/check', {'script': 'def build('})['ok'])
            results = self.get_json('/api/examples?query=architecture&limit=1')
            self.assertEqual(len(results['results']), 1)
            first = results['results'][0]
            example = self.get_json('/api/examples/' + first['slug'])
            self.assertIn('def build(kit)', example['script'])
            status, headers, poster = self.request('GET', example['poster_url'])
            self.assertEqual(status, 200)
            self.assertEqual(headers['Content-Type'], 'image/jpeg')
            self.assertTrue(poster.startswith(b'\xff\xd8'))
            status, _, body = self.request('GET', '/api/doctor')
            self.assertIn(status, range(400, 600))
            self.assertIn('Missing local runtime', json.loads(body)['error'])

    def test_reference_ingest_and_diagnostics_preserve_origin_and_pagination(self):
        ingested = self.post_json('/api/ingest', {'path': str(self.input_file), 'role': 'shotlist', 'max_frames': 3})
        self.assertEqual((ingested['kind'], ingested['role']), ('text', 'shotlist'))
        params = urlencode({'filename': self.input_file.name, 'role': 'notes'})
        status, _, body = self.request('POST', '/api/upload?' + params, body=self.input_file.read_bytes(), headers={
            'Content-Type': 'application/octet-stream',
            'Origin': self.server.studio_url,
        })
        self.assertIn(status, range(200, 300), body)
        uploaded = json.loads(body)
        self.assertEqual((uploaded['id'], uploaded['role']), (ingested['id'], 'notes'))
        references = self.get_json('/api/references')['references']
        self.assertEqual([r['id'] for r in references], [ingested['id']])
        status, _, body = self.request('GET', references[0]['file_url'])
        self.assertEqual(status, 200)
        self.assertEqual(body, self.input_file.read_bytes())
        history = self.get_json('/api/diagnostics?limit=1')
        self.assertEqual(history['source'], 'readable')
        self.assertEqual(len(history['events']), 1)
        first = history['events'][0]
        self.assertEqual((first['origin'], first['event']), ('web', 'opened'))
        next_page = self.get_json('/api/diagnostics?' + urlencode({
            'after': history['next_after'],
            'operation_id': first['operation_id'],
        }))
        self.assertEqual([e['event'] for e in next_page['events']],
                         ['reference_identified', 'reference_committed', 'returned'])

    @patch.object(pipeline, 'executables', return_value=FIXTURE_BINARIES)
    @patch.object(pipeline.subprocess, 'Popen')
    @patch.object(scene_sandbox, 'helper', return_value='/sandbox')
    @patch.object(web.authoring, 'generate', return_value=SCRIPT)
    def test_brief_only_authoring_preserves_source_and_renderer_policy(self, generate, sandbox, spawn, _runtime):
        spawn.return_value.pid = 123
        for route, next_stage in [('probe', None), ('draft', 'preview')]:
            generated = self.post_json(f'/api/{route}', {'brief': {'prompt': '  A cube on a stage  '}})
            job = self.root / generated['job_id']
            self.assertEqual(pipeline.job_manifest(job)['scene_author'], 'codex')
            self.assertEqual((job / 'scene.py').read_text(), SCRIPT)
            self.assertEqual(self.get_json(f'/api/jobs/{job.name}/source'), {'script': SCRIPT, 'generated': True})
            self.assertEqual(pipeline.read(job / 'probe' / 'state.json').get('then'), next_stage)
            self.assertEqual(generate.call_args.args[0]['prompt'], 'A cube on a stage')
            self.assertEqual(generate.call_args.args[0]['fps'], 24)
        manual = self.post_json('/api/draft', {'brief': {'prompt': 'Own script'}, 'script': SCRIPT})
        self.assertNotIn('scene_author', pipeline.job_manifest(self.root / manual['job_id']))
        self.assertEqual(generate.call_count, 2)
        self.assertEqual(sandbox.call_count, 2)
        self.assertEqual(spawn.call_count, 3)

    @patch.object(pipeline, 'executables', return_value=FIXTURE_BINARIES)
    @patch.object(scene_sandbox, 'helper', return_value='/sandbox')
    @patch.object(web.authoring, 'generate', side_effect=ValueError('Codex could not generate the scene.'))
    def test_authoring_failure_creates_no_render_job(self, generate, _sandbox, _runtime):
        invalid = self.post_json('/api/draft', {'brief': {'prompt': ''}}, success=False)
        self.assertIn('prompt', invalid['error'])
        generate.assert_not_called()
        failed = self.post_json('/api/draft', {'brief': {'prompt': 'A scene'}}, success=False)
        self.assertIn('Codex could not generate', failed['error'])
        generate.assert_called_once()
        self.assertEqual(self.get_json('/api/jobs')['jobs'], [])

    @patch.object(pipeline, 'executables', return_value=FIXTURE_BINARIES)
    @patch.object(pipeline.subprocess, 'Popen')
    def test_probe_draft_review_and_master_routes_share_job_state(self, spawn, _executables):
        spawn.return_value.pid = 12345
        brief = {'prompt': 'Rotate a cube next to a soft shadow.', 'orientation': 'square', 'seconds': 2,
                 'loop': True, 'extras': ['png', 'prores']}
        creation = self.post_json('/api/probe', {'brief': brief, 'script': SCRIPT})
        job_id = creation['job_id']
        url = '/api/jobs/' + job_id
        self.assertEqual(self.get_json(url)['probe']['state'], 'queued')
        self.assertEqual(self.get_json(url + '/source')['script'], SCRIPT)
        self.mark_ready(job_id, 'probe')
        self.assertEqual(self.post_json('/api/draft', {'job_id': job_id})['stage'], 'preview')
        hashes = self.mark_ready(job_id, 'preview')
        snapshot = self.get_json(url)
        draft = snapshot['preview']
        self.assertEqual(draft['review_hashes'], {name: hashes[name] for name in ('timeline.jpg', 'angles.jpg', 'seam.jpg')})
        self.assertIn('two-cycles.mp4', draft['artifact_urls'])
        review = {'job_id': job_id, 'hashes': {**draft['review_hashes'], 'seam.jpg': 'stale'},
                  'notes': 'The wide shot holds and the loop joins cleanly.', 'samples': 16,
                  'quality': 'fast', 'budget_minutes': 2}
        rejected = self.post_json('/api/finalize', review, success=False)
        self.assertIn('exact current board hashes', rejected['error'])
        self.assertIsNone(self.get_json(url)['master'])
        accepted = self.post_json('/api/finalize', {**review, 'hashes': draft['review_hashes']})
        self.assertEqual(accepted['stage'], 'master')
        self.assertEqual(accepted['plan']['samples'], 16)
        self.assertEqual(accepted['plan']['budget_minutes'], 2)
        self.assertEqual(self.get_json(url)['master']['state'], 'queued')
        self.mark_ready(job_id, 'master')
        frames_dir = self.root / job_id / 'master' / 'frames'
        frames_dir.mkdir()
        for frame in ('frame-0003.png', 'frame-0001.png', 'frame-0002.png', 'contact-sheet.png'):
            (frames_dir / frame).write_text(frame, encoding='utf-8')
        finished = self.get_json(url)
        self.assertIn('master.mov', finished['master']['artifact_urls'])
        self.assertEqual(self.request('GET', finished['credits_url'])[2], b'Test credits')
        status, headers, scene = self.request('GET', finished['editable_blend_url'])
        self.assertEqual((status, scene), (200, b'Synthetic Blender artifact'))
        self.assertIn('attachment', headers['Content-Disposition'])
        frames_url = finished['master']['frames_url']
        frames = self.get_json(frames_url + '?limit=2')
        self.assertEqual([f['name'] for f in frames['frames']], ['frame-0001.png', 'frame-0002.png'])
        self.assertEqual(frames['total'], 3)
        rest = self.get_json(frames_url + f"?after={frames['next_after']}&limit=2")
        self.assertIsNone(rest['next_after'])
        status, _, image = self.request('GET', rest['frames'][0]['url'])
        self.assertEqual((status, image), (200, b'frame-0003.png'))
        revision = self.post_json('/api/draft', {'brief': {**brief, 'parent': job_id}, 'script': SCRIPT})
        revised = self.get_json('/api/jobs/' + revision['job_id'])
        self.assertEqual(revised['parent'], job_id)
        self.assertEqual(revised['probe']['then'], 'preview')
        self.assertIsNone(revised['preview'])
        by_id = {summary['job_id']: summary for summary in self.get_json('/api/jobs')['jobs']}
        self.assertEqual((by_id[job_id]['master'], by_id[revision['job_id']]['probe']), ('ready', 'queued'))
        self.assertEqual(spawn.call_count, 4)

    @patch.object(pipeline, 'executables', return_value=FIXTURE_BINARIES)
    def test_compare_matches_two_ready_drafts_and_exposes_generated_boards(self, _executables):
        before = pipeline.create_job(self.root, {'prompt': 'Version A'}, SCRIPT)
        after = pipeline.create_job(self.root, {'prompt': 'Version B', 'parent': before.name}, SCRIPT)
        self.mark_ready(before.name, 'preview')
        self.mark_ready(after.name, 'preview')
        compared_sources = []

        def render_board(cmd, **_kwargs):
            compared_sources.append(tuple(Path(cmd[i + 1]) for i, flag in enumerate(cmd) if flag == '-i'))
            Path(cmd[-1]).write_bytes(b'Comparison board')
            return SimpleNamespace(returncode=0)

        with patch.object(pipeline.subprocess, 'run', side_effect=render_board):
            repeated = self.post_json('/api/compare', {'before': before.name, 'after': before.name}, success=False)
            self.assertIn('two different', repeated['error'])
            compared = self.post_json('/api/compare', {'before': before.name, 'after': after.name})
        self.assertEqual((compared['before_top'], compared['after_bottom']), (before.name, after.name))
        self.assertEqual(compared_sources, [(before / 'preview' / name, after / 'preview' / name)
                                            for name in ('angles.jpg', 'timeline.jpg')])
        self.assertEqual(set(compared['artifact_urls']), {'angles.jpg', 'timeline.jpg'})
        status, _, image = self.request('GET', compared['artifact_urls']['angles.jpg'])
        self.assertEqual((status, image), (200, b'Comparison board'))

    @patch.object(pipeline, 'executables', return_value=FIXTURE_BINARIES)
    def test_served_media_ranges_and_browser_origin(self, _executables):
        job = pipeline.create_job(self.root, {'prompt': 'Local fixture'}, SCRIPT)
        self.mark_ready(job.name, 'preview')
        status_data = self.get_json('/api/jobs/' + job.name)
        clip_url = status_data['preview']['artifact_urls']['reel.mp4']
        status, headers, chunk = self.request('GET', clip_url, headers={'Range': 'bytes=2-5'})
        self.assertEqual(status, 206)
        self.assertEqual(headers['Content-Range'], 'bytes 2-5/10')
        self.assertEqual(chunk, CLIP[2:6])
        status, _, _ = self.request('GET', clip_url, headers={'Range': 'bytes=100-'})
        self.assertEqual(status, 416)
        status, _, _ = self.request('GET', clip_url.rsplit('/', 1)[0] + '/unlisted.txt')
        self.assertIn(status, range(400, 500))
        status, _, _ = self.request('GET', '/', headers={'Host': 'example.invalid'})
        self.assertIn(status, range(400, 500))
        for origin in (None, 'https://example.invalid'):
            with self.subTest(origin=origin):
                headers = {'Content-Type': 'application/json'}
                if origin:
                    headers['Origin'] = origin
                status, _, _ = self.request('POST', '/api/ingest',
                                            body=json.dumps({'path': str(self.input_file)}), headers=headers)
                self.assertIn(status, range(400, 500))
        self.assertFalse((self.root / 'inputs').exists())


if __name__ == '__main__':
    unittest.main()
