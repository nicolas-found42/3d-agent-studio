# 3D Agent Studio

Render editable Blender animations from briefs, Python scene scripts, and reference files. Studio runs Blender locally and packages a silent MP4, the Blender project, and review boards.

[Documentation](https://nicolas-found42.github.io/3d-agent-studio/) · [Terminal quick start](docs/quickstart.md) · [Workbench quick start](docs/workbench.md) · [Agent quick start](docs/verification/agent-install.md) · [Example library](https://nicolas-found42.github.io/3d-agent-studio/docs/example-library/)

[![Slow camera move through a stone nave with stained glass and morning light](docs/assets/gothic-nave.webp)](docs/examples/gothic-nave.md)

*Gothic Nave. [Brief, draft clip, and review boards](docs/examples/gothic-nave.md).*

## Get started

### Open the browser workbench

Use the [Workbench quick start](docs/workbench.md) to render a bundled scene, generate one from a brief with Codex, or supply Python.

### Use from a terminal

Follow [First render](docs/quickstart.md) to write a scene and produce a two-second draft.

### Use from an agent

Follow the [agent quick start](docs/verification/agent-install.md) to connect over MCP, render a draft, and open its review boards. A shell-capable agent can use the [terminal quick start](docs/quickstart.md) with the [Studio skill](skills/3d-agent-studio/SKILL.md).

## How a render works

[Learn](docs/learn.md) explains briefs, scene scripts, and review. The [render workflow](docs/workflow.md) shows how to attach inputs, revise a draft, and approve a master.

## Documentation

- [CLI reference](docs/reference/cli.md) and [MCP tools](skills/3d-agent-studio/references/operations.md#commands-and-mcp-tools)
- [Scene kit reference](skills/3d-agent-studio/references/kit.md)
- [Troubleshoot a past Studio failure](docs/diagnostics.md)
- [Agent compatibility evidence](docs/compatibility.md) and [v0.3.0 migration](docs/v0.3.0.md)

## Verification

From the checkout root, run the suite and package checks.

```sh
uv run --locked --extra mcp python -m unittest discover -s tests -v
STUDIO_RENDER_TESTS=1 uv run --locked --extra mcp python -m unittest tests.test_workflow.Render -v
uv lock --check
uv build
```

See the [render and browser checks](docs/verification/render-checks.md) and the [documentation checks](docs/publishing.md#preview-a-change).

[MIT license](LICENSE)
