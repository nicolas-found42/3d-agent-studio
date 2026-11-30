# Learn 3D Agent Studio

## Briefs

Describe what the viewer should see and how it should move. A **brief** records that prompt and the delivery constraints, so a portrait loop and a horizontal shot can use the same subject with different framing and timing. Start with the subject, setting, action, and camera move. Set the orientation before composing the shot. The [brief reference](../skills/3d-agent-studio/references/operations.md#brief) lists the accepted fields.

## Jobs and job roots

When you want to find a render again or open it in another client, you need its job ID and the directory that owns it. A **job root** stores shared inputs and jobs. A **job** snapshots one brief and scene script under a unique ID. The CLI, Workbench, and MCP server can open the same jobs when they use the same root. See the [root setting](reference/cli.md#output-root) and the [job status command](reference/cli.md#status).

## References and assets

A prompt can name a look or object. A **reference** gives the author a specific photo, video, model, dataset, typeface, or shot list to work from. Ingest copies the file to the job root and gives it an ID. A role records how to use it. For example, a subject photo identifies what to model and a style photo identifies the look. An **asset** is a separately declared file Studio resolves from an [asset source](../skills/3d-agent-studio/references/operations.md#assets) and credits in the job. Use the [input reference](../skills/3d-agent-studio/references/operations.md#references) to choose a file and role.

## Scene scripts and the scene kit

A brief describes the result. A **scene script** constructs it. Studio calls [`build(kit)`](../skills/3d-agent-studio/references/operations.md#script-contract) inside Blender and provides the **scene kit**. The kit groups common operations for creating geometry, assigning materials, lighting a shot, and choosing a camera. It uses metres, degrees unless a parameter says otherwise, and sRGB colors. A script can combine kit helpers with Blender's Python API.

In this shot, [`kit.box`](../skills/3d-agent-studio/references/kit.md#kit.box) provides the object, [`kit.sun`](../skills/3d-agent-studio/references/kit.md#kit.sun) lights it, and [`kit.camera`](../skills/3d-agent-studio/references/kit.md#kit.camera) frames it.

```python
def build(kit):
    kit.box()
    kit.sun()
    kit.camera()
```

<details markdown="1">
<summary>Choose a visual technique</summary>

Start with the camera move that reveals the action. Use a locked camera when subject motion is the point. Test silhouettes, key light, and separation in the probe. A [`kit.sky`](../skills/3d-agent-studio/references/kit.md#kit.sky) lights an exterior, while [`kit.haze`](../skills/3d-agent-studio/references/kit.md#kit.haze) makes shafts visible. Choose a surface model for the shot, such as a scanned [`kit.textured`](../skills/3d-agent-studio/references/kit.md#kit.textured) material or [`kit.flat`](../skills/3d-agent-studio/references/kit.md#kit.flat) color for graphics. Shape the large silhouette before adding smaller forms and surface detail. Mark the floor with [`kit.ground`](../skills/3d-agent-studio/references/kit.md#kit.ground) so it does not dominate the overview framing.

</details>

## Time and motion

A scene can be animated without tying its timing to a particular frame rate. **Shot progress** runs from 0 to 1. Use it to place editable keyframes with [`kit.animate`](../skills/3d-agent-studio/references/kit.md#kit.animate) or [`kit.key`](../skills/3d-agent-studio/references/kit.md#kit.key). A **loop** puts the matching first pose one frame after the last delivered frame. A whole turn with [`kit.spin`](../skills/3d-agent-studio/references/kit.md#kit.spin) uses this convention. To preview the join, inspect the [loop evidence](../skills/3d-agent-studio/references/operations.md#stages-and-evidence).

<details markdown="1">
<summary>Keep data and visibility in sync</summary>

Read a table with [`kit.data`](../skills/3d-agent-studio/references/kit.md#kit.data). For a sequence of visible labels, set each label’s end before the next label’s start. [`kit.visible`](../skills/3d-agent-studio/references/kit.md#kit.visible) includes both end frames. The [library example scripts](example-library.md) include Population Bars Time, which uses a camera-mounted legend.

</details>

## Render stages

A short **probe** answers whether a composition is ready for a moving preview. A **draft** renders the preview so you can check timing and motion. A **master** renders the approved shot at delivery size. The [stages and evidence reference](../skills/3d-agent-studio/references/operations.md#stages-and-evidence) describes their files, estimates, and states. Follow the [render workflow](workflow.md) to move a job through these stages.

## Review and revisions

To choose which version to deliver, play the draft and inspect its **review boards**. The timeline shows selected frames across the shot. Alternate angles expose staging problems such as floating objects. Boards for visual references or loops appear when applicable. A **revision** is a new job linked to the earlier one, so you can compare their boards. **Approval** attaches your review notes to the exact evidence you inspected before Studio queues the master. The [approval guide](workflow.md#approve-a-master) walks through that step.

## Local execution

You may want to know which parts of a render leave your computer. Blender, FFmpeg, jobs, and original reference files stay on the render machine. A user-supplied scene script runs as your local account after a static check. Run scripts you trust. The local [Workbench](workbench.md) can ask Codex to write the scene from the brief and reference descriptions. The [Workbench guide](workbench.md#generate-a-scene-from-a-brief) describes that service boundary. An MCP host handles its own model connection and may send text or images you give it to that service.

## Operation history

When a render fails after you close a client, the latest job state can tell you the outcome but may leave its cause unclear. The local **journal** records events for the request and each stage attempt. An operation ID groups the request and the work it queued. An attempt ID follows one stage through the renderer and its dependencies. Use the [diagnostics guide](diagnostics.md) to trace those events and compare them with stage state and logs.

[Studio glossary](../GLOSSARY.md)
