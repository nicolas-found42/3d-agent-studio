"""Check the handwritten scene kit reference against the script-facing Python API."""

import ast
from copy import deepcopy
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / 'src/agent_studio/kit.py'
OUT = ROOT / 'skills/3d-agent-studio/references/kit.md'


def signature(function, *, bound=False):
    arguments = deepcopy(function.args)
    if bound:
        (arguments.posonlyargs or arguments.args).pop(0)
    return ast.unparse(arguments), ast.unparse(function.returns) if function.returns else None


def scene_exports():
    """Collect named definitions and the public state exposed to build(kit)."""
    module = ast.parse(KIT.read_text())
    functions = {
        node.name: signature(node) for node in module.body
        if isinstance(node, ast.FunctionDef) and not node.name.startswith('_')
    }
    classes = {
        node.name: node for node in module.body
        if isinstance(node, ast.ClassDef) and not node.name.startswith('_')
    }
    constructors = {
        name: next(node for node in definition.body
                   if isinstance(node, ast.FunctionDef) and node.name == '__init__')
        for name, definition in classes.items()
    }
    constants = {
        target.id: None for node in module.body if isinstance(node, ast.Assign)
        for target in node.targets if isinstance(target, ast.Name) and target.id.isupper()
    }
    methods = {
        f'kit.{node.name}': signature(node, bound=True) for node in classes['Kit'].body
        if isinstance(node, ast.FunctionDef) and not node.name.startswith('_')
    }
    aliases = {
        f'kit.{node.targets[0].id}': functions[node.value.args[0].id]
        for node in classes['Kit'].body
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name) and node.value.func.id == 'staticmethod'
        and not node.targets[0].id.startswith('_')
    }
    # The job path and render context belong to Studio, rather than the scene contract.
    attributes = {
        f'kit.{child.attr}': None for child in ast.walk(constructors['Kit'])
        if isinstance(child, ast.Attribute) and isinstance(child.ctx, ast.Store)
        and isinstance(child.value, ast.Name) and child.value.id == 'self'
        and not child.attr.startswith('_') and child.attr not in {'ctx', 'job'}
    }
    return {
        **functions, **{name: signature(node) for name, node in constructors.items()},
        **constants, **methods, **aliases, **attributes,
    }


def entries(path, heading_level=3):
    content = path.read_text()
    matches = list(re.finditer(r'(?m)^#{2,3} (.+)$', content))
    result = {}
    for match, end in zip(matches, [item.start() for item in matches[1:]] + [len(content)]):
        if not match.group().startswith('#' * heading_level + ' '):
            continue
        name = match[1]
        if not (name.startswith('`') and name.endswith('`')):
            continue
        name = name[1:-1]
        if name in result:
            raise ValueError(f'{path}: duplicate entry {name}')
        result[name] = content[match.end():end]
    return result


def check_entries(path, expected):
    documented = entries(path)
    if documented.keys() != expected.keys():
        raise ValueError(f'{path}: missing entries {sorted(expected.keys() - documented.keys())}; '
                         f'obsolete entries {sorted(documented.keys() - expected.keys())}')
    for name, expected_signature in expected.items():
        body = documented[name]
        if not re.search(r'\]\([^ )]*learn\.md#[^ )]+\)', body):
            raise ValueError(f'{path}: {name} needs a link to Learn')
        signatures = re.findall(r'(?ms)^```python\n(.*?)^```$', body)
        if expected_signature is None:
            if signatures:
                raise ValueError(f'{path}: {name} is not callable')
            continue
        if len(signatures) != 1:
            raise ValueError(f'{path}: {name} needs exactly one Python signature')
        node, = ast.parse(signatures[0]).body
        if isinstance(node, ast.ClassDef) and node.name == name:
            node, = node.body
            declared_name = '__init__'
        else:
            declared_name = name.rsplit('.', 1)[-1]
        if not isinstance(node, ast.FunctionDef) or node.name != declared_name or signature(node) != expected_signature:
            raise ValueError(f'{path}: stale signature for {name}; source is {expected_signature}')


def check():
    check_entries(OUT, scene_exports())


if __name__ == '__main__':
    check()
    print('Scene kit reference matches the public script contract.')
