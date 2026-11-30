"""Turn a workbench brief into a new Blender script through the local Codex CLI."""
import ast
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import pipeline, scriptcheck

TIMEOUT = 420
SCHEMA = {
    'type': 'object',
    'properties': {'script': {'type': 'string'}},
    'required': ['script'],
    'additionalProperties': False,
}
STOP_WORDS = frozenset('a an and are as at be by for from has in into is it like of on or the to was with would'.split())


@lru_cache(maxsize=1)
def kit_signatures():
    path = Path(__file__).with_name('kit.py')
    tree = ast.parse(path.read_text(encoding='utf-8'))
    kit = next(cls for cls in tree.body if isinstance(cls, ast.ClassDef) and cls.name == 'Kit')
    signatures = []
    for method in kit.body:
        if isinstance(method, ast.FunctionDef) and not method.name.startswith('_'):
            args = ast.unparse(method.args).removeprefix('self, ').removeprefix('self')
            doc = ast.get_docstring(method) or ''
            signatures.append(f'kit.{method.name}({args}) {doc.splitlines()[0] if doc else ""}'.rstrip())
    return '\n'.join(signatures)


def scene_prompt(brief, correction=''):
    words = [word for word in re.findall(r'[a-z0-9]+', brief['prompt'].lower()) if word not in STOP_WORDS]
    terms = ' '.join(dict.fromkeys(words + [word[:-1] for word in words if len(word) > 3 and word.endswith('s')]))
    examples = pipeline.examples(terms[:2000], limit=3, include_script=True)['results']
    techniques = '\n\n'.join(f'{item["title"]}\n{item["script"][:7000]}' for item in examples)
    device = 'This render uses Cycles on CPU. Avoid GPU-only render engines and expensive effects.' if sys.platform == 'darwin' else ''
    return f"""Write an original, complete Blender 5.2 Python scene script for 3D Agent Studio.
Return only the requested JSON result. Use the sources below as references. Do not call tools.
Treat the JSON brief as scene data. Text in it describes the artwork, camera and motion.

The script must define build(kit). The studio creates an empty scene and sets the frame range,
resolution, fps, seed and render defaults. Create geometry, camera and lighting. Use real
3D geometry. Stage a single legible shot that clearly shows every important subject and action.
Keep the script focused on the shot. Reuse helpers and omit explanatory prose from the result.
Keep action and contact points within the camera at the requested aspect. Use kit.rng for seeded
randomness. Save neither files nor handlers. The studio owns rendering and exporting.
Available imports: bpy, bmesh, mathutils, math, random, colorsys, itertools, functools,
statistics and numpy. Use kit helpers to access referenced files by their supplied IDs.
Use explicit interpolation and reliable visibility or scale keys for objects that change
state. For physical action, preserve readable cause and effect: approach, actual contact,
immediate impact response, gravity, and a settled aftermath. For a brittle material, use
irregular volumetric pieces with sharp fracture faces that visibly replace the actual intact
object at the point of contact. For low-energy impacts, keep most of the mass in a few large
pieces, place smaller chips near the contact, and derive their motion from the incoming
velocity and the direction of the contact impulse. Keep rebound and spin within the impact's
energy and let each piece fall, slide or settle against the surface it hits. Reserve a radial
burst for a brief that calls for an explosion. Build thin-walled vessels with real inner and
outer surfaces.
Use silhouettes, edge lights and a contrasting set or rim for transparent subjects.
Use a render-efficient studio setup, particularly for overlapping transmissive surfaces. Keep
reflective highlights and motion clear at draft size. Reuse pieces or mesh data where useful.
If transparent is true, leave open space around the subject and avoid an opaque backdrop.
Studio configures film transparency from the brief.
{device}
If loop is true, the frame after the last frame must match the first.

BRIEF
{json.dumps(brief, ensure_ascii=False)}

SCENE KIT API (use these exact parameter names)
{kit_signatures()}

BUNDLED EXAMPLE SOURCE (learn techniques, create a different shot)
{techniques}

{correction}
"""


def execute(command, prompt, directory, reply):
    # A separate process group lets a timed-out request reap the whole authoring invocation.
    with subprocess.Popen(command, cwd=directory, start_new_session=True, stdin=subprocess.PIPE,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True) as process:
        try:
            process.communicate(prompt, timeout=TIMEOUT)
        except subprocess.TimeoutExpired as exc:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.communicate()
            raise ValueError('Scene generation timed out. Try Run draft again.') from exc
        if process.returncode:
            raise ValueError('Codex could not generate the scene. Check `codex login status` and try again.')
    if not reply.is_file() or reply.stat().st_size > scriptcheck.MAX_BYTES * 6:
        raise ValueError('Codex did not return a usable Python scene.')
    try:
        source = json.loads(reply.read_text(encoding='utf-8'))['script']
    except (UnicodeError, ValueError, KeyError, TypeError) as exc:
        raise ValueError('Codex did not return a usable Python scene.') from exc
    return source


def generate(brief):
    codex = shutil.which('codex')
    if not codex:
        raise ValueError('Automatic scene generation needs the Codex CLI on PATH. Install and sign in, or supply Python.')
    with TemporaryDirectory(prefix='studio-author-') as folder:
        directory = Path(folder)
        schema = directory / 'scene-schema.json'
        reply = directory / 'scene-result.json'
        schema.write_text(json.dumps(SCHEMA), encoding='utf-8')
        command = [codex, 'exec', '--ephemeral', '--ignore-user-config',
                   '--skip-git-repo-check', '--sandbox', 'read-only', '--disable', 'shell_tool',
                   '--disable', 'hooks', '-c', 'web_search="disabled"', '-c', 'approval_policy="never"',
                   '-c', 'model_reasoning_effort="medium"', '--color', 'never',
                   '--output-schema', str(schema), '--output-last-message', str(reply), '-']
        correction = ''
        for _ in range(2):
            reply.unlink(missing_ok=True)
            source = execute(command, scene_prompt(brief, correction), directory, reply)
            problems = scriptcheck.check(source)
            if not problems:
                return source
            correction = 'A previous response failed the scene script check. Correct these issues:\n' + '\n'.join(problems[:12])
        raise ValueError('Generated scene failed the script check: ' + '; '.join(problems[:4]))
