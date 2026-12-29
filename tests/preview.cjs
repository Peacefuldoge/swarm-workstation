// Smoke-test the isolated demo. Pass --capture to regenerate the README image.
const { launchBrowser, previewUrl, python } = require('./browser.cjs');
const { spawn } = require('node:child_process');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = path.resolve(__dirname, '..');

async function main() {
  const child = spawn(python, ['-B', 'demo.py'], {
    cwd: root, windowsHide: true, stdio: ['ignore', 'pipe', 'inherit'],
  });
  let browser;
  try {
    const url = await previewUrl(child);
    browser = await launchBrowser();
    const page = await browser.newPage({
      viewport: {width: 1040, height: 717}, locale: 'zh-CN', colorScheme: 'light',
      deviceScaleFactor: 1.5, reducedMotion: 'reduce',
    });
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(url);
    await page.locator('#graph .node').first().waitFor();
    assert.equal(await page.locator('#graph .node').count(), 4);
    assert.equal(await page.innerText('#msgCount'), '8');
    assert.match(await page.innerText('#peerCount'), /4 条/);
    assert.match(await page.innerText('#runPicker'), /合成演示/);
    if (process.argv.includes('--capture')) {
      await page.screenshot({path: path.join(root, 'docs', 'preview.png'), fullPage: true});
    }
    await page.click('[data-member="/root/dev"]');
    assert.match(await page.innerText('#inspector'), /按字段值去重/);
    await page.click('#graph .edge.peer');
    assert.equal(await page.locator('#messages .event-block').count(), 4);
    await page.fill('#search', '已修正');
    assert.equal(await page.locator('#messages .event-block').count(), 1);
    await page.click('#messages .jump');
    assert.match(await page.innerText('#mode'), /历史回放/);
    await page.click('#latest');
    await page.click('[data-tab=flow]');
    assert.equal(await page.locator('.bar').count(), 4);
    await page.locator('.phase-step').nth(1).click();
    assert.equal(await page.innerText('#phase'), '反例交接');
    await page.click('#latest');
    await page.click('[data-tab=map]');
    await page.emulateMedia({colorScheme: 'dark'});
    for (const width of [320, 380, 540, 820, 1100]) {
      await page.setViewportSize({width, height: 820});
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      const fit = await page.evaluate(() => {
        const parts = [...document.querySelectorAll('#graph .node, #graph .edge')];
        const boxes = parts.map(p => p.getBoundingClientRect());
        return document.body.scrollWidth <= innerWidth && boxes.every((b, i) =>
          boxes.slice(i + 1).every(c => b.left >= c.right || b.right <= c.left ||
            b.top >= c.bottom || b.bottom <= c.top));
      });
      assert.ok(fit, 'overlap at width ' + width);
    }
    await page.click('#settings');
    await page.click('#shutdown');
    await page.click('#stop');
    await page.locator('#net').getByText('已停止').waitFor();
    assert.deepEqual(errors, []);
    console.log('PASS demo, member cards, messages, playback, workflow, five widths and stop');
  } finally {
    if (browser) await browser.close();
    if (child.exitCode === null) child.kill();
  }
}

main().catch(error => {
  console.error(error.message.replace(/http:\S+/g, 'URL'));
  process.exitCode = 1;
});
