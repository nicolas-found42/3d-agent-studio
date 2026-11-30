# /// script
# requires-python = ">=3.11"
# dependencies = ["zensical==0.1.3"]
# ///
"""Build or preview the repository's canonical Markdown with Zensical."""

import argparse
from pathlib import Path
from posixpath import normpath, relpath
import re
import shutil
import subprocess
from urllib.parse import urlsplit, urlunsplit

from markdown.extensions.toc import slugify

from docs_catalog import stage_catalog
from docs_checks import check_contracts, check_site


DIAGNOSTIC_SOURCES = (
    "assets.py", "cli.py", "ingest.py", "kit.py", "mcp_server.py", "pipeline.py", "runner.py", "worker.py",
)


SKILL_DIRECTORY = Path("skills/3d-agent-studio")
REFERENCE_TOPICS = {
    SKILL_DIRECTORY / "references/operations.md": (
        ("commands", "CLI and MCP tools", "Commands and MCP tools"),
        ("inputs", "Briefs and references", "Brief"),
        ("assets", "Asset sources", "Assets"),
        ("rendering", "Render stages and review evidence", "Stages and evidence"),
    ),
    SKILL_DIRECTORY / "references/kit.md": (
        ("basics", "Scene kit basics", "Module helpers"),
        ("motion", "Time and animation", "Time"),
        ("materials", "Collections and materials", "Collections"),
        ("modeling", "Geometry and modifiers", "Geometry"),
        ("lighting-and-camera", "Lights, world, and camera", "Lights & world"),
        ("inputs-and-figures", "Imports and figures", "Imports"),
        ("physics-and-rendering", "Physics, render settings, and utilities", "Physics"),
    ),
    SKILL_DIRECTORY / "SKILL.md": (
        ("prepare", "Understand, design, and render a draft", "1. Understand the request"),
        ("review", "Review, revise, and deliver", "4. Review honestly"),
    ),
}


def reference_sections(content, topics):
    introduction, *sections = re.split(r"(?m)(?=^## )", content)
    headings = [section.splitlines()[0][3:] for section in sections]
    boundaries = [headings.index(first_heading) for _, _, first_heading in topics]
    if boundaries[0] != 0 or boundaries != sorted(set(boundaries)):
        raise ValueError("Reference topic boundaries are out of order")
    boundaries.append(len(sections))
    return introduction, [
        (slug, title, "".join(sections[start:end]).strip())
        for (slug, title, _), start, end in zip(topics, boundaries, boundaries[1:])
    ]


def heading_links(body):
    return [
        (heading, slugify(heading.replace("`", ""), "-"))
        for heading in re.findall(r"(?m)^#{2,3} (.+)$", body)
    ]


def rewrite_links(content, original, destination, reference_links):
    def rewrite(match):
        target = urlsplit(match[1])
        if target.scheme or target.netloc or target.path.startswith("/"):
            return match[0]
        path = Path(normpath(original.parent / target.path)) if target.path else original
        path = reference_links.get((path, target.fragment), path)
        relative = "" if not target.path and path == destination else relpath(path, destination.parent)
        return "](" + urlunsplit(("", "", relative, target.query, target.fragment)) + ")"

    return re.sub(r"\]\(([^()\s]+)\)", rewrite, content)


def stage_reference(source, path, reference, reference_links):
    # Keep one Markdown source for the bundled skill and the individual Pages topics.
    introduction, topics = reference
    children = source / path.with_suffix("")
    children.mkdir(parents=True, exist_ok=True)
    overview = [rewrite_links(introduction.strip(), path, path, reference_links)]
    for slug, title, body in topics:
        page = f"{slug}.md"
        (children / page).write_text(
            f"# {title}\n\n[Back to the overview](../{path.name})\n\n"
            + rewrite_links(body, path, path.with_suffix("") / page, reference_links) + "\n"
        )
        relative = f"{path.stem}/{page}"
        overview.append(f"**[{title}]({relative})**")
        # Keep old overview fragments as jump links. Direct links to entries use topic pages.
        links = []
        for heading, anchor in heading_links(body):
            links.append(f"- [{heading}]({relative}#{anchor}){{ #{anchor} }}")
        overview.append("\n".join(links))
    (source / path).write_text("\n\n".join(overview) + "\n")


def stage_sources(root: Path) -> None:
    source = root / "build/docs-source"
    if source.exists():
        shutil.rmtree(source)

    references = {
        path: reference_sections((root / path).read_text(), topics)
        for path, topics in REFERENCE_TOPICS.items()
    }
    reference_links = {}
    for path, (_, topics) in references.items():
        for slug, _, body in topics:
            target = path.with_suffix("") / f"{slug}.md"
            for _, anchor in heading_links(body):
                reference_links[path, anchor] = target
            for anchor in re.findall(r'<a id="([^"]+)"></a>', body):
                reference_links[path, anchor] = target

    paths = [
        root / "index.md",
        root / "GLOSSARY.md",
        root / "LICENSE",
        root / "mcp.json",
        root / "acceptance/README.md",
        root / "tools/build_example_index.py",
        root / "tools/run_acceptance.py",
        root / "tools/review/diversity.py",
        *(root / "src/agent_studio" / name for name in DIAGNOSTIC_SOURCES),
        *root.glob("docs/*.md"),
        *(
            page
            for folder in ("install", "examples", "verification", "library-review", "reference")
            for page in (root / "docs" / folder).glob("*.md")
        ),
        *root.glob("docs/assets/*"),
        *root.glob("skills/3d-agent-studio/**/*.md"),
        *root.glob("acceptance/*/acceptance.json"),
        *root.glob("acceptance/*/scene.py"),
        *root.glob("acceptance/*/inputs/CREDITS.txt"),
        *root.glob("acceptance/*/result/*.jpg"),
        *root.glob("acceptance/*/result/*.mp4"),
        *root.glob("acceptance/*/result/*review.json"),
    ]
    for path in paths:
        if path.is_file():
            relative = path.relative_to(root)
            target = source / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if relative in references:
                stage_reference(source, relative, references[relative], reference_links)
            elif path.suffix == ".md":
                target.write_text(rewrite_links(path.read_text(), relative, relative, reference_links))
            else:
                shutil.copyfile(path, target)
    stage_catalog(root, source)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("build", "serve"))
    parser.add_argument("--update-urls", action="store_true", help="Record new URLs after a verified build")
    parser.add_argument("--baseline-ref", help="Protect the URL inventory from this Git revision as well")
    args = parser.parse_args()
    if (args.update_urls or args.baseline_ref) and args.mode != "build":
        parser.error("URL checks require build")

    root = Path(__file__).resolve().parents[1]
    stage_sources(root)
    command = ["zensical", args.mode]
    if args.mode == "build":
        command.extend(("--clean", "--strict"))
        check_contracts(root)
    subprocess.run(command, cwd=root, check=True)
    if args.mode == "build":
        check_site(root, update_urls=args.update_urls, baseline_ref=args.baseline_ref)


if __name__ == "__main__":
    main()
