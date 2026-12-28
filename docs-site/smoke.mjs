import { chromium } from 'playwright-core';
import assert from 'node:assert/strict';
import { locales, ids } from './catalog.mjs';
const origin = process.env.PREVIEW || 'http://127.0.0.1:8926';
const browser = await chromium.launch({executablePath: process.env.CHROMIUM});
try {
  const page = await browser.newPage();
  await page.addInitScript(() => {
    let copied;
    Object.defineProperty(navigator,'clipboard',{value:{writeText: async t => {copied = t}, readText: async () => copied}});
  });
  page.setDefaultTimeout(8000);
  page.on('pageerror', console.error);
  for (const [lang, prefix] of Object.entries(locales)) {
    const index = await (await fetch(origin + prefix + 'llms.txt')).text();
    const url = new URL(index.match(/\((https?:[^)]+\/mcp\.md)\)/)[1]);
    assert.equal(url.pathname, prefix + 'mcp.md');
    const response = await fetch(origin + url.pathname);
    assert.match(response.headers.get('content-type'), /text\/(markdown|plain)/);
    const md = await response.text();
    assert.match(md, /project_overview/);
    assert.doesNotMatch(md, /<html/i);
    for (const width of [375, 1440]) {
      await page.setViewportSize({width,height:850});
      for (const id of ids) {
        const path = prefix + (id === 'index' ? '' : id + '/');
        await page.goto(origin + path);
        await page.evaluate(() => document.fonts.ready);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, path);
        if (id === 'mcp') {
          await page.locator('.tools button').click();
          await page.waitForSelector('.tools button:disabled');
          assert.equal(await page.evaluate(() => navigator.clipboard.readText()), md);
        }
      }
      await page.goto(origin + prefix);
      await page.click('[data-open-modal]');
      await page.locator('dialog input').first().fill(lang === 'en' ? 'sponsor' : 'ответственного');
      await page.locator('dialog a[href*="/mcp/"]').first().waitFor();
      console.log(lang, width, 'layout, clipboard and search passed');
    }
  }
} finally { await browser.close(); }
