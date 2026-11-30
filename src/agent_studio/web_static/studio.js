import { approvalForm, briefValue, button, escape, feedback, field, link, number,
  referenceList, referenceValue, sceneForm, select } from "./forms.js";

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const modal = $("#modal");
const modalContent = $("#modal-content");
const stages = { probe: "Probe", preview: "Draft", master: "Master" };
const boardNames = { "probe.jpg": "Probe stills", "timeline.jpg": "Timeline",
  "angles.jpg": "Alternate angles", "references.jpg": "Reference board", "seam.jpg": "Loop seam",
  "reel.mp4": "Reel", "two-cycles.mp4": "Two-cycle playback", "cover.png": "Cover" };
const featuredSlug = "black-hole-accretion";
const collectionFeature = "ceramics-studio-morning";
const shelfSlugs = [featuredSlug, "space-station-docking", "gothic-nave-dawn",
  collectionFeature, "fractured-sphere-breath", "perfume-bottle-light"];
const currentKey = "agent-studio-selected-job";
const app = { jobs: [], examples: [], categories: [], view: "workbench", mode: "example",
  job: null, example: null, stage: null, media: null, config: null, references: [],
  selection: 0, poll: null, modalEpoch: 0, drafts: new Map() };
let noticeTimer;
let pendingPage = 0;
const activeControls = new WeakSet();

async function request(path, body, options = {}) {
  const response = await fetch(path, body === undefined ? options : {
    ...options, method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Studio request failed (${response.status}).`);
  return data;
}

const query = values => new URLSearchParams(Object.entries(values).filter(([, value]) =>
  value !== "" && value != null)).toString();
const nameFor = name => boardNames[name] || name;
const jobTitle = job => job.brief.title || job.brief.prompt.split(/[.!?]\s/)[0].slice(0, 60);
const stageState = state => ({ ready: "Ready", queued: "Queued", running: "Rendering",
  failed: "Failed", stalled: "Stalled", unknown: "Unknown" })[state] || "Pending";
const isRunning = stage => ["queued", "running"].includes(stage?.state);
const latestStage = job => [...Object.keys(stages)].reverse().find(stage => job[stage]) || "probe";
const aspect = orientation => app.config?.orientations[orientation]?.aspect || orientation;
const briefLine = brief => [aspect(brief.orientation), brief.seconds ? `${brief.seconds}s` : "",
  brief.fps ? `${brief.fps} fps` : "", brief.loop ? "Loop" : ""].filter(Boolean).join("  /  ");
const json = value => `<pre class="data-block">${escape(JSON.stringify(value, null, 2))}</pre>`;

function remember(value) {
  try {
    if (value) localStorage.setItem(currentKey, value);
    else localStorage.removeItem(currentKey);
  } catch { /* Storage can be unavailable in a private browser. */ }
}
function remembered() {
  try { return localStorage.getItem(currentKey); } catch { return null; }
}

function notice(message, error = false) {
  const region = $("#notification");
  clearTimeout(noticeTimer);
  region.classList.toggle("is-error", error);
  region.textContent = message;
  noticeTimer = setTimeout(() => { region.textContent = ""; }, error ? 10000 : 4500);
}

function openModal(title, content, className = "") {
  $("#viewer-media video")?.pause();
  app.modalEpoch += 1;
  modal.className = `modal ${className}`.trim();
  $("#modal-title").textContent = title;
  modalContent.innerHTML = content;
  if (!modal.open) modal.showModal();
  const initial = $(".approval-form", modalContent) ? $("[data-close-dialog]") :
    $("input, textarea, select, button", modalContent) || $("[data-close-dialog]");
  initial.focus({ preventScroll: true });
  modal.scrollTop = 0;
  return app.modalEpoch;
}

modal.addEventListener("close", () => { if (!modal.open) app.modalEpoch += 1; });

function navigate(view, focus = false) {
  const changed = app.view !== view;
  app.view = view;
  for (const name of ["workbench", "library", "diagnostics"]) {
    $("#" + name).hidden = name !== view;
  }
  for (const control of $$(".studio-nav [data-view]")) {
    if (control.dataset.view === view) control.setAttribute("aria-current", "page");
    else control.removeAttribute("aria-current");
  }
  if (view !== "workbench") $("video", $("#viewer-media"))?.pause();
  if (changed) {
    app.navigation = (app.navigation || 0) + 1;
    window.scrollTo(0, 0);
    if (focus) $(view === "workbench" ? "#viewer-title" : `#${view}-title`)?.focus({ preventScroll: true });
  }
}

function renderProjects() {
  const list = $("#project-list");
  list.setAttribute("aria-busy", "false");
  $("#project-count").textContent = app.jobs.length || "";
  const titles = new Map();
  for (const job of app.jobs) {
    const title = jobTitle(job);
    titles.set(title, (titles.get(title) || 0) + 1);
  }
  const projectRows = app.jobs.map(job => {
    const stage = latestStage(job);
    const title = jobTitle(job);
    const duplicate = titles.get(title) > 1;
    const identity = duplicate ? ` · ${job.parent ? "Rev " : ""}${job.job_id.slice(0, 6)}` : "";
    const selected = app.mode === "job" && app.job?.job_id === job.job_id;
    return `<button type="button" class="project-item" data-action="open-job" data-value="${escape(job.job_id)}"
      ${selected ? 'aria-current="true"' : ""}>
      <span class="project-thumb">${job.poster ? `<img src="${escape(job.poster)}" alt="" loading="lazy">` : ""}</span>
      <span class="project-item-copy"><strong title="${escape(title)}">${escape(title)}</strong>
        <small>${stages[stage]} · ${stageState(job[stage])}${escape(identity)}</small></span>
    </button>`;
  }).join("");
  list.innerHTML = projectRows || '<p class="empty-copy">Your render projects will appear here.</p>';
}

async function refreshProjects(render = true) {
  app.jobs = (await request("/api/jobs")).jobs;
  if (render) renderProjects();
}

function showMedia(item) {
  const viewer = $("#viewer-media");
  const key = item?.key || "empty";
  if (viewer.dataset.media === key) return;
  $("video", viewer)?.pause();
  viewer.dataset.media = key;
  if (!item) {
    viewer.innerHTML = `<div class="viewer-empty"><p>${app.job ? "The render will appear here when ready." : "Select a project or open a scene from the library."}</p></div>`;
    return;
  }
  if (item.video) {
    viewer.innerHTML = `<video class="preview-video" controls playsinline preload="metadata"
      ${item.poster ? `poster="${escape(item.poster)}"` : ""} aria-label="${escape(item.title)}" src="${escape(item.url)}"></video>`;
    return;
  }
  viewer.innerHTML = `<button type="button" class="preview-image-button" data-action="zoom-media"
    aria-label="Enlarge ${escape(item.title)}"><img class="preview-image" src="${escape(item.url)}" alt="${escape(item.title)}"></button>`;
}

function clock(frame, fps) {
  const minute = Math.floor(frame / fps / 60);
  const second = Math.floor(frame / fps) % 60;
  return [minute, second, frame % fps].map(value => String(value).padStart(2, "0")).join(":");
}

function showViewerControls(media, caption, fileAction, brief) {
  const controls = $("#viewer-controls");
  controls.hidden = !media;
  const video = $("video", $("#viewer-media"));
  const file = fileAction ? link(fileAction.label, fileAction.url, fileAction.download) : "";
  if (!media?.video || !video) {
    delete controls.dataset.transport;
    controls.innerHTML = `<span class="viewer-caption">${escape(caption)}</span>${file}`;
    return;
  }
  if (controls.dataset.transport === media.key) {
    const existing = $(".transport > a", controls);
    if (existing && fileAction) existing.textContent = fileAction.label;
    return;
  }
  controls.dataset.transport = media.key;
  const viewport = controls.closest(".viewport-wrap");
  const fps = brief.fps || 24;
  controls.innerHTML = `<div class="transport" role="group" aria-label="Clip playback">
    <button type="button" class="transport-play" data-transport-control="play" aria-label="Play" title="Play">
      <span aria-hidden="true"></span></button>
    <span class="transport-time" aria-hidden="true">${clock(0, fps)}</span>
    <div class="transport-scrub">
      <input type="range" data-transport-control="seek" min="0" max="1" step="1" value="0" aria-label="Scrub clip by frame">
      <div class="transport-ruler" aria-hidden="true"></div>
    </div>
    <button type="button" class="transport-loop" data-transport-control="loop" aria-label="Repeat clip" aria-pressed="false" title="Repeat clip"><span aria-hidden="true">↻</span></button>
    ${viewport.requestFullscreen ? '<button type="button" class="transport-fullscreen" data-transport-control="fullscreen" aria-label="Toggle fullscreen" title="Toggle fullscreen"><span aria-hidden="true">⛶</span></button>' : ""}
    ${file}
  </div>`;
  video.controls = false;
  const play = $(".transport-play", controls);
  const time = $(".transport-time", controls);
  const ruler = $(".transport-ruler", controls);
  const seek = $("input", controls);
  const scrub = $(".transport-scrub", controls);
  const overlay = document.createElement("button");
  overlay.type = "button";
  overlay.className = "poster-play";
  overlay.setAttribute("aria-label", "Play scene preview");
  overlay.innerHTML = '<span aria-hidden="true"></span>';
  video.after(overlay);
  const updateTime = () => {
    const duration = Number.isFinite(video.duration) ? video.duration : 0;
    const frame = Math.min(Number(seek.max), Math.floor(video.currentTime * fps + 0.0001));
    seek.value = frame;
    time.textContent = clock(frame, fps);
    seek.setAttribute("aria-valuetext", `${time.textContent}, frame ${frame + 1}`);
    scrub.style.setProperty("--progress", `${duration ? 100 * video.currentTime / duration : 0}%`);
  };
  const updateDuration = () => {
    const duration = Number.isFinite(video.duration) ? video.duration : 0;
    seek.disabled = duration <= 0;
    seek.max = Math.max(0, Math.ceil(duration * fps) - 1);
    const interval = Math.max(1, Math.ceil(duration / 5));
    ruler.innerHTML = Array.from({ length: Math.floor(duration / interval) + 1 }, (_, index) => {
      const elapsed = index * interval;
      const position = duration ? 100 * elapsed / duration : 0;
      return `<span style="--tick:${position}%">${clock(elapsed * fps, fps).slice(0, 5)}</span>`;
    }).join("");
    updateTime();
  };
  const updatePlayback = () => {
    const paused = video.paused || video.ended;
    play.dataset.playing = String(!paused);
    play.setAttribute("aria-label", paused ? "Play" : "Pause");
    play.title = paused ? "Play" : "Pause";
    overlay.hidden = !paused || video.currentTime > 0;
  };
  play.addEventListener("click", () => {
    if (video.paused || video.ended) video.play().catch(error => notice(error.message, true));
    else video.pause();
  });
  overlay.addEventListener("click", () => {
    play.focus({ preventScroll: true });
    play.click();
  });
  $(".transport-loop", controls).addEventListener("click", event => {
    video.loop = !video.loop;
    event.currentTarget.setAttribute("aria-pressed", String(video.loop));
  });
  seek.addEventListener("input", () => { video.currentTime = Number(seek.value) / fps; });
  $(".transport-fullscreen", controls)?.addEventListener("click", () => {
    const change = document.fullscreenElement ? document.exitFullscreen() : viewport.requestFullscreen();
    change.catch(error => notice(error.message, true));
  });
  for (const event of ["loadedmetadata", "durationchange"]) video.addEventListener(event, updateDuration);
  for (const event of ["play", "pause", "ended"]) video.addEventListener(event, updatePlayback);
  for (const event of ["timeupdate", "seeked"]) video.addEventListener(event, updateTime);
  if (video.requestVideoFrameCallback) {
    let frame;
    const sync = () => {
      updateTime();
      if (!video.paused && video.isConnected) frame = video.requestVideoFrameCallback(sync);
    };
    video.addEventListener("play", sync);
    video.addEventListener("pause", () => video.cancelVideoFrameCallback(frame));
  }
  const failed = () => {
    play.disabled = true;
    overlay.hidden = true;
    seek.disabled = true;
    if ($(".media-recovery", controls)) return;
    const retry = document.createElement("div");
    retry.className = "media-recovery";
    retry.innerHTML = `<span role="status">Clip unavailable</span>${button("Retry clip", "retry-media")}`;
    controls.append(retry);
  };
  video.addEventListener("error", failed);
  if (video.error) failed();
  updateDuration();
  updatePlayback();
}

function filmCard({ action, value, title, subtitle, src, current }) {
  return `<button type="button" class="board-card" data-action="${action}" data-value="${escape(value)}"
    ${current === undefined ? "" : `aria-pressed="${current}"`}>
    <span class="board-thumb">${src ? `<img src="${escape(src)}" alt="" loading="lazy">` : ""}</span>
    <span class="board-copy"><strong>${escape(title)}</strong>${subtitle ? `<small>${escape(subtitle)}</small>` : ""}</span>
  </button>`;
}

function setViewerHeader(kicker, title, meta, actions = "") {
  $("#viewer-kicker").textContent = kicker;
  $("#viewer-title").textContent = title;
  $("#project-meta").textContent = meta;
  $("#project-meta").hidden = !meta;
  $("#viewer-actions").innerHTML = actions;
}

function renderExample() {
  const example = app.example;
  if (!example) { showMedia(null); return; }
  $("#stage").dataset.kind = "example";
  $("#stage").dataset.orientation = example.brief.orientation;
  $("#stage-dock").hidden = true;
  setViewerHeader("Library preview", example.title, briefLine(example.brief),
    button("Use this scene", "use-example", { primary: true, value: example.slug }));
  const media = { key: `example/${example.slug}`, url: example.clip_url || example.poster_url,
    video: Boolean(example.clip_url), poster: example.poster_url, title: example.title };
  app.media = media.url ? media : null;
  showMedia(app.media);
  showViewerControls(app.media, `${example.category} scene`,
    { label: "Open clip", url: example.clip_url }, example.brief);
  $("#filmstrip-title").textContent = "Related scenes";
  $("#filmstrip-meta").textContent = `${app.config?.examples || app.examples.length} scenes in the library`;
  const companions = shelfSlugs.map(slug => app.examples.find(item => item.slug === slug)).filter(Boolean);
  const anchors = [...new Map([...companions, ...app.examples.slice(0, 6)].map(item => [item.slug, item])).values()].slice(0, 6);
  if (!anchors.some(item => item.slug === example.slug)) anchors.push(example);
  $("#filmstrip").innerHTML = anchors.map(item => filmCard({ action: "open-example",
    value: item.slug, title: item.title, subtitle: item.category, src: item.poster_url,
    current: item.slug === example.slug })).join("");
  $("#inspector-content").innerHTML = `<section class="inspector-section">
    <h3>Scene brief</h3><p>${escape(example.prompt)}</p>
    <dl class="properties"><dt>Format</dt><dd>${escape(aspect(example.brief.orientation))}</dd>
      <dt>Duration</dt><dd>${example.brief.seconds} seconds</dd><dt>Playback</dt><dd>${example.brief.fps} fps</dd></dl>
  </section><section class="inspector-section"><h3>Techniques</h3>
    <ul class="technique-list">${(example.techniques ?? []).map(text => `<li>${escape(text)}</li>`).join("")}</ul>
  </section><section class="inspector-section"><h3>Scene source</h3><p>Open the Python scene or use it to start an editable project.</p>
    <div class="inspector-actions">${button("View script", "example-source", { value: example.slug })}
    ${link("Download script", example.source_url, true)}</div></section>`;
}

function setupStages(job, active) {
  return `<div class="stage-select" role="group" aria-label="Render stage">${Object.entries(stages).map(([stage, label]) =>
    `<button type="button" class="stage-option" data-action="select-stage" data-value="${stage}"
      aria-pressed="${stage === active}" ${!job[stage] ? "disabled" : ""}>
      <strong>${label}</strong><small>${stageState(job[stage]?.state)}</small></button>`).join("")}</div>`;
}

function progressLabel(state) {
  const step = state?.step?.replaceAll("_", " ");
  const frameCount = state?.rendered_frames != null ? `${state.rendered_frames} frames rendered` : "";
  const label = stageState(state?.state);
  return [label, step?.toLowerCase() === label.toLowerCase() ? null : step, frameCount].filter(Boolean).join(" · ");
}

function evidenceStage(job, stage) {
  if (job[stage]?.state === "ready") return stage;
  const order = Object.keys(stages);
  return order.slice(0, order.indexOf(stage)).reverse().find(key => job[key]?.state === "ready") || stage;
}

function updateStageStatus(job, stage, evidence, status) {
  const region = $("#stage-status");
  const stale = app.monitorFailures > 0;
  const source = stage !== evidence ? ` · Showing ${stages[evidence]}` : "";
  const message = `${stale ? "Update unavailable · Last known: " : ""}${stages[stage]} · ${status}${source}`;
  $("#stage-dock").hidden = false;
  region.dataset.state = stale ? "stale" : job[stage]?.state ?? "pending";
  if (region.textContent !== message) region.textContent = message;
}

function renderJob() {
  const job = app.job;
  const stage = app.stage;
  const state = job[stage];
  $("#stage").dataset.kind = "job";
  $("#stage").dataset.orientation = job.brief.orientation;
  const evidence = evidenceStage(job, stage);
  const urls = job[evidence]?.artifact_urls ?? {};
  const choices = ["reel.mp4", "probe.jpg", "timeline.jpg", "angles.jpg", "references.jpg",
    "seam.jpg", "two-cycles.mp4", "cover.png"].filter(name => urls[name]);
  const active = choices.includes(app.selectedBoard) ? app.selectedBoard : choices[0];
  let next = "";
  if (job.probe?.state === "ready" && !job.preview && job.probe.then !== "preview") {
    next = button("Run draft", "draft-probe", { primary: true });
  } else if (job.preview?.state === "ready" && !job.master) {
    next = button("Render master", "approve", { primary: true });
  } else if (job.master?.state === "ready") {
    next = link("Download master MP4", job.master.artifact_urls["reel.mp4"], true, "button-primary");
  }
  const compare = job.preview?.state === "ready" && readyDrafts().some(entry => comparable(entry, job))
    ? button("Compare drafts", "compare") : "";
  setViewerHeader("Project", jobTitle(job), briefLine(job.brief), compare + next);
  const status = progressLabel(state);
  updateStageStatus(job, stage, evidence, status);
  $("#stage-switcher").innerHTML = setupStages(job, stage);
  const media = active ? { key: `${job.job_id}/${evidence}/${active}`, url: urls[active],
    title: `${jobTitle(job)} — ${nameFor(active)}`, video: active.endsWith(".mp4"), poster: urls["cover.png"] } : null;
  app.media = media;
  showMedia(media);
  const downloadLabel = active === "reel.mp4" ? `Download ${stages[evidence].toLowerCase()} MP4` :
    `Download ${nameFor(active || "").toLowerCase()}`;
  showViewerControls(media, active ? nameFor(active) : status,
    active ? { label: downloadLabel, url: urls[active], download: true } : null, job.brief);
  $("#filmstrip-title").textContent = "Review media";
  $("#filmstrip-meta").textContent = choices.length ? `${stages[evidence]} · ${choices.length} items` : "";
  $("#filmstrip").innerHTML = choices.map(name => filmCard({ action: "select-board", value: name,
    title: nameFor(name), src: name.endsWith(".mp4") ? urls["cover.png"] : urls[name],
    current: name === active })).join("") || '<p class="empty-copy">Evidence and playback appear here after the render.</p>';
  const outputs = [link("Scene Python", job.script_url, true), link("Editable Blender file", job.editable_blend_url, true),
    link("Asset credits", job.credits_url, true)].filter(Boolean);
  const files = [...Object.entries(state?.artifact_urls ?? {}).map(([name, url]) => link(name, url, true)),
    state?.frames_url ? button("PNG frames", "frames", { value: state.frames_url }) : "",
    link("Run log", state?.log_url)].filter(Boolean);
  const checks = [["Estimate", state?.estimate], ["Scene checks", state?.checks],
    ["Quality control", state?.qc], ["Render plan", state?.plan]].filter(([, value]) => value);
  $("#inspector-content").innerHTML = `<section class="inspector-section">
    <h3>Render controls</h3>
    ${state?.error ? feedback(state.error, true) : ""}
    <div class="inspector-actions">
      ${button("Refresh", "refresh-job")}
      ${button("Job diagnostics", "job-diagnostics")}
    </div>
  </section><section class="inspector-section">
    <h3>Scene brief</h3><p>${escape(job.brief.prompt)}</p>
    <div class="inspector-actions">${button("Revise scene", "revise")}</div>
    ${job.parent ? `<p class="parent-link">${button("Open parent job", "open-job", { value: job.parent })}</p>` : ""}
    <details class="details"><summary>Brief settings and inputs</summary>${json(job.brief)}
      ${job.references?.length ? `<h4>Attached references</h4>${json(job.references)}` : ""}
      ${job.assets?.length ? `<h4>Resolved assets</h4>${json(job.assets)}` : ""}</details>
  </section><section class="inspector-section"><h3>Deliverables</h3>
    <div class="file-list">${outputs.join("")}</div>
    ${files.length ? `<details class="details"><summary>${stages[stage]} files and log</summary><div class="file-list">${files.join("")}</div></details>` : ""}
    ${checks.map(([label, data]) => `<details class="details"><summary>${escape(label)}</summary>${json(data)}</details>`).join("")}
  </section>`;
}

function renderWorkbench(preserveActionFocus = false) {
  const active = document.activeElement;
  const focusSelector = "[data-action], [data-transport-control], summary, a[href]";
  const old = preserveActionFocus && active?.matches(focusSelector) ? active : null;
  const scope = old?.closest("#project-list, #filmstrip, #inspector-content, #stage-switcher, #viewer-actions, #viewer-media, #viewer-controls")?.id;
  const inspector = $("#inspector-content");
  const strip = $("#filmstrip");
  const context = app.mode === "job" ? `${app.job.job_id}/${app.stage}` : "library";
  const changedRail = context !== strip.dataset.context;
  const scrollLeft = strip.scrollLeft;
  const sameRecord = app.mode === "job" && inspector.dataset.jobId === app.job.job_id;
  const opened = sameRecord ? new Set($$("details[open] > summary", inspector).map(summary => summary.textContent)) : new Set();
  if (app.mode === "job") renderJob();
  else renderExample();
  strip.dataset.context = context ?? "";
  strip.scrollLeft = changedRail ? 0 : scrollLeft;
  inspector.dataset.jobId = app.mode === "job" ? app.job.job_id : "";
  for (const summary of $$("details > summary", inspector)) {
    if (opened.has(summary.textContent)) summary.parentElement.open = true;
  }
  renderProjects();
  if (old && scope && !old.isConnected) {
    const match = $$(focusSelector, document.getElementById(scope)).find(el => {
      if (el.matches("summary")) return sameRecord && old.matches("summary") && old.textContent === el.textContent;
      if (el.matches("a")) return sameRecord && old.matches("a") && el.href === old.href;
      if (el.dataset.transportControl) return sameRecord && el.dataset.transportControl === old.dataset.transportControl;
      return !el.disabled && el.dataset.action && el.dataset.action === old.dataset.action && el.dataset.value === old.dataset.value;
    });
    const fallback = old.dataset.transportControl && $(".transport-play:not(:disabled)") || $("#viewer-title");
    (match || fallback).focus({ preventScroll: true });
    if (match && document.activeElement !== match) {
      fallback.focus({ preventScroll: true });
      if (match.dataset.transportControl === "seek" && match.disabled) {
        $("#viewer-media video")?.addEventListener("loadedmetadata", () => {
          if (document.activeElement === fallback && match.isConnected) match.focus({ preventScroll: true });
        }, { once: true });
      }
    }
  }
}

function stopPolling() { clearTimeout(app.poll); }

function monitor(job, revision) {
  stopPolling();
  const chaining = job.probe?.then === "preview" && job.probe.state === "ready" && !job.preview;
  if (!Object.keys(stages).some(stage => isRunning(job[stage])) && !chaining) return;
  app.poll = setTimeout(async () => {
    if (revision !== app.selection) return;
    try { await loadSelected(job.job_id, revision); }
    catch (error) {
      if (revision === app.selection) {
        notice(error.message || "Could not refresh render status.", true);
        app.monitorFailures += 1;
        updateStageStatus(job, app.stage, evidenceStage(job, app.stage), progressLabel(job[app.stage]));
        if (app.monitorFailures < 3) monitor(job, revision);
      }
    }
  }, 2800);
}

async function loadSelected(id, revision, initial = false, force = false) {
  const job = await request(`/api/jobs/${encodeURIComponent(id)}`);
  if (revision !== app.selection) return;
  const previous = app.job;
  const leading = latestStage(job);
  if (initial || latestStage(previous || job) !== leading && app.stage === latestStage(previous || job)) {
    app.stage = leading;
    app.selectedBoard = null;
  }
  app.job = job;
  app.mode = "job";
  app.monitorFailures = 0;
  remember(id);
  const stageChanged = Object.keys(stages).some(stage => previous?.[stage]?.state !== job[stage]?.state);
  if (initial || stageChanged || force) {
    await refreshProjects(false).catch(() => {});
    if (revision !== app.selection) return;
    renderWorkbench(true);
  } else {
    const status = progressLabel(job[app.stage]);
    const evidence = evidenceStage(job, app.stage);
    updateStageStatus(job, app.stage, evidence, status);
  }
  monitor(job, revision);
}

async function openJob(id, reveal = true) {
  stopPolling();
  const revision = ++app.selection;
  const navigation = app.navigation;
  try {
    await loadSelected(id, revision, true);
    if (reveal && revision === app.selection && navigation === app.navigation) revealSelection();
  } catch (error) {
    if (revision === app.selection && app.mode === "job") monitor(app.job, revision);
    throw error;
  }
}

async function openExample(slug, reveal = true) {
  const revision = ++app.selection;
  const navigation = app.navigation;
  stopPolling();
  const example = app.examples.find(item => item.slug === slug) ||
    await request(`/api/examples/${encodeURIComponent(slug)}`);
  if (revision !== app.selection) return;
  app.example = example;
  app.mode = "example";
  remember(null);
  renderWorkbench(true);
  if (reveal && navigation === app.navigation) revealSelection();
}

function revealSelection() {
  const toggle = $("#projects-toggle");
  const compact = toggle.getClientRects().length && toggle.getAttribute("aria-expanded") === "true";
  if (compact) toggle.setAttribute("aria-expanded", "false");
  navigate("workbench", true);
  if (compact) $("#viewer-title").focus();
}

function mergedBrief(brief = {}) {
  const defaults = app.config.defaults;
  return { ...defaults, ...brief, budget_minutes: { ...defaults.budget_minutes, ...brief.budget_minutes } };
}

async function loadReferences(form) {
  const { references } = await request("/api/references");
  if (!form.isConnected || !modal.open) return;
  app.references = references;
  const list = $("#reference-list", form);
  if (list) list.innerHTML = referenceList(references, referenceValue(form, false), app.config);
}

function updateComposerFormat(form) {
  const orientation = form.elements.orientation.value;
  const format = app.config.orientations[orientation];
  $(".format-outline", form).dataset.orientation = orientation;
  const dimensions = [form.elements.master_width, form.elements.master_height];
  const [width, height] = dimensions.every(input => input.value && input.validity.valid)
    ? dimensions.map(input => 2 * Math.ceil(input.valueAsNumber / 6))
    : [format.preview.width, format.preview.height];
  $("#scene-format", form).textContent = `${format.aspect} · Draft ${width} × ${height}`;
}

function retainComposer(form) {
  if (!form.isConnected || !modal.open) return;
  const fields = [...form.elements].filter(field => field.name && field.matches("input, select, textarea") &&
    !field.matches('[type="file"]') && field.closest("#reference-picker") === null);
  app.drafts.set(form.dataset.draft, { title: $("#modal-title").textContent, fields: fields.map(field =>
    [field.name, field.type === "checkbox" ? field.checked : field.value]) });
  $("#retained-drafts").hidden = false;
}

function clearComposer(key) {
  app.drafts.delete(key);
  $("#retained-drafts").hidden = !app.drafts.size;
}

function openComposer(brief, script = "", title = "New project", key = "new", resume = true) {
  const raw = mergedBrief(brief);
  const retained = resume ? app.drafts.get(key) : null;
  openModal(retained?.title || title, sceneForm(raw, script, app.config), "modal-wide");
  const form = $("#scene-form");
  form.dataset.draft = key;
  if (retained) {
    for (const [name, value] of retained.fields) {
      const field = form.elements.namedItem(name);
      if (field.type === "checkbox") field.checked = value;
      else field.value = value;
    }
  }
  updateComposerFormat(form);
  const extensions = Object.values(app.config.reference_kinds).flatMap(kind => kind.extensions);
  const roles = [...new Set(Object.values(app.config.reference_kinds).flatMap(kind => kind.roles))];
  $("#reference-picker").innerHTML = `<div id="reference-list"><p class="empty-copy">Loading references…</p></div>
    <details class="details">
      <summary>Import reference</summary>
      ${field("Reference file", `<input id="reference-file" type="file" accept="${escape(extensions.join(","))}">`)}
      ${field("Or enter a local path", '<input id="reference-path" placeholder="/path/to/reference">')}
      <div class="field-grid">
        ${field("Ingest role", select("ingest-role", [["", "Automatic"], ...roles]))}
        ${field("Video frame limit", number("max-frames", 20, 1, 200))}
      </div>
      ${button("Import & attach", "ingest")}
      <div id="ingest-result" role="status"></div>
    </details>`;
  loadReferences(form).catch(error => {
    if (form.isConnected) $("#reference-list", form).innerHTML = feedback(error.message, true);
  });
}

function saveBriefFile(brief) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(brief, null, 2) + "\n"], { type: "application/json" }));
  const download = document.createElement("a");
  download.href = url;
  download.download = "brief.json";
  download.click();
  setTimeout(() => URL.revokeObjectURL(url), 3000);
}

function changeReference(target) {
  const row = target.closest("[data-reference]");
  if (!row) return;
  const form = $("#scene-form");
  const references = briefValue(form).references;
  const id = row.dataset.reference;
  const existing = references.find(item => item.id === id);
  const replacement = { id };
  const role = $('[name="role"]', row)?.value;
  const note = $('[name="note"]', row)?.value;
  if (role) replacement.role = role;
  if (note) replacement.note = note;
  const attached = $('[name="attach"]', row).checked;
  if (attached && existing) Object.assign(existing, replacement, { role: role || undefined, note: note || undefined });
  if (attached && !existing) references.push(replacement);
  $("#scene-references").value = JSON.stringify(attached ? references : references.filter(item => item.id !== id), null, 2);
  retainComposer(form);
  if (target.name === "attach") {
    $("#reference-list").innerHTML = referenceList(app.references, briefValue(form).references, app.config);
    $$("[data-reference]", $("#reference-list")).find(item => item.dataset.reference === id)?.querySelector("[name=attach]")?.focus();
  }
}

async function ingestReference(form) {
  const file = $("#reference-file").files[0];
  const path = $("#reference-path").value.trim();
  if (Boolean(file) === Boolean(path)) throw new Error("Choose a reference file or enter one local path.");
  const role = $('[name="ingest-role"]', form).value || undefined;
  const maxFrames = Number($('[name="max-frames"]', form).value);
  briefValue(form);
  if (!Number.isInteger(maxFrames) || maxFrames < 1 || maxFrames > 200) throw new Error("Video frame limit must be 1–200.");
  let ref;
  if (file) {
    const params = query({ filename: file.name, role, max_frames: maxFrames });
    const response = await fetch(`/api/upload?${params}`, {
      method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file,
    });
    ref = await response.json();
    if (!response.ok) throw new Error(ref.error || "Could not import file.");
  } else {
    ref = await request("/api/ingest", { path, role, max_frames: maxFrames });
  }
  if (!form.isConnected || !modal.open) { notice(`Imported ${ref.name}.`); return; }
  const references = briefValue(form).references;
  if (!references.some(item => item.id === ref.id)) references.push({ id: ref.id, role: ref.role });
  $("#scene-references", form).value = JSON.stringify(references, null, 2);
  retainComposer(form);
  $("#reference-file").value = "";
  $("#reference-path").value = "";
  await loadReferences(form);
  if (form.isConnected && modal.open) $("#ingest-result", form).innerHTML = feedback(`Attached ${ref.name}.`);
}

function examplePoster(example, priority = "lazy") {
  return `
    <button type="button" class="example-poster" data-action="open-example" data-value="${escape(example.slug)}"
      aria-label="Preview ${escape(example.title)}">
      ${example.poster_url ? `<img loading="${priority}" src="${escape(example.poster_url)}" alt="">` : ""}
      <span class="example-play" aria-hidden="true">▶</span>
    </button>`;
}

function renderLibrary(results = app.examples, openCollection = results === app.examples) {
  const grid = $("#example-results");
  const featured = openCollection ? results.find(example => example.slug === collectionFeature) : null;
  $("#example-count").textContent = `${results.length} ${results.length === 1 ? "scene" : "scenes"}`;
  const feature = $("#library-feature");
  feature.hidden = !featured;
  feature.innerHTML = featured ? `
    ${examplePoster(featured, "eager")}
    <div class="example-copy">
      <p class="eyebrow">Featured · ${escape(featured.category)}</p>
      <h2>${escape(featured.title)}</h2>
      <span class="example-format">${escape(briefLine(featured.brief))}</span>
      ${button("Use this scene", "use-example", { primary: true, value: featured.slug })}
    </div>` : "";
  grid.innerHTML = results.length ? results.filter(example => example !== featured).map(example => `<article class="example-card">
    ${examplePoster(example)}
    <div class="example-copy">
      <h2>${escape(example.title)}</h2>
      <span class="example-format">${escape(example.category)} · ${escape(briefLine(example.brief))}</span>
      ${button("Use scene", "use-example", { value: example.slug })}
    </div>
  </article>`).join("") : `<div class="library-empty"><p>No scenes match these filters.</p>
    ${button("Clear search and filters", "clear-library")}</div>`;
}

function libraryPage() {
  $("#library-content").innerHTML = `<form id="library-search" class="panel-toolbar">
    ${field("Search scenes", '<input type="search" name="query" maxlength="2000" placeholder="Try lighting">')}
    <details class="library-filters">
      <summary>Filters</summary>
      <div class="filter-fields">
        ${field("Category", select("tag", [["", "All categories"], ...app.categories]))}
        ${field("Tags", '<input name="more_tags" placeholder="e.g. camera only">', "Separate exact tags with commas.")}
      </div>
    </details>
    <button type="submit" class="button button-primary library-search-submit">Search</button>
  </form>
  <div class="category-shelf" role="group" aria-label="Scene categories">
    ${[["", "All scenes"], ...app.categories].map(item => {
      const [value, label] = Array.isArray(item) ? item : [item, item];
      return `<button type="button" data-action="library-category" data-value="${escape(value)}"
        aria-pressed="${value === ""}">${escape(label)}</button>`;
    }).join("")}
  </div>
  <div id="example-count" class="result-count" role="status"></div>
  <article id="library-feature" class="library-feature" hidden></article>
  <div id="example-results" class="example-grid"></div>`;
  renderLibrary();
}

async function searchLibrary(form) {
  const requestId = ++pendingPage;
  const values = new FormData(form);
  for (const category of $$(".category-shelf button")) {
    category.setAttribute("aria-pressed", String(category.dataset.value === values.get("tag")));
  }
  const params = new URLSearchParams();
  const words = values.get("query").trim();
  if (words) params.set("query", words);
  for (const tag of [values.get("tag"), ...values.get("more_tags").split(",").map(tag => tag.trim())]) {
    if (tag) params.append("tag", tag);
  }
  const grid = $("#example-results");
  grid.setAttribute("aria-busy", "true");
  try {
    if (!params.size) { renderLibrary(); return; }
    params.set("all", "true");
    const response = await request(`/api/examples?${params}`);
    if (requestId === pendingPage) renderLibrary(response.results);
  } catch (error) {
    if (requestId === pendingPage) notice(error.message, true);
  } finally {
    if (requestId === pendingPage) grid.removeAttribute("aria-busy");
  }
}

function diagnosticsPage() {
  $("#diagnostics-content").innerHTML = `<div class="diagnostic-grid">
    <section class="inspector-section">
      <h2>Local runtime</h2><p class="path-text">${escape(app.config.output_root)}</p>
      ${button("Check runtime", "doctor", { primary: true })}
      <div id="runtime-results" role="status"></div>
      <details class="details"><summary>Formats, brief schema and asset sources</summary>${json(app.config)}</details>
    </section>
    <section class="inspector-section">
      <h2>Operation history</h2>
      <form id="diagnostics-form">
        <div class="field-grid">
          ${field("Job ID", '<input name="job_id" pattern="[a-f0-9]{32}">')}
          ${field("Operation ID", '<input name="operation_id" pattern="[a-f0-9]{32}">')}
          ${field("Since (inclusive)", '<input name="since" aria-describedby="history-date-format">')}
          ${field("Until (exclusive)", '<input name="until" aria-describedby="history-date-format">')}
          ${field("After event", number("after", 0, 0, Number.MAX_SAFE_INTEGER))}
          ${field("Page size", number("limit", 100, 1, 500))}
        </div>
        <p id="history-date-format" class="field-hint">Use ISO 8601 with an offset, such as <code>2026-11-30T09:00:00-05:00</code>.</p>
        <button type="submit" class="button button-primary">Load history</button>
      </form>
      <div id="history-feedback" role="status"></div>
      <div id="diagnostics-results" aria-live="polite"></div>
    </section></div>`;
}

async function showHistory(form, after) {
  const data = Object.fromEntries(new FormData(form));
  if (after !== undefined) data.after = after;
  const result = await request(`/api/diagnostics?${query(data)}`);
  if (!form.isConnected) return;
  $("#history-feedback").replaceChildren();
  $("#diagnostics-results").innerHTML = `<p class="result-count" tabindex="-1">${result.events.length} events · History source ${escape(result.source)}</p>
    ${result.events.map(event => `<details class="details"><summary>${escape(event.id)}
      ${escape([event.operation, event.event || event.phase].filter(Boolean).join(" / "))}</summary>${json(event)}</details>`).join("")}
    ${result.job_sources ? `<details class="details"><summary>Job state sources</summary>${json(result.job_sources)}</details>` : ""}
    <details class="details"><summary>History metadata</summary>${json({ ...result, events: undefined })}</details>
    ${result.next_after != null ? `<div class="history-pagination">
      ${button("Next page", "next-history", { value: result.next_after })}
      <div id="page-feedback" role="status"></div>
    </div>` : ""}`;
  if (after !== undefined && app.view === "diagnostics") $("#diagnostics-results .result-count").focus();
}

async function showFrames(url, after = 0) {
  const intent = app.modalEpoch;
  const result = await request(`${url}?${query({ after, limit: 50 })}`);
  if (intent !== app.modalEpoch) return;
  openModal("PNG frames", `<p>${result.total} frames</p>
    <div class="file-list">${result.frames.map(frame => link(frame.name, frame.url, true)).join("")}</div>
    <div class="inspector-actions">${after ? button("Previous frames", "frames", { value: `${url}|${Math.max(0, after - 50)}` }) : ""}
      ${result.next_after != null ? button("More frames", "frames", { value: `${url}|${result.next_after}` }) : ""}</div>`);
}

const comparable = (before, after) => before.job_id !== after.job_id &&
  ["orientation", "seconds", "fps", "loop"].every(key => before.brief[key] === after.brief[key]);
const compareIdentity = job => `${job.job_id.slice(0, 8)} / ${jobTitle(job)}`;
const compareOptions = jobs => jobs.map(job => [job.job_id, compareIdentity(job)]);
const readyDrafts = () => app.jobs.filter(job => job.preview === "ready");

function compareDialog(preferred) {
  const drafts = readyDrafts();
  const after = drafts.find(entry => entry.job_id === preferred);
  const options = drafts.filter(entry => drafts.some(other => comparable(other, entry)));
  if (!options.length) {
    openModal("Compare drafts", "<p>No two ready drafts share the same orientation, duration, frame rate and loop settings.</p>");
    return;
  }
  openModal("Compare drafts", `<form id="compare-form">
    <p>Pairs share format, timing and loop settings.</p>
    <div class="compare-fields">
      ${field("Before", select("before", []))}
      ${field("After", select("after", compareOptions(options), after?.job_id))}
    </div>
    <div data-result role="status"></div>
    <footer class="composer-footer"><button class="button button-primary" type="submit">Compare</button></footer>
  </form>`, "modal-wide modal-compare");
  syncComparison($("#compare-form"));
}

function syncComparison(form) {
  const before = form.elements.before;
  const old = before.value;
  const drafts = readyDrafts();
  const after = drafts.find(entry => entry.job_id === form.elements.after.value);
  const eligible = drafts.filter(entry => comparable(entry, after));
  before.replaceChildren(...compareOptions(eligible).map(([value, label]) => new Option(label, value)));
  const preferred = eligible.find(job => job.job_id === old) || eligible.find(job => job.job_id === after.parent);
  if (preferred) before.value = preferred.job_id;
}

async function showComparison(form) {
  const data = { before: form.elements.before.value, after: form.elements.after.value };
  const revision = form.dataset.revision;
  const resultNode = $("[data-result]", form);
  const current = () => form.isConnected && modal.open && revision === form.dataset.revision;
  let result;
  try {
    result = await request("/api/compare", data);
  } catch (error) {
    if (current()) throw error;
    return;
  }
  if (!current()) return;
  const before = form.elements.before.selectedOptions[0].textContent;
  const after = form.elements.after.selectedOptions[0].textContent;
  const boards = Object.entries(result.artifact_urls);
  const initial = result.artifact_urls["timeline.jpg"] ? "timeline.jpg" : boards[0]?.[0];
  resultNode.innerHTML = `${initial ? field("Review board", select("board", boards.map(([name]) => [name, nameFor(name)]), initial)) : "<p>No shared boards.</p>"}
    ${boards.map(([name, url]) =>
      `<section class="comparison-board" data-board="${escape(name)}" ${name === initial ? "" : "hidden"}>
        <div class="comparison-panes">
          ${[["Before", before], ["After", after]].map(([label, title]) =>
            `<figure><figcaption><strong>${label}</strong> ${escape(title)}</figcaption>
              <div class="comparison-half"><img src="${escape(url)}" alt="${escape(nameFor(name))} · ${label}" loading="lazy"></div>
            </figure>`).join("")}
        </div>
        <div class="inspector-actions">${link("Open full board", url)}${link("Download board", url, true)}</div>
      </section>`).join("")}`;
  for (const panes of $$(".comparison-panes", resultNode)) {
    const image = $("img", panes);
    const fit = () => {
      if (image.naturalHeight) panes.style.setProperty("--pane-ratio", 2 * image.naturalWidth / image.naturalHeight);
    };
    image.addEventListener("load", fit, { once: true });
    if (image.complete) fit();
  }
}

async function queueProject(mode, form) {
  const brief = briefValue(form);
  const script = form.elements.custom_scene.checked ? $("#scene-script", form).value : undefined;
  if (script !== undefined && !script.trim()) {
    $("[data-render-feedback]", form).replaceChildren();
    $("#script-feedback", form).textContent = "Supply the Python scene before starting a render.";
    $("#scene-script", form).setAttribute("aria-invalid", "true");
    $("#scene-script", form).focus();
    $("#script-feedback", form).scrollIntoView({ block: "nearest" });
    return;
  }
  const intent = app.modalEpoch;
  retainComposer(form);
  const key = form.dataset.draft;
  const saved = app.drafts.get(key);
  const result = await request(`/api/${mode}`, { brief, script });
  const hasNewEdits = app.drafts.has(key) && app.drafts.get(key) !== saved;
  if (app.drafts.get(key) === saved) clearComposer(key);
  if (modal.open && intent === app.modalEpoch) {
    modal.close();
    await openJob(result.job_id);
  } else await refreshProjects();
  notice(`${mode === "probe" ? "Probe" : "Draft"} queued.${hasNewEdits ? " Newer edits were kept in this tab." : ""}`);
}

async function task(control, operation, resultNode = null, waiting = "") {
  if (control?.disabled || activeControls.has(control) || control?.closest("form")?.getAttribute("aria-busy") === "true") return;
  const form = control?.closest("form");
  if (form) form.setAttribute("aria-busy", "true");
  else if (control) activeControls.add(control);
  control?.setAttribute("aria-busy", "true");
  if (resultNode && waiting) resultNode.innerHTML = feedback(waiting);
  try { await operation(); }
  catch (error) {
    if (resultNode?.isConnected) resultNode.innerHTML = feedback(error.message, true);
    else notice(error.message, true);
  } finally {
    if (form?.isConnected) form.removeAttribute("aria-busy");
    if (!form && control) activeControls.delete(control);
    control?.removeAttribute("aria-busy");
  }
}

async function activate(action, target) {
  const value = target.dataset.value;
  const form = target.closest("form");
  switch (action) {
    case "focus-source":
      form.elements.custom_scene.checked = true;
      retainComposer(form);
      $("#scene-script", form).focus();
      return;
    case "library-category": {
      const search = $("#library-search");
      search.elements.tag.value = value;
      await searchLibrary(search);
      return;
    }
    case "clear-library": {
      const search = $("#library-search");
      search.reset();
      $(".library-filters", search).open = false;
      await searchLibrary(search);
      search.elements.query.focus();
      return;
    }
    case "open-job": await openJob(value); return;
    case "open-example": await openExample(value); return;
    case "select-stage":
      app.stage = value;
      app.selectedBoard = null;
      renderWorkbench(true);
      return;
    case "select-board":
      app.selectedBoard = value;
      renderWorkbench(true);
      return;
    case "retry-media": {
      const video = $("#viewer-media video");
      if (!video) return;
      target.closest(".media-recovery").remove();
      video.load();
      $(".transport-play").disabled = false;
      $(".transport-play").focus();
      return;
    }
    case "zoom-media":
      if (app.media) openModal(app.media.title, `<img class="zoom-image" src="${escape(app.media.url)}"
        alt="${escape(app.media.title)}">`, "modal-wide");
      return;
    case "example-source":
    case "use-example": {
      const intent = app.modalEpoch;
      const example = await request(`/api/examples/${encodeURIComponent(value)}`);
      if (intent !== app.modalEpoch) return;
      if (action === "use-example") openComposer(
        { ...example.brief, title: example.brief.title || example.title.replace(/[^ -~]/g, "").slice(0, 48) },
        example.script, `New project from ${example.title}`, `example/${example.slug}`);
      else openModal(`${example.title} / Python`, `${link("Download script", example.source_url, true)}
        <pre class="data-block">${escape(example.script)}</pre>`, "modal-wide");
      return;
    }
    case "validate-brief": {
      const revision = form.dataset.revision;
      const normalized = await request("/api/brief", { brief: briefValue(form) });
      if (form.isConnected && form.dataset.revision === revision) $("[data-result]", form).innerHTML = `${feedback("Brief is valid.")}
        <details class="details"><summary>Normalized brief</summary>${json(normalized)}</details>`;
      return;
    }
    case "check-script": {
      const script = $("#scene-script", form).value;
      const result = await request("/api/check", { script });
      if (form.isConnected && script === $("#scene-script", form).value) $("[data-result]", form).innerHTML = feedback(
        result.ok ? "Scene script check passed." : result.problems.join("\n"), !result.ok);
      return;
    }
    case "export-brief": saveBriefFile(briefValue(form)); return;
    case "save-composer":
      retainComposer(form);
      modal.close();
      notice("Project kept in this browser tab. Find it under Projects → Drafts in this tab.");
      return;
    case "discard-composer":
      clearComposer(form.dataset.draft);
      modal.close();
      notice("Draft discarded.");
      return;
    case "retained-drafts":
      openModal("Drafts in this tab", `<div class="file-list">${[...app.drafts.entries()].map(([key, draft]) =>
        button(draft.title, "resume-composer", { value: key })).join("")}</div>`);
      return;
    case "resume-composer":
      openComposer(undefined, "", undefined, value);
      return;
    case "ingest": await ingestReference(form); return;
    case "run-probe":
      if (form.reportValidity()) await queueProject("probe", form);
      else $("[data-render-feedback]", form).replaceChildren();
      return;
    case "refresh-job": await loadSelected(app.job.job_id, app.selection, false, true); return;
    case "refresh-projects":
      await refreshProjects(false);
      renderWorkbench(true);
      notice("Projects refreshed.");
      return;
    case "draft-probe": {
      const id = app.job.job_id;
      const revision = app.selection;
      await request("/api/draft", { job_id: id });
      if (revision === app.selection) await loadSelected(id, revision);
      else await refreshProjects();
      notice("Draft queued.");
      return;
    }
    case "approve": {
      const job = app.job;
      app.approval = { job_id: job.job_id, hashes: { ...job.preview.review_hashes } };
      openModal("Approve draft for master", approvalForm(job));
      return;
    }
    case "revise": {
      const job = app.job;
      const intent = app.modalEpoch;
      const { script, generated } = await request(`/api/jobs/${job.job_id}/source`);
      if (intent === app.modalEpoch && job.job_id === app.job?.job_id) {
        openComposer({ ...job.brief, parent: job.job_id }, generated ? "" : script,
          `Revise ${jobTitle(job)}`, `job/${job.job_id}`);
      }
      return;
    }
    case "compare": compareDialog(app.job.job_id); return;
    case "compare-all": compareDialog(); return;
    case "frames": {
      const [url, after] = value.split("|");
      await showFrames(url, Number(after || 0));
      return;
    }
    case "doctor": {
      const result = await request("/api/doctor");
      $("#runtime-results").innerHTML = `${feedback("Blender and FFmpeg are ready.")}
        <dl class="properties">${Object.entries(result.runtime).map(([name, runtime]) =>
          `<dt>${escape(name)}</dt><dd>${escape(runtime.version)}<br><code>${escape(runtime.path)}</code></dd>`).join("")}</dl>`;
      return;
    }
    case "job-diagnostics":
      navigate("diagnostics", true);
      $("#diagnostics-form").elements.job_id.value = app.job.job_id;
      $("#diagnostics-form").requestSubmit();
      return;
    case "next-history": {
      const history = $("#diagnostics-form");
      await task($('button[type="submit"]', history), () => showHistory(history, Number(value)), $("#page-feedback"), "Loading next page…");
      return;
    }
    default: throw new Error("Studio action is unavailable.");
  }
}

document.addEventListener("click", event => {
  const nav = event.target.closest("[data-view]");
  if (nav) {
    event.preventDefault();
    navigate(nav.dataset.view);
    return;
  }
  const target = event.target.closest("[data-action]");
  if (!target) return;
  const action = target.dataset.action;
  const form = target.closest("form");
  const result = action === "doctor" ? $("#runtime-results") : action === "ingest" ? $("#ingest-result") :
    form?.querySelector(action === "run-probe" ? "[data-render-feedback]" : "[data-result]");
  const waiting = action === "run-probe" ? renderWaiting(form, "probe") : "Working…";
  void task(target, () => activate(action, target), result, waiting);
});

function renderWaiting(form, mode) {
  return form.elements.custom_scene.checked ? `Queueing ${mode}…` : "Generating Python scene with Codex…";
}

document.addEventListener("submit", event => {
  const form = event.target;
  if (form.getAttribute("method") === "dialog") return;
  if (form.id === "library-search") {
    event.preventDefault();
    void searchLibrary(form);
    return;
  }
  const action = ({
    "scene-form": () => queueProject("draft", form),
    "open-job-form": async () => {
      const input = new FormData(form).get("job").trim().split(/[/\\]+/).filter(Boolean).pop();
      if (!/^[a-f0-9]{32}$/.test(input || "")) throw new Error("Enter a project folder path or its 32-character job ID.");
      const intent = app.modalEpoch;
      await openJob(input);
      if (modal.open && intent === app.modalEpoch) {
        modal.close();
        $("#viewer-title").focus();
      }
    },
    "approval-form": async () => {
      const data = new FormData(form);
      const revision = app.selection;
      const intent = app.modalEpoch;
      const approval = app.approval;
      const payload = { ...approval, notes: data.get("notes"),
        budget_minutes: data.get("budget_minutes") ? Number(data.get("budget_minutes")) : undefined,
        quality: data.get("quality") || undefined,
        samples: data.get("samples") ? Number(data.get("samples")) : undefined };
      await request("/api/finalize", payload);
      if (modal.open && intent === app.modalEpoch) modal.close();
      if (revision === app.selection && app.job?.job_id === approval.job_id) {
        await loadSelected(approval.job_id, revision);
      } else await refreshProjects();
      notice("Master queued.");
    },
    "compare-form": () => showComparison(form),
    "diagnostics-form": () => showHistory(form),
  })[form.id];
  if (!action) return;
  event.preventDefault();
  const history = form.id === "diagnostics-form";
  const composer = form.id === "scene-form";
  void task(event.submitter || $("button[type=submit]", form), action,
    history ? $("#history-feedback") : $(composer ? "[data-render-feedback]" : "[data-result]", form),
    history ? "Loading history…" : composer ? renderWaiting(form, "draft") : "Working…");
});

document.addEventListener("invalid", event => {
  const { target } = event;
  if (!target.closest("#modal")) return;
  for (let details = target.closest("details"); details; details = details.parentElement.closest("details")) {
    details.open = true;
  }
}, true);

document.addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.isComposing &&
      event.target.matches('#scene-form input:not([type="file"], [type="checkbox"])')) event.preventDefault();
});

function recordEdit(form) {
  form.dataset.revision = String(Number(form.dataset.revision || 0) + 1);
  $("[data-result]", form).replaceChildren();
}

function clearScriptFeedback(form) {
  $("#script-feedback", form).textContent = "";
  $("#scene-script", form).removeAttribute("aria-invalid");
}

document.addEventListener("input", event => {
  const form = event.target.closest("#scene-form");
  if (!form) return;
  recordEdit(form);
  retainComposer(form);
  if (event.target.id === "scene-script") clearScriptFeedback(form);
  if (["orientation", "master_width", "master_height"].includes(event.target.name)) updateComposerFormat(form);
  if (event.target.id === "scene-references") {
    event.target.removeAttribute("aria-invalid");
    $("#reference-feedback", form).textContent = "";
  }
});

document.addEventListener("change", async event => {
  const target = event.target;
  const comparison = target.closest("#compare-form");
  if (comparison) {
    if (target.name === "board") {
      for (const board of $$("[data-board]", comparison)) board.hidden = board.dataset.board !== target.value;
    } else {
      recordEdit(comparison);
      if (target.name === "after") syncComparison(comparison);
    }
    return;
  }
  const form = target.closest("#scene-form");
  if (!form) return;
  try {
    const file = target.files?.[0];
    if (target.id === "script-file" && file) {
      const source = await file.text();
      if (form.isConnected && modal.open && target.files[0] === file) {
        $("#scene-script", form).value = source;
        clearScriptFeedback(form);
        recordEdit(form);
        retainComposer(form);
      }
    } else if (target.id === "brief-file" && file) {
      const brief = JSON.parse(await file.text());
      if (!brief || typeof brief !== "object" || Array.isArray(brief)) throw new Error("Brief file must contain a JSON object.");
      const normalized = await request("/api/brief", { brief });
      if (form.isConnected && modal.open && target.files[0] === file) {
        const customScene = form.elements.custom_scene.checked;
        openComposer(normalized, $("#scene-script", form).value, $("#modal-title").textContent, form.dataset.draft, false);
        $("#scene-form").elements.custom_scene.checked = customScene;
        retainComposer($("#scene-form"));
      }
    } else if (target.id === "scene-references") {
      $("#reference-list", form).innerHTML = referenceList(app.references, briefValue(form).references, app.config);
    } else changeReference(target);
  } catch (error) {
    if (form.isConnected) $("[data-result]", form).innerHTML = feedback(error.message, true);
  }
});

$("#projects-toggle").addEventListener("click", event => {
  const toggle = event.currentTarget;
  toggle.setAttribute("aria-expanded", String(toggle.getAttribute("aria-expanded") === "false"));
});

$("#new-project").addEventListener("click", () => {
  if (!app.config) { notice("Studio is still loading.", true); return; }
  openComposer();
});

$("#open-project").addEventListener("click", () => {
  openModal("Open project", `<form id="open-job-form">
    <p>Open a Studio job from the current output directory.</p>
    <p class="path-text">${escape(app.config?.output_root)}</p>
    ${field("Job folder path or ID", '<input name="job" autocomplete="off" required>')}
    <div data-result role="status"></div>
    <footer class="composer-footer"><button type="submit" class="button button-primary">Open project</button></footer>
  </form>`);
});

async function boot() {
  const results = await Promise.allSettled([
    request("/api/config"), request("/api/jobs"), request("/api/examples?all=true"),
  ]);
  const [config, jobs, library] = results;
  if (config.status === "fulfilled") {
    app.config = config.value;
    diagnosticsPage();
    $("#service-status").textContent = "Local";
    $("#service-status").dataset.status = "online";
  } else {
    $("#service-status").textContent = "Offline";
    $("#service-status").dataset.status = "offline";
    notice("Studio configuration could not load. Reload the page to retry.", true);
  }
  if (jobs.status === "fulfilled") app.jobs = jobs.value.jobs;
  if (library.status === "fulfilled") {
    app.examples = library.value.results;
    app.categories = library.value.categories;
  }
  libraryPage();
  renderProjects();
  if (jobs.status === "rejected") $("#project-list").innerHTML = feedback("Projects could not load. Reload to retry.", true);
  if (library.status === "rejected") $("#example-results").innerHTML = feedback("Scene library could not load. Reload to retry.", true);
  if (app.selection) return;
  const saved = remembered();
  if (saved && app.jobs.some(job => job.job_id === saved)) {
    try { await openJob(saved, false); return; } catch (error) { notice(error.message, true); }
  }
  const example = app.examples.find(item => item.slug === featuredSlug) || app.examples[0];
  if (example) await openExample(example.slug, false);
  else {
    showMedia(null);
    $("#inspector-content").innerHTML = '<p class="empty-copy">Open a project or start a new scene.</p>';
  }
}

boot().catch(error => notice(error.message, true));
