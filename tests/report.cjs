// Optional browser checks. Run with Playwright and Chromium available to Node.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

const root = path.resolve(__dirname, '..');
const out = path.join(root, 'build', 'review-qa');
const url = pathToFileURL(path.join(root, 'report', 'index.html')).href;

async function verifyDownload(page, button, name) {
  const pending = page.waitForEvent('download');
  await page.locator(button).click();
  const download = await pending;
  assert.equal(download.suggestedFilename(), name + '.csv');
  const file = await fs.readFile(await download.path(), 'utf8');
  const csv = await fs.readFile(path.join(root, 'results', name + '.csv'), 'utf8');
  // The report quotes every field, the original CSV uses minimal quoting.
  const actual = file.trim().split(/\r?\n/).map(row =>
    row.slice(1, -1).split('","').map(v => v.replaceAll('""', '"')));
  const expected = csv.trim().split(/\r?\n/).map(row => row.split(','));
  assert.deepEqual(actual, expected);
}

async function verifyPage(browser) {
  const page = await browser.newPage({offline: true, reducedMotion: 'reduce', hasTouch: true});
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });
  await page.goto(url);
  await page.evaluate(() => document.fonts.ready);
  assert.equal(await page.locator('#overall').innerText(), '8.97%');
  assert.equal(await page.locator('#both').getAttribute('aria-pressed'), 'true');
  assert.equal(await page.locator('input[name=prior]').count(), 4);
  assert.match(await page.locator('#pair-detail').innerText(), /237 of 896.*3.78%/);
  await page.locator('input[name=prior]:checked').focus();
  await page.keyboard.press('ArrowUp');
  assert.match(await page.locator('#pair-detail').innerText(), /278 of 1,501.*4.43%/);
  await page.locator('.pair-option').first().tap();
  assert.match(await page.locator('#pair-detail').innerText(), /5,015 of 61,782.*79.89%/);
  await page.locator('.pair-option').last().tap();
  await page.locator('#rate').tap();
  assert.equal(await page.locator('.basis').last().innerText(), '237 of 896');
  assert.equal(await page.locator('#scenarios tr').count(), 4);
  assert.match(await page.locator('#tradeoff').innerText(), /9.1 times.*3.78% to 20.11%/);
  await page.locator('#rate').focus();
  await page.keyboard.press('Tab');
  assert.equal(await page.evaluate(() => document.activeElement.id), 'count');
  await page.keyboard.press('Enter');
  assert.equal(await page.locator('#count').getAttribute('aria-pressed'), 'true');
  assert.equal(await page.locator('.basis').last().innerText(), '3.78% of returns');
  assert.equal(await page.locator('#legend').isVisible(), false);
  assert.equal(await page.locator('.fill').first().evaluate(e => getComputedStyle(e).transitionDuration), '0s');
  await page.locator('#rate').tap();
  assert.equal(await page.locator('#legend').isVisible(), true);
  await page.locator('#both').tap();
  const options = await page.locator('option').evaluateAll(list => list.map(e => e.value));
  assert.equal(options.length, 8);
  for (const [width, height] of [[320, 740], [390, 844], [740, 420], [741, 900],
                                [768, 1024], [950, 700], [951, 768], [1366, 1080]]) {
    await page.setViewportSize({width, height});
    for (const option of options) {
      await page.selectOption('#category', option);
      assert.ok(await page.locator('#rows tr').count() > 0);
      assert.match(await page.locator('#query').textContent(), /SELECT/);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, option);
      if (width === 1366) await verifyDownload(page, '#download', option);
    }
    await page.selectOption('#category', 'diagnosis');
    if ([320, 390, 768, 1366].includes(width)) {
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({path: path.join(out, 'report-' + width + '.png'), fullPage: true});
      await page.locator('#count').tap();
      await page.screenshot({path: path.join(out, 'returns-' + width + '.png')});
      await page.locator('#both').tap();
    }
  }
  await page.locator('#coverage summary').click();
  assert.match(await page.locator('#review-query').innerText(), /WINDOW at_least/);
  await verifyDownload(page, '#save-review', 'review_coverage');
  await page.selectOption('#category', 'discharge');
  await page.emulateMedia({media: 'print'});
  assert.match(await page.locator('#name').innerText(), /Discharge destination/);
  assert.equal(await page.locator('#pair-detail').isVisible(), true);
  assert.equal(await page.locator('#review-query').isVisible(), false);
  await page.pdf({path: path.join(out, 'print.pdf'), format: 'A4', printBackground: true});
  assert.deepEqual(errors, []);
  console.log('Passed 8 viewport sizes, 8 group options, 9 CSV exports, keyboard, touch and print.');
}

(async () => {
  await fs.mkdir(out, {recursive: true});
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH});
  try {
    await verifyPage(browser);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
