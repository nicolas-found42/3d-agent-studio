# Studio operations

For terminal usage and job root settings, see the [CLI reference](../../../docs/reference/cli.md). For the workflow behind the tools, start in [Learn](../../../docs/learn.md).

## Commands and MCP tools

Connect a local stdio client with the [agent quick start](../../../docs/verification/agent-install.md). Calls that queue work return before Blender finishes.

### `studio_doctor`

```python
def studio_doctor() -> dict[str, Any]: ...
```

Report the root, Blender and FFmpeg runtime, formats, brief schema, and example count. Raises an error when a runtime requirement fails. [Learn](../../../docs/learn.md#local-execution)

### `studio_brief`

```python
def studio_brief(brief: dict[str, Any]) -> dict[str, Any]: ...
```

Return the validated, normalized [brief](#brief). Reports missing, unknown, or invalid fields before rendering. [Learn](../../../docs/learn.md#briefs)

### `studio_ingest`

```python
def studio_ingest(path: str, role: str | None=None, max_frames: int=ingest.DEFAULT_MAX_FRAMES) -> dict[str, Any]: ...
```

Import the local file at an absolute path. Return the reference ID, metadata, and local files. The optional role and video frame cap follow the [input rules](#references). Invalid paths, roles, or inputs are errors. [Learn](../../../docs/learn.md#references-and-assets)

### `studio_examples`

```python
def studio_examples(query: str='', tags: list[str] | None=None, limit: int=6, include_script: bool=False) -> dict[str, Any]: ...
```

Search by query and tags. Returns prompts, tags, and local media paths with optional scene source. Use a limit from 1 to 12. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

### `studio_probe`

```python
def studio_probe(brief: dict[str, Any], script: str) -> dict[str, Any]: ...
```

Queue a probe from a brief and a Python script string. Returns its job ID, stage, state, and directory. Check status for stills and the estimate. Invalid briefs, scripts, and inputs fail before the probe starts. [Learn](../../../docs/learn.md#render-stages)

### `studio_draft`

```python
def studio_draft(brief: dict[str, Any] | None=None, script: str | None=None, job_id: str | None=None) -> dict[str, Any]: ...
```

Pass a ready probe job ID, or a brief and Python script string to queue the probe and preview together. Returns the job ID and first queued stage. Mixing both forms or reusing an already drafted job is an error. [Learn](../../../docs/learn.md#render-stages)

### `studio_status`

```python
def studio_status(job_id: str) -> dict[str, Any]: ...
```

Return job metadata, stage records, paths, estimates, QC, and review hashes. An unknown job, changed files, or invalid artifact evidence can raise an error. [Learn](../../../docs/learn.md#jobs-and-job-roots)

### `studio_diagnostics`

```python
def studio_diagnostics(job_id: str | None=None, operation_id: str | None=None, since: str | None=None, until: str | None=None, after: int=0, limit: int=100) -> dict[str, Any]: ...
```

Read local operation history by job, operation ID, or ISO 8601 time range. Start time is inclusive and end time is exclusive. Limits range from 1 to 500. Pass the returned next_after cursor with the same filters for the next page. Invalid filters raise an error. [Learn](../../../docs/learn.md#operation-history)

### `studio_view`

```python
def studio_view(job_id: str, stage: Literal['probe', 'preview', 'master'], board: Board): ...
```

Return a board as MCP JPEG or PNG image content plus its local path. Board is probe.jpg, references.jpg, timeline.jpg, angles.jpg, seam.jpg, or cover.png. A stage must be ready and contain the requested board. [Learn](../../../docs/learn.md#review-and-revisions)

### `studio_compare`

```python
def studio_compare(before: str, after: str) -> dict[str, Any]: ...
```

Return the comparison directory and image paths. Matching boards stack vertically with before on top. Both drafts must be ready and share orientation, seconds, fps, and loop settings. [Learn](../../../docs/learn.md#review-and-revisions)

### `studio_finalize`

```python
def studio_finalize(job_id: str, hashes: dict[str, str], notes: str, budget_minutes: int | None=None, quality: Literal['standard', 'fast'] | None=None, samples: int | None=None) -> dict[str, Any]: ...
```

Queue the master and return its render plan. The review must supply the current draft hashes and written notes. Optional budget, quality, and samples override the brief. Stale approval, an existing master, or an over-budget plan raises an error. [Learn](../../../docs/learn.md#review-and-revisions)

### Check a script locally

Use the CLI [`check`](../../../docs/reference/cli.md#check) command.

## Brief

Only `prompt` is required. [Learn about briefs](../../../docs/learn.md#briefs).

| Field | Values | Default |
|---|---|---|
| `prompt` | 1–8000 characters: subject, setting, mood, motion, camera | required |
| `references` | up to 200 ingest IDs, or `{id, role, note}` to override the role or explain intent | `[]` |
| `assets` | up to 64 distinct open asset IDs | `[]` |
| `orientation` | `vertical` 9:16 (360×640 / 1080×1920), `horizontal` 16:9 (640×360 / 1920×1080), `square` (360×360 / 1080×1080), `portrait` 4:5 (360×450 / 1080×1350), `ultrawide` 21:9 (840×360 / 2520×1080) | `vertical` |
| `size` | Master `[width, height]` in pixels. Each dimension is even and 64–3840. Its aspect ratio must be within 1% of the orientation. Probe and draft use one-third size, rounded up to even dimensions. | orientation size |
| `transparent` | Render transparent film and RGBA PNG plates. The brief controls transparency. | `false` |
| `matte` | `#RRGGBB` used to flatten transparent renders to MP4 and fill board gutters. | `"#101010"` |
| `seconds` | 2–30 | 6 |
| `fps` | 24, 30, 60, 120 | 24 |
| `loop` | seamless loop: frame `frames + 1` must equal frame 1 | `false` |
| `seed` | 0–999999 (`kit.rng`, Cycles seed) | 11 |
| `title` | Up to 48 printable ASCII characters | `''` |
| `show_title` | Draws the title in camera. Requires a nonblank title. | `false` |
| `quality` | `standard` refuses an over-budget master; `fast` lowers master samples (floor 16) to fit | `standard` |
| `budget_minutes` | `{probe, draft, master}`, each 1–1440 | 5, 10, 10 |
| `samples` | `{preview, master}` Cycles samples, each 1–4096 | 16, 128 |
| `extras` | `prores` (ProRes 4444 `master.mov`), `png` (keep master frames), `webm` (VP9 `master.webm`) | `[]` |
| `parent` | job ID this revises | `null` |
| `max_references` | 1–500 image references per job, including video frames | 40 |

## References

Ingest identifies the file by its content under `<root>/inputs/ref-…`. The brief attaches it to a job. Video inputs retain extracted frames and metadata. The frame cap defaults to 20 and accepts 1–200. [Learn about references](../../../docs/learn.md#references-and-assets).

| Kind | Extensions | Roles (first is default) | In the script |
|---|---|---|---|
| `image` | `.png`, `.jpg`, `.jpeg`, `.webp`, `.tif`, `.tiff`, `.bmp`, `.gif`, `.heic`, `.heif`, `.exr`, `.hdr` | `subject`, `style`, `composition`, `palette`, `storyboard` | [Load an image](kit.md#kit.image) or [display it on a plane](kit.md#kit.image_plane). |
| `video` | `.mp4`, `.mov`, `.m4v`, `.webm`, `.mkv`, `.avi` | `subject`, `style`, `composition`, `palette`, `storyboard`, `motion` | Also accepts animated GIFs. Reference records provide ordered frame paths and timestamps. |
| `model` | `.glb`, `.gltf`, `.obj`, `.fbx`, `.usd`, `.usda`, `.usdc`, `.usdz`, `.blend`, `.stl`, `.ply` | `asset` | [Import a model](kit.md#kit.import_model) and [play an embedded action](kit.md#kit.play_animation). Use self-contained glTF files. |
| `data` | `.csv`, `.tsv`, `.json` | `data` | [Read a table or JSON value](kit.md#kit.data). |
| `vector` | `.svg` | `logo`, `asset` | [Import a filled SVG](kit.md#kit.svg). |
| `font` | `.ttf`, `.otf` | `font` | [Use the font ID on text](kit.md#kit.text). |
| `text` | `.txt`, `.md` | `shotlist`, `notes` | [Read its text](kit.md#kit.read_text). |

## Assets

Asset IDs are resolved before Blender runs, cached under `<root>/assets-cache`, hash-pinned, and credited in the job's `CREDITS.txt`. Studio accepts CC0, public domain, attributed CC-BY, and supported font licenses. NASA assets use their source media guidelines. The resolver rejects NC, ND, SA, unknown, or missing license labels.

| Source | ID form | Contents |
|---|---|---|
| Poly Haven | `polyhaven:<slug>[@1k\|2k\|4k]` | HDRIs, PBR textures, models |
| ambientCG | `ambientcg:<AssetId>[@1K\|2K\|4K]` | PBR materials, HDRIs |
| Fontsource | `fontsource:<id>[@weight][:italic]` | Fonts |
| Khronos glTF samples | `khronos:<ModelName>` | CC0/CC-BY sample models only (e.g. `khronos:Fox`, a rigged walking fox, CC0 AND CC-BY-4.0) |
| Wikimedia Commons | `wikimedia:File:<name>` | Images |
| Openverse | `openverse:<uuid>` | Images |
| The Met | `met:<objectID>` | Public-domain object photos |
| NASA 3D Resources | `nasa:<path in the repo>` | Spacecraft, planets, textures |
| BlenderKit | `blenderkit:<asset uuid>` | Free CC0 materials and models (`.blend`) |
| Direct CC0 host | `url:https://…` on kenney.nl, sharetextures.com, cgbookcase.com, 3dtextures.me, quaternius.com, polyhaven.org, polyhaven.com, ambientcg.com | Files or zips from those hosts |

Downloads retry HTTP 429, 502, 503 and 504 with bounded backoff and honor `Retry-After` up to 30 seconds. The resolver prefers 3000 px thumbnails for large Wikimedia Commons originals. Kenney file requests can redirect to a landing page in a script. In that case, download the CC0 pack in the browser and ingest the extracted model. For mirrors on itch.io or OpenGameArt, check the specific pack's CC0 license first. Verify the original pack's license on its page, such as the [Kenney Space Kit](https://kenney.nl/assets/space-kit).

## Stages and evidence

- **probe**: `probe.jpg` (first, middle, last frame), `references.jpg` (with image references), `estimate.json` (fitted render cost and predicted draft and master minutes), `checks.json` (scene stats and `warnings`). The saved `scene.blend` comes from this stage.
- **preview** (draft) and **master**: `reel.mp4`, `timeline.jpg` (six frames), `angles.jpg` (wide, three-quarter, overview with camera path), `references.jpg` when visual references exist, `seam.jpg` and `two-cycles.mp4` for loops, `cover.png`, and `qc.json`. QC records video checks, frame statistics, reference pairs, warnings, and predicted and actual minutes. The `prores` and `webm` extras add their corresponding movies at master. The `png` extra retains numbered master plates.

Transparent jobs save 8-bit RGBA plates at probe and draft and 16-bit RGBA plates at master. Review stills, the timeline, angles, cover, and reference comparisons show transparent pixels over a 32-pixel checkerboard. The MP4 uses the matte, and QC marks it as flattened and records sampled alpha statistics. ProRes 4444 carries premultiplied alpha and VP9 WebM carries straight alpha. FFprobe's libvpx decoder (`-codec:v libvpx-vp9`) exposes the WebM alpha layer.

The probe measures short sequences at preview and master resolution to forecast render time. Draft and master plans reserve 10% of the budget for estimation uncertainty. [Learn about render stages](../../../docs/learn.md#render-stages).
- Review hashes are the preview's board JPEGs; finalize must quote them exactly with 12–4000 characters of notes.
- Stage budgets cover work after the GPU lock is acquired, including encoding and review evidence. Time waiting for the lock is excluded. Read the stage error and `run.log` when a stage fails or stalls. Start a new job to retry a failed stage.
- Edited scripts, scenes or evidence, or changed studio code, invalidate a job: make a new one.

## Script contract

`build(kit)` must create a camera (`kit.camera`) and renderable geometry. Use keyframes for scripted motion. Imports are limited to `bpy`, `bmesh`, `mathutils`, `math`, `random`, `colorsys`, `itertools`, `functools`, `statistics` and `numpy`. Use the kit for file inputs and the studio for rendering and saving. Keep animation in keyframes. Use the [local execution rules](../../../docs/learn.md#local-execution) for supplied or generated scripts.
