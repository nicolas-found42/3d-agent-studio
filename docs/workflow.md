# Render and review an animation

<a id="render-workflow"></a>

Attach your references, render a draft, and approve the shot after checking playback and boards. Start with a [working install](quickstart.md), a [brief](learn.md#briefs), and a [scene script](learn.md#scene-scripts-and-the-scene-kit).

## Attach a reference

1. Add the file in Workbench, or run [`ingest`](reference/cli.md#ingest) in the same [job root](learn.md#jobs-and-job-roots) you will render in. For an agent, use [`studio_ingest`](../skills/3d-agent-studio/references/operations.md#studio_ingest).

   ```sh
   uv run --locked 3d-agent-studio ingest /absolute/path/photo.jpg --role style
   ```

2. Copy the ID into the brief's `references` array. Choose a [kind and role](../skills/3d-agent-studio/references/operations.md#references) that matches how you want the input used. The [teapot case study](examples/teapot-from-photo.md) has a complete scene built around a photo.

## Preview and revise

1. Run [`probe`](reference/cli.md#probe) with your brief and script. Open the three stills and confirm the framing and exposure. Inspect the predicted render cost.
2. Start [`draft`](reference/cli.md#draft) on that job. Play the clip and inspect the [review boards](learn.md#review-and-revisions).
3. To fix something, edit the script outside the job root and set `parent` in the revised brief to the previous job ID. Draft the new version, then use [`compare`](reference/cli.md#compare) to check the change.

   ```sh
   uv run --locked 3d-agent-studio probe @brief.json scene.py --wait
   uv run --locked 3d-agent-studio draft --job "$studio_probe_job" --wait
   uv run --locked 3d-agent-studio draft @revised-brief.json revised-scene.py --wait
   uv run --locked 3d-agent-studio compare "$studio_probe_job" "$studio_revised_job"
   ```

   Set `$studio_probe_job` and `$studio_revised_job` from the `job_id` values the commands return before using the variables. Workbench exposes the same [stages](learn.md#render-stages) on the project.

## Approve a master

1. Review the present draft's timeline and angle boards, plus the reference and seam boards when available. Write what you observed on each board and in playback.
2. In Workbench, choose **Render master** for the reviewed draft. For the CLI, copy `preview.review_hashes` to `hashes` in `review.json` and put your own notes under `notes`. Submit it with [`finalize`](reference/cli.md#finalize), or pass the same evidence to [`studio_finalize`](../skills/3d-agent-studio/references/operations.md#studio_finalize).

   ```sh
   uv run --locked 3d-agent-studio finalize "$studio_revised_job" @review.json --wait
   ```

3. Confirm the master is ready and open its [outputs](../skills/3d-agent-studio/references/operations.md#stages-and-evidence). Copy `scene.blend` outside the managed job before editing it in Blender.

## Local files and script trust

Read [local execution](learn.md#local-execution) before supplying Python, enabling automatic authoring, or sharing a job with an agent host.
