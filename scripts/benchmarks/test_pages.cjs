// Run with Node.js and Playwright Chromium. All pages and assets are local.
const assert = require('node:assert/strict');
const { resolve } = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');
const reports = require('./data/reports.json');

async function checkResize(page, prefix) {
  for (const path of ['benchmark/index.html', 'llm/benchmark.html', 'soc/index.html']) {
    await page.goto(pathToFileURL(resolve(__dirname, '../..', prefix, path)).href);
    const matrix = page.locator('.matrix:visible').first();
    const sort = matrix.locator('.matrix-model button').first();
    const toggle = matrix.locator('.sort-toggle');
    await page.setViewportSize({ width: 382, height: 678 });
    await toggle.click();
    await sort.click();
    const rows = matrix.locator('.matrix-row');
    const order = () => rows.evaluateAll(links => links.map(link => link.href));
    const sorted = await order();
    for (const [width, height] of [[951, 543], [669, 825], [600, 800], [382, 678]]) {
      await page.setViewportSize({ width, height });
      assert.equal(await toggle.isVisible(), width < 600);
      assert.equal(await sort.isVisible(), width >= 600);
      assert.equal(await matrix.locator('.cell > span').first().isVisible(), width < 600);
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      assert.deepEqual(await order(), sorted);
    }
    assert.equal(await page.locator('.evaluate a:not(.btn.primary)').count(), 0);
  }
}

async function check(page, prefix, width) {
  const visit = (key, hash = '') => page.goto(
    pathToFileURL(resolve(__dirname, '../..', prefix, key, 'benchmark.html')).href + hash
  );
  await page.setViewportSize({ width, height: 900 });
  for (const [key, report] of Object.entries(reports)) {
    await visit(key);
    for (const [slug, name] of Object.entries(report.models)) {
      await page.locator(`.models a[href="#${slug}"]`).click();
      assert.equal(new URL(page.url()).hash, '#' + slug);
      assert((await page.locator('.nav-lang').getAttribute('href')).endsWith('#' + slug));
      const panel = page.locator('#' + slug);
      if (width === 1280) {
        await page.reload();
        assert.equal(await page.locator('.models [aria-selected="true"]').getAttribute('href'), '#' + slug);
      }
      assert(await panel.isVisible());
      if (key === 'llm') {
        const headers = panel.locator('.matrix-model button');
        assert.deepEqual(await headers.allTextContents(),
          ['NPU TPS', 'CPU TPS', 'GPU TPS', 'NPU PPS', 'CPU PPS', 'GPU PPS']);
        const reset = panel.locator('.sort-reset');
        const toggle = panel.locator('.sort-toggle');
        const rows = panel.locator('.matrix-row');
        const order = () => rows.evaluateAll(links => links.map(link => link.href));
        const original = await order();
        if (await toggle.isVisible()) await toggle.click();
        assert(await reset.isHidden());
        await headers.nth(3).click();
        if (await toggle.isVisible()) await toggle.click();
        assert(await reset.isVisible());
        const pps = await panel.locator('.matrix-row:not(.reference) .cell:nth-child(5)[data-value]')
          .evaluateAll(cells => cells.map(cell => Number(cell.dataset.value)));
        assert(pps.length > 1);
        assert.deepEqual(pps, [...pps].sort((a, b) => b - a));
        await reset.click();
        assert.equal(await reset.getAttribute('hidden'), '');
        assert.deepEqual(await order(), original);
      }
      const summary = panel.locator('details:has(.version-table)');
      assert((await summary.locator('summary').innerText()).includes(name));
      await summary.locator('summary').click();
      assert.equal(await page.locator('.model-panel:visible').count(), 1);
      assert(await summary.locator('table').first().isVisible());
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      if (await summary.locator('table').first().locator('th').count() === 3) {
        assert(await summary.locator('.results-wrap').evaluate(el => el.scrollWidth <= el.clientWidth));
      }
      if (slug === 'whisper-medium') {
        const qcs = summary.locator('tbody:has(a[href*="qcs6490"])');
        assert.match(await qcs.innerText(), /13\.588 sec/);
        assert.doesNotMatch(await qcs.innerText(), /7\.672 sec/);
      }
      if (slug === 'gemma-4-e4b') {
        assert.match(await summary.innerText(), /134\.68/);
        assert.doesNotMatch(await summary.innerText(), /1203\.80/);
      }
    }
  }
  await visit('llm', '#gemma-4-e4b');
  const panel = page.locator('#gemma-4-e4b');
  for (const [column, metric, expected] of [[0, 'TPS', '15.19'], [3, 'PPS', '638.97']]) {
    const link = panel.locator('.matrix-model a').nth(column);
    if (!(await link.isVisible())) await panel.locator('.sort-toggle').click();
    await link.click();
    const graph = panel.locator(await link.getAttribute('href'));
    await graph.locator('.bars').first().waitFor({ state: 'visible' });
    assert((await graph.locator('summary').innerText()).includes(metric));
    assert((await graph.locator('a[href*="sm8735"]').innerText()).includes(expected));
  }
  for (const hash of ['#v1-6-0', '#summary']) {
    await visit('llm', hash);
    await page.locator(hash).waitFor({ state: 'visible' });
    assert((await page.locator('.nav-lang').getAttribute('href')).endsWith(hash));
  }
}

(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    const errors = [];
    page.setDefaultTimeout(5000);
    page.on('pageerror', error => errors.push(error.message));
    await page.route(/^https?:/, route => route.abort());
    for (const prefix of ['', 'en']) {
      await checkResize(page, prefix);
      for (const width of [1280, 390, 320]) await check(page, prefix, width);
    }
    assert.deepEqual(errors, []);
    console.log('Benchmark tabs, tables, charts and anchors passed in both languages.');
  } finally {
    await browser.close();
  }
})();
