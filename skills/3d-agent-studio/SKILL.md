---
name: 3d-agent-studio
description: Turn prompts and reference photos, videos, models, data, logos or shot lists into an editable Blender animation and silent MP4. Render a draft, inspect the evidence, and promote approved work.
---

# 3D Agent Studio

Author the scene as Python defining `build(kit)`. Use the [MCP tools](references/operations.md#commands-and-mcp-tools) or the CLI. Read the [script contract](references/operations.md#script-contract) before writing Python and use the [scene kit reference](references/kit.md) for signatures.

## 1. Understand the request

- Identify the subject, setting, appearance, action, and camera. When a project or repository is the subject, inspect the source and name the real entities and behavior in the prompt.
- Ingest the supplied files with [`studio_ingest`](references/operations.md#studio_ingest). Open the visual references before modeling and use [input roles](references/operations.md#references) to distinguish content, look, framing, and motion.
- Set the delivery format, timing, and declared inputs in the [brief](references/operations.md#brief). Validate it with [`studio_brief`](references/operations.md#studio_brief).

## 2. Study examples, then design

Search with [`studio_examples`](references/operations.md#studio_examples) and request scripts. Read scripts from at least three categories to find techniques for the new brief. Search by category if one dominates the results. Choose the camera move that reveals the action, the lighting that separates the subject, and materials that read at draft size. Match physical scale, ground contact, and framing to the shot. For data animation, map the source data to the scene’s elements and motion. Use the [scene kit reference](references/kit.md) for motion, materials, and camera controls.

## 3. Probe, iterate, draft

1. Queue [`studio_probe`](references/operations.md#studio_probe) and poll [`studio_status`](references/operations.md#studio_status). Open the probe board and any reference board with [`studio_view`](references/operations.md#studio_view).
2. Fix framing, exposure, or script errors in a new job. Use the probe's cost estimate to choose whether to simplify the scene, change samples, or adjust the draft budget.
3. When the probe fits the brief, start [`studio_draft`](references/operations.md#studio_draft) from the probe ID. Wait for a ready preview.

## 4. Review honestly

Open the [applicable review boards](references/operations.md#stages-and-evidence) and play the preview or two-cycle clip. Record concrete observations about the requested elements, likeness and style, framing, exposure, contact and scale, timing, loop seam, and similarity to the nearest example or previous scene. Review against the prompt as well as the automated QC warnings. If you lack access to the images or video, ask the user to review before promoting. Use calibrated visual judgments when available and inspect ambiguous answers yourself.

## 5. Revise

Name the defect and the intended fix. Render the edited script under a new job with the previous ID in the brief's `parent` field. Keep both jobs. Use [`studio_compare`](references/operations.md#studio_compare) when their formats match.

## 6. Promote and deliver

When the user wants the master and you have reviewed the current draft, send the exact current hashes and the visual notes to [`studio_finalize`](references/operations.md#studio_finalize). Use its estimate if you need to adjust samples, quality, or budget. Wait for a ready master, inspect the output and QC warnings, and deliver the [master artifacts](references/operations.md#stages-and-evidence) with the editable Blender project, script, and credits.
