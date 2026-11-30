const assert = require('node:assert/strict');
const { chromium } = require(process.env.STUDIO_PLAYWRIGHT_MODULE || 'playwright');

const origin = process.env.STUDIO_WORKBENCH_TEST_URL || 'http://127.0.0.1:8765';
const scene = 'def build(kit):\n    kit.box("Cube", 1)\n    kit.camera((2, -4, 2), (0, 0, 0))\n';

function button(root, name) {
  return root.getByRole('button', { name, exact: typeof name === 'string' });
}

async function checkScript(page, dialog, script, valid) {
  await dialog.getByLabel('Python scene', { exact: false }).fill(script);
  const response = page.waitForResponse(result => result.url().endsWith('/api/check') && result.request().method() === 'POST');
  await button(dialog, 'Check script').click();
  const result = await response;
  assert.equal(result.status(), 200);
  assert.equal((await result.json()).ok, valid);
  await dialog.getByRole('status').getByText(valid ? /check passed/i : /syntax/i).waitFor();
}

async function compose(page) {
  const open = button(page, 'New project');
  await open.focus();
  await page.keyboard.press('Enter');
  const dialog = page.getByRole('dialog', { name: 'New project' });
  await dialog.waitFor();
  const prompt = dialog.getByLabel('Scene brief');
  assert.ok(await prompt.evaluate(node => node === document.activeElement), 'composer focuses the brief');
  await prompt.fill('A cube on the stage.');
  await dialog.getByRole('checkbox', { name: 'Use my own Python' }).check();
  await checkScript(page, dialog, 'def build(:', false);
  await checkScript(page, dialog, scene, true);
  await dialog.getByText('Render settings', { exact: true }).click();
  const seed = dialog.getByLabel('Seed', { exact: true });
  const seedDefault = await seed.inputValue();
  await seed.fill('');
  for (const action of ['Run draft', 'Run probe']) {
    await dialog.getByText('Render settings', { exact: true }).click();
    await button(dialog, action).click();
    assert.equal(await seed.evaluate(node => document.activeElement === node && !node.validity.valid), true,
      `${action} reveals and focuses the invalid seed`);
  }
  await seed.fill(seedDefault);
  const asset = 'wikimedia:File:Red, white and blue.jpg';
  await dialog.getByLabel('Open asset IDs').fill(asset);
  await dialog.getByLabel('Orientation').selectOption('square');
  await dialog.getByLabel('Master width').fill('722');
  await dialog.getByLabel('Master height').fill('722');
  await dialog.getByLabel('Transparent background').check();
  await dialog.getByLabel('MP4 matte').fill('#345672');
  await dialog.getByLabel('Export VP9 WebM').check();
  assert.match(await dialog.locator('#scene-format').textContent(), /Draft 242 × 242/);

  const validation = page.waitForResponse(result => result.url().endsWith('/api/brief') && result.request().method() === 'POST');
  await button(dialog, 'Validate brief').click();
  const response = await validation;
  assert.equal(response.status(), 200);
  const brief = await response.json();
  assert.equal(brief.prompt, 'A cube on the stage.');
  assert.deepEqual(brief.assets, [asset]);
  assert.deepEqual(brief.size, [722, 722]);
  assert.equal(brief.transparent, true);
  assert.equal(brief.matte, '#345672');
  assert.deepEqual(brief.extras, ['webm']);
  await page.keyboard.press('Escape');
  await dialog.waitFor({ state: 'hidden' });
  assert.ok(await open.evaluate(node => node === document.activeElement), 'closing the composer restores focus');
}

async function library(page) {
  const nav = button(page, 'Scene library');
  await nav.click();
  assert.equal(await nav.getAttribute('aria-current'), 'page');
  await page.getByText('Filters', { exact: true }).click();
  const tags = page.getByRole('textbox', { name: /^Tags\b/ });
  await tags.fill('does-not-match-studio-browser-regression');
  await button(page, 'Search').click();
  await page.getByText('No scenes match these filters.', { exact: true }).waitFor();
  const search = page.getByRole('searchbox', { name: 'Search scenes' });
  await button(page, 'Clear search and filters').click();
  assert.equal(await search.evaluate(node => document.activeElement === node), true);
  await page.getByText('Filters', { exact: true }).click();
  assert.equal(await tags.inputValue(), '');
  await tags.fill('camera only');
  await button(page, 'Search').click();
  await page.locator('#example-count').getByText('2 scenes', { exact: true }).waitFor();
  await tags.fill('');
  await search.fill('quizzicalnoexamplematches');
  const noMatches = page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.pathname === '/api/examples' && url.searchParams.get('query') === 'quizzicalnoexamplematches';
  });
  await search.press('Enter');
  assert.equal((await noMatches).status(), 200);
  await page.locator('#example-results:not([aria-busy])').waitFor({ state: 'attached' });
  const tally = page.locator('#example-count');
  await tally.getByText('0 scenes', { exact: true }).waitFor();
  await search.fill('camera');
  await search.press('Enter');
  await tally.getByText('16 scenes', { exact: true }).waitFor();
  await search.fill('black hole');
  await search.press('Enter');
  const featured = button(page, 'Preview Black Hole Accretion');
  await featured.waitFor();
  const slowQuery = url => url.pathname === '/api/examples' && url.searchParams.get('query') === 'slothasnomatch';
  let start, release;
  const held = new Promise(resolve => { start = resolve; });
  const gate = new Promise(resolve => { release = resolve; });
  await page.route(slowQuery, async route => {
    start();
    await gate;
    await route.continue();
  });
  try {
    await search.fill('slothasnomatch');
    await search.press('Enter');
    await held;
    await search.fill('black hole');
    const replacement = page.waitForResponse(response => new URL(response.url()).searchParams.get('query') === 'black hole');
    await search.press('Enter');
    assert.equal((await replacement).status(), 200);
    const slow = page.waitForResponse(response => slowQuery(new URL(response.url())));
    release();
    await (await slow).finished();
    assert.ok(await featured.isVisible(), 'the completed slow search did not replace the current results');
  } finally {
    release();
    await page.unroute(slowQuery);
  }
  await featured.click();
  const title = page.getByRole('heading', { name: 'Black Hole Accretion' });
  await title.waitFor();
  assert.equal(await title.evaluate(node => document.activeElement === node), true);
}

async function playback(page) {
  const playing = button(page, 'Pause');
  const paused = button(page, 'Play');
  const video = page.locator('#viewer-media video');
  await page.waitForFunction(() => document.querySelector('#viewer-media video')?.readyState >= 1);
  await paused.focus();
  await page.keyboard.press('Space');
  await playing.waitFor();
  await page.waitForFunction(() => document.querySelector('#viewer-media video')?.currentTime > 0.2);
  await page.keyboard.press('Space');
  await paused.waitFor();
  assert.ok(await video.evaluate(node => node.paused));
  const repeat = button(page, 'Repeat clip');
  await repeat.click();
  assert.equal(await repeat.getAttribute('aria-pressed'), 'true');
  assert.equal(await video.evaluate(node => node.loop), true);
  await repeat.click();

  const scrub = page.getByRole('slider', { name: 'Scrub clip by frame' });
  await scrub.press('Home');
  await page.waitForFunction(() => {
    const video = document.querySelector('#viewer-media video');
    return video.currentTime === 0 && !video.seeking;
  });
  for (const frame of [1, 2, 3]) {
    await scrub.press('ArrowRight');
    await page.waitForFunction(frame => {
      const video = document.querySelector('#viewer-media video');
      return Math.abs(video.currentTime - frame / 24) < 0.005 && !video.seeking;
    }, frame);
    assert.equal(Number(await scrub.inputValue()), frame, 'the slider stays on the requested frame');
  }
}

async function diagnostics(page) {
  const nav = button(page, 'Diagnostics');
  await nav.click();
  assert.equal(await nav.getAttribute('aria-current'), 'page');
  const check = page.waitForResponse(response => response.url().endsWith('/api/doctor'));
  await button(page, 'Check runtime').click();
  assert.equal((await check).status(), 200);
  await button(page, 'Load history').click();
  await page.getByText(/events · History source/).waitFor();
}

async function shortComposer(browser) {
  const page = await browser.newPage({ viewport: { width: 320, height: 600 }, reducedMotion: 'reduce' });
  try {
    await page.goto(origin);
    await button(page, 'New project').click();
    const dialog = page.getByRole('dialog', { name: 'New project' });
    await dialog.getByLabel('Scene brief').fill('A cube under a soft light.');
    await dialog.getByRole('checkbox', { name: 'Use my own Python' }).check();
    const render = button(dialog, 'Run draft');
    const footer = await render.boundingBox();
    assert.ok(footer.y >= 0 && footer.y + footer.height <= 600);
    await render.click();
    const scriptError = dialog.getByText('Supply the Python scene before starting a render.');
    assert.equal(await scriptError.evaluate(node => {
      const bounds = node.getBoundingClientRect();
      const body = node.closest('.composer-body').getBoundingClientRect();
      return bounds.top >= body.top && bounds.bottom <= body.bottom;
    }), true, 'missing Python message is visible inside the scrolling body');
    await dialog.getByLabel('Python scene', { exact: false }).fill(scene);
    let accept, fail;
    const started = new Promise(resolve => { accept = resolve; });
    const response = new Promise(resolve => { fail = resolve; });
    await page.route('**/api/draft', async route => {
      accept();
      await response;
      await route.fulfill({ status: 400, json: { error: 'Fixture rejected the draft.' } });
    });
    try {
      await render.click();
      await started;
      await dialog.getByText('Queueing draft…').waitFor();
    } finally {
      fail();
    }
    await dialog.getByText('Fixture rejected the draft.').waitFor();
    console.log('Composer visibility and rejection passed at 320×600');
  } finally {
    await page.close();
  }
}

async function automaticComposer(browser) {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  try {
    await page.goto(origin);
    await button(page, 'New project').click();
    const dialog = page.getByRole('dialog', { name: 'New project' });
    const manual = dialog.getByRole('checkbox', { name: 'Use my own Python' });
    assert.equal(await manual.isChecked(), false, 'new projects start in automatic mode');
    assert.equal(await dialog.getByLabel('Python scene', { exact: false }).isVisible(), false);
    const prompt = 'A cube unfolding into a paper fan.';
    await dialog.getByLabel('Scene brief').fill(prompt);
    for (const [action, endpoint] of [['Run probe', 'probe'], ['Run draft', 'draft']]) {
      let release;
      const wait = new Promise(resolve => { release = resolve; });
      await page.route(`**/api/${endpoint}`, async route => {
        await wait;
        await route.fulfill({ status: 400, json: { error: 'Authoring fixture failure.' } });
      }, { times: 1 });
      const started = page.waitForRequest(req => req.url().endsWith(`/api/${endpoint}`) && req.method() === 'POST');
      try {
        await button(dialog, action).click();
        const body = (await started).postDataJSON();
        assert.equal(body.brief.prompt, prompt);
        assert.equal(Object.hasOwn(body, 'script'), false);
        await dialog.getByText('Generating Python scene with Codex…').waitFor();
      } finally {
        release();
      }
      await dialog.getByText('Authoring fixture failure.').waitFor();
      assert.equal(await dialog.getByLabel('Scene brief').inputValue(), prompt);
    }
    console.log('Automatic authoring is the default for new probes and drafts, and failures keep the brief');
  } finally {
    await page.close();
  }
}

async function retainedComposer(browser) {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  try {
    await page.goto(origin);
    await button(page, 'New project').click();
    const dialog = page.getByRole('dialog');
    const brief = dialog.getByLabel('Scene brief');
    await brief.fill('The first composition');
    await button(dialog, 'Go to Python scene').click();
    const editor = dialog.getByLabel('Python scene', { exact: false });
    assert.ok(await editor.evaluate(node => node === document.activeElement));
    await editor.fill(scene);

    let posts = 0;
    let start, release;
    const submitted = new Promise(resolve => { start = resolve; });
    const pending = new Promise(resolve => { release = resolve; });
    await page.route('**/api/draft', async route => {
      posts += 1;
      start(route.request().postDataJSON());
      await pending;
      await route.fulfill({ status: 201, json: { job_id: 'a'.repeat(32) } });
    });
    try {
      await dialog.getByLabel('Scene title').press('Enter');
      assert.equal(await dialog.locator('form#scene-form').getAttribute('aria-busy'), null);
      await button(dialog, 'Run draft').focus();
      await page.keyboard.press('Space');
      const queued = await submitted;
      assert.equal(queued.brief.prompt, 'The first composition');
      await brief.fill('The newer composer edit');
      await page.keyboard.press('Escape');
      assert.equal(await dialog.isVisible(), false);
    } finally {
      release();
    }
    await page.getByText(/Newer edits were kept in this tab/).waitFor();
    assert.equal(posts, 1, 'only explicit submission posts');

    await button(page, 'Use this scene').click();
    await brief.fill('A separate library draft');
    await page.keyboard.press('Escape');
    await button(page, 'New project').click();
    assert.equal(await brief.inputValue(), 'The newer composer edit');
    await dialog.getByText('References', { exact: true }).click();
    await dialog.getByText('Edit reference IDs, roles and notes as JSON').click();
    const references = dialog.getByLabel('Job references', { exact: false });
    await references.fill('{invalid');
    await page.keyboard.press('Escape');

    let responseStarted, releaseReferences;
    const incoming = new Promise(resolve => { responseStarted = resolve; });
    const responseGate = new Promise(resolve => { releaseReferences = resolve; });
    await page.route('**/api/references', async route => {
      responseStarted();
      await responseGate;
      await route.fulfill({ json: { references: [] } });
    });
    try {
      await button(page, 'New project').click();
      await incoming;
      const loaded = page.waitForResponse(response => response.url().endsWith('/api/references'));
      releaseReferences();
      await (await loaded).finished();
      await page.getByText('Loading references…').waitFor({ state: 'hidden' });
      assert.ok(await brief.evaluate(node => node === document.activeElement), 'background loading preserves focus');
    } finally {
      releaseReferences();
    }
    await button(dialog, 'Run draft').click();
    assert.equal(await references.getAttribute('aria-invalid'), 'true');
    assert.ok(await references.evaluate(node => node === document.activeElement));
    assert.equal(await references.inputValue(), '{invalid');
    assert.equal(posts, 1, 'invalid reference JSON does not post');

    await button(dialog, 'Discard draft').click();
    await button(page, 'Projects').click();
    await button(page, 'Drafts in this tab').click();
    await dialog.getByRole('button', { name: 'New project from Black Hole Accretion' }).click();
    assert.equal(await brief.inputValue(), 'A separate library draft');
    console.log('Independent composer drafts, explicit submit, and delayed reference focus passed at 390×844');
  } finally {
    await page.close();
  }
}

async function workspaceReflow(browser) {
  const page = await browser.newPage({ viewport: { width: 320, height: 740 }, reducedMotion: 'reduce' });
  try {
    await page.goto(origin);
    await page.getByRole('heading', { name: 'Black Hole Accretion' }).waitFor();
    await button(page, 'Projects').click();
    let requested = 0;
    await page.route('**/api/jobs', route => {
      requested += 1;
      return route.fulfill({ json: { jobs: [{
        job_id: 'b'.repeat(32), brief: { title: 'External job' }, preview: 'ready',
      }] } });
    });
    await button(page, 'Refresh projects').click();
    await page.getByRole('button', { name: /External job/ }).waitFor();
    assert.equal(requested, 1);
    await button(page, 'Projects').click();
    const cards = page.locator('#filmstrip button');
    const original = await cards.evaluateAll(elements => elements.map(el => el.dataset.value));
    const perfume = cards.filter({ hasText: 'Perfume Bottle Light Study' });
    await perfume.focus();
    await page.keyboard.press('Enter');
    await page.getByRole('heading', { name: 'Perfume Bottle Light Study' }).waitFor();
    assert.deepEqual(await cards.evaluateAll(elements => elements.map(el => el.dataset.value)), original);
    assert.ok(await perfume.evaluate(node => node === document.activeElement));
    await page.getByRole('link', { name: 'Inspector' }).click();
    assert.equal(await page.evaluate(() => document.activeElement.id), 'inspector');
    const portraitHeight = async width => {
      await page.setViewportSize({ width, height: 844 });
      return (await page.locator('#viewer-media').boundingBox()).height;
    };
    assert.ok(Math.abs(await portraitHeight(555) - await portraitHeight(556)) < 4);

    await page.setViewportSize({ width: 320, height: 740 });
    await page.addStyleTag({ content: 'html { font-size: 28px !important; }' });
    for (const view of ['Workbench', 'Scene library', 'Diagnostics']) {
      await button(page, view).click();
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        `${view} fits the viewport at twice the base text size`);
      if (view === 'Scene library') {
        assert.ok((await page.getByRole('searchbox').boundingBox()).width > 200);
        await button(page, /^space$/i).click();
        await page.getByText('Black Hole Accretion', { exact: true }).last().waitFor();
        assert.equal(await button(page, /^space$/i).getAttribute('aria-pressed'), 'true');
      }
    }
    console.log('Project refresh, ordered browsing, portrait continuity, inspector jump and 200% mobile text passed');
  } finally {
    await page.close();
  }
}

async function run(browser, viewport) {
  const page = await browser.newPage({ viewport, reducedMotion: 'reduce' });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('response', response => {
    if (response.status() >= 400) errors.push(`${response.status()} ${response.url()}`);
  });
  try {
    const response = await page.goto(origin, { waitUntil: 'domcontentloaded' });
    assert.equal(response.status(), 200);
    assert.ok(await page.getByRole('link', { name: 'Studio guide' }).isVisible());
    if (viewport.width < 800) {
      const toggle = button(page, 'Projects');
      assert.equal(await toggle.getAttribute('aria-expanded'), 'false');
      await toggle.click();
      assert.ok(await button(page, 'Open job…').isVisible());
      await toggle.click();
      assert.equal(await button(page, 'Open job…').isVisible(), false);
    }
    await compose(page);
    await library(page);
    await playback(page);
    await diagnostics(page);
    await button(page, 'Workbench').click();
    const sizes = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
    assert.ok(sizes[0] <= sizes[1], `horizontal page overflow at ${viewport.width}px`);
    assert.deepEqual(errors, []);
    console.log(`Workbench flow passed at ${viewport.width}×${viewport.height}`);
  } finally {
    await page.close();
  }
}

async function main() {
  const browser = await chromium.launch({ headless: true, channel: process.env.STUDIO_BROWSER_CHANNEL });
  try {
    for (const viewport of [{ width: 1440, height: 960 }, { width: 390, height: 844 }]) {
      await run(browser, viewport);
    }
    await shortComposer(browser);
    await automaticComposer(browser);
    await retainedComposer(browser);
    await workspaceReflow(browser);
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
