# Workbench quick start

Open the local browser Workbench and reuse a bundled scene to render your first draft.

## Start the Workbench

Install the [render prerequisites](reference/cli.md#runtime) and run these commands on the render machine. Start with a current checkout for Workbench support. The v0.3.0 tag predates [`serve`](reference/cli.md#serve).

```sh
git clone https://github.com/nicolas-found42/3d-agent-studio.git
cd 3d-agent-studio
uv run --locked 3d-agent-studio serve
```

Studio opens the Workbench in your browser and prints its loopback address. See the [`serve`](reference/cli.md#serve) options to use a different port or skip opening the browser.

## Render a bundled scene

1. Open **Scene library** and find **Neon Sign Sting**. Click **Use scene** on its card to load the [brief and scene script](learn.md#scene-scripts-and-the-scene-kit) in a new project.
2. Set **Duration (seconds)** to 2. Click **Run draft** and wait for **Draft** to show **Ready**.
3. Play the preview. Select **Timeline** under **Review media** to inspect six frames. Use **Download draft MP4** when the video is selected, or **Editable Blender file** under **Deliverables**.

The bundled example also has a video you can play in the library before you submit the render. A new render creates a [job](learn.md#jobs-and-job-roots) in the root shown by [`doctor`](reference/cli.md#doctor).

Open **Render settings** to set a native master size, transparent background, MP4 matte, and extra master formats. See the [brief reference](../skills/3d-agent-studio/references/operations.md#brief) for accepted values and defaults.

## Generate a scene from a brief

Install and sign in to the [Codex CLI](https://developers.openai.com/codex/cli) on the render machine. Start Workbench with Codex on its PATH. Open **New project**, enter a prompt, and click **Run draft** or **Run probe**. Studio passes the normalized [brief](learn.md#briefs), including reference IDs, roles, and notes, to Codex. The original reference files stay local.

Studio saves the returned Python with the job and runs Blender in an OS sandbox. Automatic authoring requires `sandbox-exec` on macOS or Bubblewrap (`bwrap`) on Linux. Generated macOS jobs render with Cycles on the CPU. To use your own scene script, choose **Use my own Python** and paste or upload it. User-supplied scripts follow Studio's [local execution](learn.md#local-execution) rules.

## Return to a project

Use **Refresh projects** to find jobs created from the CLI or MCP in the same [job root](learn.md#jobs-and-job-roots). **Drafts in this tab** holds your unfinished edits until you reload or close the tab. **Export brief JSON** saves the brief for reuse.

To approve the full-size output, open the finished draft and choose **Render master** after reviewing it. See [review and revisions](learn.md#review-and-revisions).
