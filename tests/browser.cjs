// Test-only helpers. The skill and demo do not load Playwright.
const { chromium } = require('playwright');
const { createInterface } = require('node:readline');

exports.python = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
exports.launchBrowser = () => chromium.launch({
  executablePath: process.env.CHROMIUM_EXECUTABLE || undefined,
  headless: true,
  args: ['--disable-background-networking'],
});

exports.previewUrl = (child) => new Promise((resolve, reject) => {
  const lines = createInterface({input: child.stdout});
  const timer = setTimeout(() => fail(new Error('Timed out starting preview')), 12000);
  function fail(error) {
    clearTimeout(timer);
    lines.close();
    reject(error);
  }
  child.once('error', fail);
  child.once('exit', () => fail(new Error('Preview stopped before opening')));
  lines.once('line', line => {
    clearTimeout(timer);
    if (!/^http:\/\/127\.0\.0\.1:\d+\/[\w-]+\/$/.test(line)) {
      fail(new Error('Unexpected preview address'));
      return;
    }
    resolve(line);
    lines.close();
  });
});
