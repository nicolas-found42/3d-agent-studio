# Command-line reference

## Runtime

Use Python 3.11 or newer, Blender 5.2 or newer, and FFmpeg with the `libx264` encoder and FFprobe. Install with [uv](https://docs.astral.sh/uv/) or install the checkout into a virtual environment with pip. Studio uses POSIX file locking. Run the renderer on macOS or Linux.

| Environment variable | Behavior |
| --- | --- |
| `STUDIO_OUTPUT_ROOT` | Job root when the [`--output-root`](#output-root) option is omitted. |
| `STUDIO_BLENDER` | Absolute executable path to use in place of Blender on PATH. |
| `STUDIO_FFMPEG` | Absolute executable path to use in place of FFmpeg on PATH. |
| `STUDIO_FFPROBE` | Absolute executable path to use in place of FFprobe on PATH. |

## Output root

Pass `--output-root PATH` before the CLI subcommand, or at startup for [`3d-agent-studio-mcp`](#3d-agent-studio-mcp). Studio expands and resolves the path. If the option and environment variable are absent, Studio uses `~/3d-agent-studio-jobs`. See [jobs and job roots](../learn.md#jobs-and-job-roots).

## Command conventions

Run `3d-agent-studio COMMAND` or use `uv run --locked 3d-agent-studio COMMAND` in a checkout. JSON inputs accept a literal object or `@file.json`. Most subcommands print JSON. An application error prints an `error` field and exits with status 1. Add `--help` to see the parser's usage.

## `3d-agent-studio-mcp`

Starts the [MCP server](../../skills/3d-agent-studio/references/operations.md#commands-and-mcp-tools) on stdio. Install the `mcp` extra before starting it. Set its [job root](../learn.md#jobs-and-job-roots) with [`--output-root`](#output-root).

## `3d-agent-studio`

Runs a Studio subcommand. Set a [job root](../learn.md#jobs-and-job-roots) with [`--output-root`](#output-root).

### `doctor`

Reports runtime versions, the job root, supported formats, and the brief schema. Fails if Blender, FFmpeg, FFprobe, or the encoder is missing. See [local execution](../learn.md#local-execution).

### `brief`

`brief BRIEF` validates and returns the normalized [brief](../learn.md#briefs). It reports unsupported fields and invalid values.

### `ingest`

`ingest PATH [--role ROLE] [--max-frames N]` copies a [reference](../learn.md#references-and-assets) and returns its ID, metadata, and local paths. The file kind, default roles, and video handling are in the [input reference](../../skills/3d-agent-studio/references/operations.md#references).

### `check`

`check SCRIPT` reads a [scene script](../learn.md#scene-scripts-and-the-scene-kit) and prints `ok` and `problems` without running Blender. Inspect `ok` for findings. Reporting script problems is a successful command invocation.

### `probe`

`probe BRIEF SCRIPT [--wait]` queues a [probe](../learn.md#render-stages). It returns the job ID, stage, state, and directory. With `--wait`, it prints the job status and exits unsuccessfully for a terminal failure or timeout.

### `draft`

`draft BRIEF SCRIPT [--wait]` queues a probe followed by the [draft](../learn.md#render-stages). `draft --job JOB_ID [--wait]` uses an existing successful probe. With `--wait`, it prints the job status when the preview settles.

### `status`

`status JOB_ID` returns a [job](../learn.md#jobs-and-job-roots) with its brief, script, and stage records. Unknown jobs and invalid evidence are errors.

### `diagnostics`

`diagnostics [--job JOB_ID] [--operation ID] [--since TIME] [--until TIME] [--after CURSOR] [--limit N]` returns a page of retained local events. See [operation history](../learn.md#operation-history) and the [diagnostics guide](../diagnostics.md#retrieve-evidence) for interpreting missing or incomplete evidence.

### `compare`

`compare BEFORE AFTER` returns matching draft boards stacked with the older result on top. Requires two ready, compatible previews. See [review and revisions](../learn.md#review-and-revisions).

### `finalize`

`finalize JOB_ID REVIEW [--budget-minutes N] [--quality standard|fast] [--samples N] [--wait]` queues the master from the [review evidence](../learn.md#review-and-revisions). The review object contains `hashes` and `notes`. The command returns a job and render plan or, with `--wait`, its final status. It rejects stale evidence and estimates that exceed the budget.

### `examples`

`examples [QUERY] [--tag TAG] [--limit N] [--script]` searches the bundled [scene scripts](../learn.md#scene-scripts-and-the-scene-kit). Repeat `--tag` to supply multiple tags. The default limit is 8 and the maximum is 12. Add `--script` to include each match's source.

### `serve`

`serve [--port PORT] [--no-browser]` starts the [Workbench](../workbench.md) against the configured [job root](../learn.md#jobs-and-job-roots). It listens on `127.0.0.1`, defaults to port `8765`, and accepts port `0` to choose a free port. Use `--no-browser` to print the URL without opening a tab. Stop the server with Ctrl+C. Restart it after editing the server code or packaged assets.
