"""Check Studio documentation against source and verify the finished Pages artifact."""

import argparse
import ast
from html.parser import HTMLParser
import inspect
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tomllib
from unittest.mock import patch
from urllib.parse import unquote, urljoin, urlsplit

from markdown import Markdown

from kit_reference import OUT, check_entries, entries, scene_exports, signature


MCP_REFERENCE = Path("skills/3d-agent-studio/references/operations.md")
CLI_REFERENCE = Path("docs/reference/cli.md")
FENCE = re.compile(r"(?ms)^([ \t]*)(`{3,})([^\n]*)\n(.*?)^\1\2[ \t]*$")
MARKDOWN_LINK = re.compile(r"(?<!!)\[([^\]\n]+)\]\(([^ )]+)\)")
INLINE_CODE = re.compile(r"`([^`\n]+)`")
URLS = Path("docs/site-urls.txt")


class ParsedHTML(HTMLParser):
    def __init__(self, content):
        super().__init__(convert_charrefs=True)
        self.anchors = set()
        self.article_anchors = set()
        self.links = []
        self.in_article = False
        self.feed(content)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "article":
            self.in_article = True
        if anchor := attrs.get("id") or (attrs.get("name") if tag == "a" else None):
            self.anchors.add(anchor)
            if self.in_article:
                self.article_anchors.add(anchor)
        for attribute in ("href", "src", "poster"):
            if value := attrs.get(attribute):
                self.links.append(value)
        for candidate in attrs.get("srcset", "").split(","):
            if values := candidate.strip().split():
                self.links.append(values[0])

    def handle_endtag(self, tag):
        if tag == "article":
            self.in_article = False


def public_urls(site):
    pages = {}
    urls = set()
    for file in sorted(site.rglob("*.html")):
        path = "/" + file.relative_to(site).as_posix().removesuffix("index.html")
        page = ParsedHTML(file.read_text())
        pages[path] = page
        urls.add(path)
        urls.update(f"{path}#{anchor}" for anchor in page.article_anchors)
    return pages, urls


def check_site(root, *, update_urls=False, baseline_ref=None):
    site = root / "build/docs-site"
    pages, urls = public_urls(site)
    settings = tomllib.loads((root / "zensical.toml").read_text())["project"]
    site_url = urlsplit(settings["site_url"])
    errors = set()
    for path, page in pages.items():
        for link in page.links:
            target = urlsplit(urljoin(settings["site_url"] + path.lstrip("/"), link))
            if (target.scheme, target.netloc) != (site_url.scheme, site_url.netloc):
                continue
            if not target.path.startswith(site_url.path):
                if not urlsplit(link).netloc:
                    errors.add(f"{path}: local link leaves the site: {link}")
                continue
            public_path = "/" + unquote(target.path.removeprefix(site_url.path))
            public_path = public_path.removesuffix("index.html")
            rendered = pages.get(public_path) or pages.get(public_path.rstrip("/") + "/")
            if rendered is not None:
                if target.fragment and unquote(target.fragment) not in rendered.anchors:
                    errors.add(f"{path}: missing anchor in {link}")
            elif not (site / public_path.lstrip("/")).is_file():
                errors.add(f"{path}: missing destination {link}")

    baseline = root / URLS
    old_urls = set(baseline.read_text().splitlines())
    protected_urls = old_urls.copy()
    if baseline_ref:
        revision = subprocess.check_output(
            ["git", "rev-parse", "--verify", "--end-of-options", f"{baseline_ref}^{{commit}}"],
            text=True, cwd=root,
        ).strip()
        if subprocess.check_output(["git", "ls-tree", revision, "--", str(URLS)], cwd=root):
            previous = subprocess.check_output(["git", "show", f"{revision}:{URLS}"], text=True, cwd=root)
            protected_urls.update(previous.splitlines())
    for lost in protected_urls - urls:
        errors.add(f"Published URL removed: {lost}. Restore its page, redirect, or anchor alias.")
    if errors:
        raise ValueError("\n".join(sorted(errors)))
    if update_urls:
        baseline.write_text("\n".join(sorted(urls)) + "\n")
    elif added := urls - old_urls:
        raise ValueError(f"{len(added)} new published URLs. Run the docs build with --update-urls.")
    print(f"Verified {len(pages)} published pages and {len(urls)} URLs and anchors.")


class CapturedParser(Exception):
    """Stop the CLI before execution and inspect the parser it built."""


def cli_contract(main):
    def capture(parser):
        raise CapturedParser(parser)

    try:
        with patch.object(argparse.ArgumentParser, "parse_args", capture):
            main()
    except CapturedParser as result:
        parser, = result.args
    subcommands = {}
    root_flags = set()
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            subcommands.update(action.choices)
        else:
            root_flags.update(set(action.option_strings) - {"-h", "--help"})
    return root_flags, subcommands


def compare_names(label, actual, documented):
    missing = set(actual) - set(documented)
    obsolete = set(documented) - set(actual)
    if missing or obsolete:
        raise ValueError(f"{label}: missing {sorted(missing)}; obsolete {sorted(obsolete)}")


def check_cli(root, cli, mcp_server, pipeline):
    path = root / CLI_REFERENCE
    documented = entries(path)
    root_flags, commands = cli_contract(cli.main)
    compare_names(CLI_REFERENCE, commands, documented)
    for name, body in documented.items():
        expected = {option for action in commands[name]._actions for option in action.option_strings}
        expected -= {"--help", "-h"}
        compare_names(f"{CLI_REFERENCE}#{name}", expected, re.findall(r"--[a-z][a-z-]*", body))
        if not re.search(r"\]\(\.\./learn\.md#[^ )]+\)", body):
            raise ValueError(f"{CLI_REFERENCE}#{name}: missing Learn link")

    content = path.read_text()
    global_flags = re.findall(r"`(--[a-z][a-z-]*) [A-Z]+`", content.split("## Command conventions", 1)[0])
    mcp_flags, _ = cli_contract(mcp_server.main)
    compare_names("CLI global flags", root_flags, global_flags)
    compare_names("MCP server flags", mcp_flags, global_flags)
    project = tomllib.loads((root / "pyproject.toml").read_text())["project"]
    compare_names("Package scripts", project["scripts"], entries(path, heading_level=2))
    environment = {node.value for node in ast.walk(ast.parse(inspect.getsource(pipeline)))
                   if isinstance(node, ast.Constant) and isinstance(node.value, str)
                   and re.fullmatch(r"STUDIO_[A-Z0-9_]+", node.value)}
    environment.update(pipeline.RUNTIME_OVERRIDES.values())
    compare_names("Runtime environment variables", environment, re.findall(r"(?m)^\| `(STUDIO_[A-Z0-9_]+)`", content))
    return commands, root_flags


def check_input_contract(root, assets, ingest, pipeline):
    operations = (root / MCP_REFERENCE).read_text()
    fields = operations.split("## Brief\n", 1)[1].split("## References\n", 1)[0]
    compare_names("Brief fields", pipeline.FIELDS, re.findall(r"(?m)^\| `(\w+)` \|", fields))
    references, sources = operations.split("## References\n", 1)[1].split("## Assets\n", 1)
    kinds = re.findall(r"(?m)^\| `(\w+)` \| ([^|]+)\| ([^|]+)\|", references)
    compare_names("Reference kinds", ingest.KINDS, [kind for kind, _, _ in kinds])
    for kind, extensions, roles in kinds:
        compare_names(f"{kind} extensions", ingest.KINDS[kind], re.findall(r"`(\.\w+)`", extensions))
        compare_names(f"{kind} roles", ingest.ROLES[kind], re.findall(r"`(\w+)`", roles))
    compare_names("Asset sources", assets.SOURCES, re.findall(r"(?m)^\| [^`|]+ \| `(\w+):", sources))


def known_export_links(root, kit, mcp, cli):
    links = {name: (OUT.relative_to(root), name) for name in kit}
    links.update({name: (MCP_REFERENCE, name) for name in mcp})
    links.update({name: (CLI_REFERENCE, name) for name in cli})
    links.update({
        "3d-agent-studio": (CLI_REFERENCE, "3d-agent-studio"),
        "3d-agent-studio-mcp": (CLI_REFERENCE, "3d-agent-studio-mcp"),
        "--output-root": (CLI_REFERENCE, "output-root"),
        "build(kit)": (MCP_REFERENCE, "script-contract"),
    })
    return links


def check_cross_links(path, root, links):
    content = FENCE.sub("", path.read_text())

    def export_name(mention):
        if mention in links:
            return mention
        if match := re.match(r"((?:kit\.|studio_)\w+)(?:\(|$)", mention):
            return match[1]
        return None

    def validate(match):
        label, link = match.groups()
        target = urlsplit(link)
        for mention in INLINE_CODE.findall(label):
            name = export_name(mention)
            if name is None:
                continue
            dest = (path.parent / target.path).resolve().relative_to(root)
            if links.get(name) != (dest, target.fragment):
                raise ValueError(f"{path}: {name} must link to its entry")
        return ""

    content = MARKDOWN_LINK.sub(validate, content)
    missing = {name for mention in INLINE_CODE.findall(content) if (name := export_name(mention))}
    if missing:
        raise ValueError(f"{path}: link exports to Reference: {sorted(missing)}")


def check_python(source, label, namespaces, scriptcheck):
    compile(source, str(label), "exec")
    tree = ast.parse(source)
    if any(isinstance(node, ast.FunctionDef) and node.name == "build" for node in tree.body):
        problems = scriptcheck.check(source)
        if problems:
            raise ValueError(f"{label}: {'; '.join(problems)}")
    for node in ast.walk(tree):
        if not isinstance(node, ast.Attribute) or not isinstance(node.value, ast.Name) or node.value.id != "kit":
            continue
        if f"kit.{node.attr}" not in namespaces:
            raise ValueError(f"{label}: unknown scene kit member {node.attr}")

    # Binding dummy values checks arity and keyword spelling without importing bpy.
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        func = node.func
        if not isinstance(func.value, ast.Name) or func.value.id != "kit":
            continue
        member = namespaces[f"kit.{func.attr}"]
        if member is None:
            raise ValueError(f"{label}: kit.{func.attr} is not callable")
        arglist = ast.parse(f"def f({member[0]}): ...").body[0].args
        if any(isinstance(arg, ast.Starred) for arg in node.args) or any(kw.arg is None for kw in node.keywords):
            raise ValueError(f"{label}: use explicit arguments so the example can be checked")
        positional = arglist.posonlyargs + arglist.args
        required = len(positional) - len(arglist.defaults)
        default = inspect.Parameter.empty
        parameters = [
            inspect.Parameter(arg.arg, inspect.Parameter.POSITIONAL_ONLY if index < len(arglist.posonlyargs)
                              else inspect.Parameter.POSITIONAL_OR_KEYWORD,
                              default=default if index < required else None)
            for index, arg in enumerate(positional)
        ]
        if arglist.vararg:
            parameters.append(inspect.Parameter(arglist.vararg.arg, inspect.Parameter.VAR_POSITIONAL))
        parameters.extend(inspect.Parameter(arg.arg, inspect.Parameter.KEYWORD_ONLY,
                                            default=default if value is None else None)
                          for arg, value in zip(arglist.kwonlyargs, arglist.kw_defaults))
        if arglist.kwarg:
            parameters.append(inspect.Parameter(arglist.kwarg.arg, inspect.Parameter.VAR_KEYWORD))
        try:
            inspect.Signature(parameters).bind(*([None] * len(node.args)), **{kw.arg: None for kw in node.keywords})
        except TypeError as exc:
            raise ValueError(f"{label}: kit.{func.attr}: {exc}") from exc


def check_examples(path, kit, pipeline, scriptcheck, commands, root_flags, *, root):
    content = path.read_text()
    for match in FENCE.finditer(content):
        label = f"{path.relative_to(root)}:{content.count(chr(10), 0, match.start()) + 1}"
        indent, _, language, raw = match.groups()
        source = "\n".join(line.removeprefix(indent) for line in raw.splitlines()) + "\n"
        if language.strip() == "python":
            check_python(source, label, kit, scriptcheck)
        elif language.strip() in {"sh", "bash"}:
            subprocess.run(["bash", "-n"], input=source, text=True, check=True)
            for script in re.findall(r"<<['\"]?PY['\"]?\n(.*?)^PY$", source, re.M | re.S):
                check_python(script, label, kit, scriptcheck)
            for line in source.replace("\\\n", " ").splitlines():
                call = re.search(r"^\s*(?:uv run --locked )?3d-agent-studio\s+(.+)", line)
                # Quoted JSON and Python script paths are checked independently of the command flags.
                if not call:
                    continue
                args = shlex.split(call[1])
                while args and args[0] in root_flags:
                    del args[:2]
                if not args or args[0] not in commands:
                    raise ValueError(f"{label}: unknown Studio CLI command {args}")
                try:
                    commands[args[0]].parse_args(args[1:])
                except SystemExit as exc:
                    raise ValueError(f"{label}: invalid Studio CLI arguments") from exc
                for arg in args[1:]:
                    if arg.startswith("{") and "prompt" in arg:
                        pipeline.validate_brief(json.loads(arg))
        elif language.strip() == "json":
            data = json.loads(source)
            if isinstance(data, dict) and "prompt" in data:
                pipeline.validate_brief(data)
        elif language.strip() == "toml":
            tomllib.loads(source)
        elif language.strip() not in {"output", "pseudocode"}:
            raise ValueError(f"{label}: unknown fenced block type {language!r}")
    if re.search(r"(?m)^\s*`{3,}", FENCE.sub("", content)):
        raise ValueError(f"{path}: unclosed or unrecognized code fence")


def source_markdown(root):
    return sorted([
        *root.glob("*.md"), *root.glob("docs/**/*.md"),
        *root.glob("skills/**/*.md"), *root.glob("acceptance/**/*.md"),
    ])


def check_source_links(root, paths):
    markdown = Markdown(extensions=["toc", "fenced_code", "attr_list", "md_in_html", "tables"])
    pages = {path: ParsedHTML(markdown.reset().convert(path.read_text())) for path in paths}
    errors = set()
    for source, page in pages.items():
        for link in page.links:
            target = urlsplit(link)
            if target.scheme or target.netloc:
                continue
            target_path = (source.parent / unquote(target.path)).resolve() if target.path else source
            if not target_path.exists():
                errors.add(f"{source.relative_to(root)}: missing destination {link}")
            elif target.fragment and target_path in pages:
                if unquote(target.fragment) not in pages[target_path].anchors:
                    errors.add(f"{source.relative_to(root)}: missing anchor in {link}")
    if errors:
        raise ValueError("\n".join(sorted(errors)))


def check_contracts(root):
    sys.path.insert(0, str(root / "src"))
    from agent_studio import assets, cli, ingest, mcp_server, pipeline, scriptcheck

    kit = scene_exports()
    check_entries(OUT, kit)
    module = ast.parse(Path(mcp_server.__file__).read_text())
    mcp = {
        node.name: signature(node) for node in ast.walk(module)
        if isinstance(node, ast.FunctionDef) and any(
            isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)
            and isinstance(decorator.func.value, ast.Name) and decorator.func.value.id == "server"
            and decorator.func.attr == "tool" for decorator in node.decorator_list
        )
    }
    check_entries(root / MCP_REFERENCE, mcp)
    commands, root_flags = check_cli(root, cli, mcp_server, pipeline)
    check_input_contract(root, assets, ingest, pipeline)
    links = known_export_links(root, kit, mcp, commands)
    guides = (
        "learn.md", "quickstart.md", "workbench.md", "workflow.md", "agents.md", "marketplace.md",
        "diagnostics.md", "verification/agent-install.md",
    )
    for path in [*(root / "docs" / name for name in guides), *root.glob("docs/install/*.md")]:
        check_cross_links(path, root, links)
    paths = source_markdown(root)
    for path in paths:
        check_examples(path, kit, pipeline, scriptcheck, commands, root_flags, root=root)
    check_source_links(root, paths)
    print(f"Checked examples and source links in {len(paths)} Markdown files, "
          f"{len(kit)} scene kit entries, {len(mcp)} MCP tools, and {len(commands)} CLI subcommands.")
