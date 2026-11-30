# Agent quick start

<a id="verify-an-agent-install"></a>

Connect your agent to the Studio MCP server, render a two-second draft, and open the resulting boards.

1. Follow the [install guide for your host](../marketplace.md). If your host already has Studio connected, start a fresh session.
2. Ask the agent to call [`studio_doctor`](../../skills/3d-agent-studio/references/operations.md#studio_doctor). Check the job root and the Blender, FFmpeg, and FFprobe versions. If the tool is missing, check [stdio registration](../agents.md#stdio-configuration).
3. Ask the agent to call [`studio_draft`](../../skills/3d-agent-studio/references/operations.md#studio_draft) with the following [brief](../learn.md#briefs) and [scene script](../learn.md#scene-scripts-and-the-scene-kit) as its two arguments.

   ```json
   {"prompt": "A red cube turns on a grey floor", "orientation": "square", "seconds": 2, "loop": true}
   ```

   ```python
   def build(kit):
       kit.ground()
       cube = kit.box("Cube", 1, (0, 0, 0.5), kit.material("Red", "#BD3026"))
       kit.spin(cube)
       kit.sun(azimuth=150)
       kit.camera(location=(2.8, -4, 2.8), target=(0, 0, 0.45), lens=50)
   ```

4. Poll [`studio_status`](../../skills/3d-agent-studio/references/operations.md#studio_status) until `preview.state` is `ready`. Call [`studio_view`](../../skills/3d-agent-studio/references/operations.md#studio_view) with stage `preview` and board `timeline.jpg`. The six images should show the cube turning. If the host displays only the local path, open that file on the render machine.

For your own shot, give the agent the [Studio skill](../../skills/3d-agent-studio/SKILL.md) and ask it to show you the [draft evidence](../learn.md#review-and-revisions) before promoting a master.
