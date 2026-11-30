export const escape = value => String(value ?? "").replace(/[&<>"']/g, char => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[char]);

export function button(label, action, { primary = false, value } = {}) {
  return `<button type="button" class="button ${primary ? "button-primary" : "button-quiet"}"
    data-action="${action}" ${value === undefined ? "" : `data-value="${escape(value)}"`}>${escape(label)}</button>`;
}

export function link(label, href, download = false, variant = "button-quiet") {
  if (!href) return "";
  return `<a class="button ${variant}" href="${escape(href)}" ${download ? "download" : 'target="_blank" rel="noopener"'}>${escape(label)}</a>`;
}

export function field(label, input, hint = "") {
  return `<label class="field"><span>${escape(label)}</span>${input}${hint ? `<small>${escape(hint)}</small>` : ""}</label>`;
}

export function number(name, value, min, max, attrs = "") {
  return `<input type="number" name="${name}" value="${escape(value)}" min="${min}" max="${max}" ${attrs}>`;
}

export function select(name, options, current, attrs = "") {
  return `<select name="${name}" ${attrs}>${options.map(option => {
    const [value, title] = Array.isArray(option) ? option : [option, option];
    return `<option value="${escape(value)}" ${String(value) === String(current ?? "") ? "selected" : ""}>${escape(title)}</option>`;
  }).join("")}</select>`;
}

function checked(name, label, active) {
  return `<label class="check-row"><input type="checkbox" name="${name}" ${active ? "checked" : ""}>${escape(label)}</label>`;
}

export function feedback(message, isError = false) {
  return `<div class="feedback${isError ? " is-error" : ""}">${escape(message)}</div>`;
}

export function sceneForm(brief, script, config) {
  const orientations = Object.entries(config.orientations).map(([value, info]) => [
    value, `${value.charAt(0).toUpperCase() + value.slice(1)} · ${info.aspect}`,
  ]);
  const numbers = (name, label, value, min, max, required = false) =>
    field(label, number(name, value, min, max, required ? "required" : ""));
  const providers = Object.entries(config.asset_sources ?? {}).map(([name, info]) =>
    `<dt>${escape(name)}</dt><dd>${escape(typeof info === "string" ? info : (info.license || info.url || ""))}</dd>`).join("");
  const references = JSON.stringify(brief.references ?? [], null, 2);
  return `<form id="scene-form" class="composer">
    <div class="composer-body">
    <div class="composer-columns">
      <section class="inspector-section">
        ${field("Scene brief", `<textarea name="prompt" id="scene-prompt" rows="4" maxlength="8000"
          required placeholder="Describe the scene, movement, and camera.">${escape(brief.prompt)}</textarea>`)}
        <button type="button" class="button button-quiet composer-source-jump" data-action="focus-source">Go to Python scene <span aria-hidden="true">↓</span></button>
        <div class="field-grid">
          ${field("Scene title", `<input name="title" value="${escape(brief.title)}" maxlength="48" placeholder="Untitled scene">`)}
          ${field("Orientation", select("orientation", orientations, brief.orientation))}
          ${numbers("seconds", "Duration (seconds)", brief.seconds, 2, 30, true)}
          ${field("Frame rate", select("fps", config.fps, brief.fps))}
        </div>
        <div class="format-preview">
          <span class="format-outline" data-orientation="${escape(brief.orientation)}" aria-hidden="true"></span>
          <output id="scene-format"></output>
        </div>
        <div class="check-group">
          ${checked("loop", "Seamless loop", brief.loop)}
          ${checked("show_title", "Draw title in render", brief.show_title)}
        </div>
        <details class="details"><summary>Render settings</summary>
          <div class="field-grid">
            ${numbers("seed", "Seed", brief.seed, 0, 999999, true)}
            ${field("Master quality", select("quality", [["standard", "Standard"], ["fast", "Fast"]], brief.quality))}
            ${numbers("probe_budget", "Probe budget (minutes)", brief.budget_minutes?.probe, 1, 1440, true)}
            ${numbers("draft_budget", "Draft budget (minutes)", brief.budget_minutes?.draft, 1, 1440, true)}
            ${numbers("master_budget", "Master budget (minutes)", brief.budget_minutes?.master, 1, 1440, true)}
            ${numbers("preview_samples", "Draft samples", brief.samples?.preview, 1, 4096)}
            ${numbers("master_samples", "Master samples", brief.samples?.master, 1, 4096)}
            ${numbers("max_references", "Maximum reference images", brief.max_references, 1, 500, true)}
            ${field("Master width", number("master_width", brief.size?.[0], 64, 3840, 'step="2" placeholder="Orientation default"'))}
            ${field("Master height", number("master_height", brief.size?.[1], 64, 3840, 'step="2" placeholder="Orientation default"'))}
            ${field("MP4 matte", `<input name="matte" type="color" value="${escape(brief.matte)}">`, "Background color for a transparent render.")}
          </div>
          <div class="check-group">
            ${checked("transparent", "Transparent background", brief.transparent)}
            ${checked("prores", "Export ProRes 4444", brief.extras?.includes("prores"))}
            ${checked("png", "Keep master PNG sequence", brief.extras?.includes("png"))}
            ${checked("webm", "Export VP9 WebM", brief.extras?.includes("webm"))}
          </div>
          ${field("Parent job ID", `<input name="parent" value="${escape(brief.parent)}" pattern="[a-f0-9]{32}" placeholder="Optional revision source">`)}
          ${field("Open asset IDs", `<textarea rows="2" name="assets" placeholder="polyhaven:sandstone_blocks_05">${escape((brief.assets ?? []).join("\n"))}</textarea>`, "Enter one ID per line.")}
          ${providers ? `<dl class="properties">${providers}</dl>` : ""}
        </details>
        <details class="details" id="scene-reference-details" ${brief.references?.length ? "open" : ""}>
          <summary>References</summary>
          <div id="reference-picker"></div>
          <details class="details">
            <summary>Edit reference IDs, roles and notes as JSON</summary>
            ${field("Job references", `<textarea rows="4" id="scene-references" name="references" spellcheck="false" aria-describedby="reference-feedback">${escape(references)}</textarea>`, 'Use a list of IDs or objects with id, role and note.')}
            <div id="reference-feedback" class="field-error" role="status"></div>
          </details>
        </details>
        <details class="details"><summary>Import a brief</summary>
          ${field("Brief JSON file", '<input type="file" id="brief-file" accept=".json,application/json">')}
          ${button("Export brief JSON", "export-brief")}
        </details>
      </section>
      <section class="inspector-section">
        <h3 class="scene-source-heading">Scene source</h3>
        ${checked("custom_scene", "Use my own Python", Boolean(script.trim()))}
        <p class="automatic-source">Run draft sends your brief and reference notes to Codex to write the scene.</p>
        <div class="manual-source">
          <div id="script-feedback" class="error" role="status"></div>
          ${field("Python scene", `<textarea name="script" id="scene-script" rows="18"
            spellcheck="false" aria-describedby="script-feedback" placeholder="def build(kit):">${escape(script)}</textarea>`,
            "Supply a trusted Blender Python script defining build(kit).")}
          ${field("Python script file", '<input type="file" id="script-file" accept=".py,text/x-python,text/plain">')}
        </div>
        <div class="inspector-actions">
          ${button("Validate brief", "validate-brief")}
          <span class="manual-source">${button("Check script", "check-script")}</span>
        </div>
        <div class="dialog-results" data-result role="status" aria-live="polite"></div>
      </section>
    </div>
    </div>
    <footer class="composer-footer">
      <div data-render-feedback role="status"></div>
      <div class="inspector-actions">
        ${button("Keep in this tab", "save-composer")}
        ${button("Discard draft", "discard-composer")}
      </div>
      <div class="inspector-actions">
        ${button("Run probe", "run-probe")}
        <button type="submit" class="button button-primary">Run draft</button>
      </div>
    </footer>
  </form>`;
}

export function referenceList(references, selected, config) {
  if (!references.length) return '<p class="empty-copy">No imported references yet.</p>';
  return references.map(ref => {
    const data = selected.find(item => item.id === ref.id);
    const roles = config.reference_kinds?.[ref.kind]?.roles ?? [];
    const media = [link("Open reference", ref.file_url), ...(ref.frames ?? []).map(frame =>
      link(`${frame.time_seconds.toFixed(2)}s`, frame.url))].filter(Boolean);
    return `<div class="reference-row" data-reference="${escape(ref.id)}">
      ${checked("attach", ref.name || ref.id, Boolean(data))}
      ${(data || media.length) ? `<div class="reference-fields">
        ${data ? field("Reference role", select("role", [["", "From ingest"], ...roles], data.role)) : ""}
        ${data ? field("Reference note", `<input name="note" maxlength="1000" value="${escape(data.note)}">`) : ""}
        ${media.length ? `<details class="details"><summary>Reference media</summary><div class="file-list">${media.join("")}</div></details>` : ""}
      </div>` : ""}
    </div>`;
  }).join("");
}

export function referenceValue(form, reveal = true) {
  const input = form.elements.references;
  try {
    const references = JSON.parse(input.value).map(item => typeof item === "string" ? { id: item } : item);
    if (references.some(item => !item || typeof item.id !== "string")) throw new Error();
    return references;
  } catch {
    if (!reveal) return [];
    const message = "References must be a JSON list of ingest IDs or objects with an id.";
    for (let section = input.closest("details"); section; section = section.parentElement.closest("details")) {
      section.open = true;
    }
    input.setAttribute("aria-invalid", "true");
    const feedback = form.querySelector("#reference-feedback");
    feedback.textContent = message;
    input.focus();
    feedback.scrollIntoView({ block: "nearest" });
    throw new Error(message);
  }
}

export function briefValue(form) {
  const data = new FormData(form);
  const readNumber = name => data.get(name) === "" ? undefined : Number(data.get(name));
  const size = [readNumber("master_width"), readNumber("master_height")];
  return {
    prompt: data.get("prompt"),
    title: data.get("title"),
    orientation: data.get("orientation"),
    size: size.some(dimension => dimension !== undefined) ? size : undefined,
    transparent: data.has("transparent"),
    matte: data.get("matte"),
    seconds: readNumber("seconds"),
    fps: readNumber("fps"),
    loop: data.has("loop"),
    show_title: data.has("show_title"),
    seed: readNumber("seed"),
    quality: data.get("quality"),
    budget_minutes: Object.fromEntries(["probe", "draft", "master"].map(mode =>
      [mode, readNumber(`${mode}_budget`)])),
    samples: { preview: readNumber("preview_samples"), master: readNumber("master_samples") },
    max_references: readNumber("max_references"),
    extras: ["prores", "png", "webm"].filter(extra => data.has(extra)),
    assets: data.get("assets").split(/\r?\n/).map(value => value.trim()).filter(Boolean),
    parent: data.get("parent").trim() || null,
    references: referenceValue(form),
  };
}

export function approvalForm(job) {
  const hashes = job.preview?.review_hashes ?? {};
  const labels = { "timeline.jpg": "Timeline", "angles.jpg": "Alternate angles",
    "references.jpg": "Reference board", "seam.jpg": "Loop seam" };
  return `<form id="approval-form" class="approval-form">
    <p>Review each draft board before approving the master.</p>
    <ul class="approval-boards">${Object.entries(hashes).map(([name, hash]) =>
      `<li><a href="${escape(job.preview.artifact_urls?.[name])}" target="_blank" rel="noopener">
        <img src="${escape(job.preview.artifact_urls?.[name])}" alt=""><strong>${escape(labels[name] || name)}</strong>
      </a><code title="${escape(hash)}">${escape(hash.slice(0, 12))}</code></li>`).join("")}</ul>
    ${field("Review notes", '<textarea id="review-notes" name="notes" rows="5" minlength="12" maxlength="4000" required placeholder="Record what you observed in the boards and motion."></textarea>')}
    <details class="details"><summary>Master overrides</summary>
      <div class="field-grid">
        ${field("Budget (minutes)", number("budget_minutes", "", 1, 1440, `placeholder="${job.brief.budget_minutes.master}"`))}
        ${field("Quality", select("quality", [["", "Use brief"], ["standard", "Standard"], ["fast", "Fast"]]))}
        ${field("Samples", number("samples", "", 1, 4096, 'id="render-samples" placeholder="Use brief"'))}
      </div>
    </details>
    <div class="dialog-results" data-result role="status"></div>
    <footer class="composer-footer"><button type="submit" class="button button-primary">Approve &amp; render</button></footer>
  </form>`;
}
