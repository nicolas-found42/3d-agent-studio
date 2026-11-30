"""OS process restrictions for Blender jobs running automatically authored scenes."""
import json
from pathlib import Path
import shutil
import sys


def helper():
    binary = {'darwin': 'sandbox-exec', 'linux': 'bwrap'}.get(sys.platform)
    found = shutil.which(binary) if binary else None
    if not found:
        raise ValueError('Automatic scenes need a Blender sandbox (sandbox-exec on macOS or bubblewrap on Linux).')
    return found


def seatbelt(binary, job, stage, support):
    app = next((parent for parent in binary.parents if parent.suffix == '.app'), None)
    if not app:
        installed = Path('/Applications/Blender.app')
        app = installed if installed.is_dir() else binary.parent

    def locations(kind, paths):
        return ' '.join(f'({kind} {json.dumps(str(path), ensure_ascii=False)})' for path in paths)

    protected = ('/Users', '/Volumes', '/private/tmp', '/private/var/folders', '/private/var/root',
                 Path.home(), job.parent)
    readable = (app, support, job)
    executables = (binary, '/bin/bash', app / 'Contents/MacOS/Blender')
    return f'''(version 1)
(allow default)
(deny network*)
(deny process-exec process-fork)
(allow process-exec {locations('literal', executables)})
(deny file-read-data {locations('subpath', protected)})
(allow file-read-data {locations('subpath', readable)} {locations('literal', [*executables, support.parent])})
(deny file-write*)
(allow file-write* {locations('subpath', [stage])})
(deny file-write* {locations('literal', [stage / 'state.json', stage / 'run.log'])})
(allow file-write-data (literal "/dev/null"))
'''


def bubblewrap(job, stage, support, binary):
    prefix = ['--die-with-parent', '--new-session', '--unshare-pid', '--unshare-net',
              '--proc', '/proc', '--dev', '/dev']
    standard = tuple(Path(path) for path in ('/usr', '/bin', '/lib', '/lib64', '/etc/fonts', '/etc/ld.so.cache'))
    for path in (*standard, support, job):
        if path.exists():
            prefix.extend(('--ro-bind', str(path), str(path)))
    if not any(binary.is_relative_to(path) for path in standard):
        prefix.extend(('--ro-bind', str(binary.parent), str(binary.parent)))
    if Path('/dev/dri').exists():
        prefix.extend(('--dev-bind', '/dev/dri', '/dev/dri'))
    prefix.extend(('--bind', str(stage), str(stage)))
    for path in (stage / 'state.json', stage / 'run.log'):
        prefix.extend(('--ro-bind', str(path), str(path)))
    return prefix


def wrap(command, job, stage, support, env):
    sandbox = helper()
    scratch = stage / '.runtime'
    scratch.mkdir(mode=0o700, exist_ok=True)
    binary = Path(command[0]).resolve()
    env = {**env, 'HOME': str(scratch), 'TMPDIR': str(scratch), 'TMP': str(scratch), 'TEMP': str(scratch),
           'XDG_CACHE_HOME': str(scratch), 'XDG_CONFIG_HOME': str(scratch)}
    if sys.platform == 'darwin':
        profile = seatbelt(binary, job, stage, support)
        return [sandbox, '-p', profile, *command], env
    return [sandbox, *bubblewrap(job, stage, support, binary), '--', *command], env
