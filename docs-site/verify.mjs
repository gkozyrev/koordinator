import { readFileSync, existsSync, statSync, readdirSync } from 'node:fs';
import assert from 'node:assert/strict';
import { site, ids, locales } from './catalog.mjs';

const read = path => readFileSync('dist' + path, 'utf8');
const expected = new Set(['404.html']);
for (const [lang, prefix] of Object.entries(locales)) {
  const index = read(prefix + 'llms.txt');
  const pages = [];
  for (const id of ids) {
    const path = prefix + (id === 'index' ? '' : id + '/');
    const raw = prefix + id + '.md';
    expected.add(path.slice(1) + 'index.html');
    expected.add(raw.slice(1));
    const md = read(raw);
    pages.push(md);
    assert.ok(index.includes('](' + site + raw + '): '), raw);
    assert.match(md, /^# /);
    assert.doesNotMatch(md, /<html|PRODUCT_RU|\{\{|\]\(@/i);
    if (lang === 'en') assert.doesNotMatch(md, /[а-яё]/i);
    for (const [,url] of md.matchAll(/\]\(([^)]+)\)/g)) {
      assert.ok(url.startsWith(site + prefix) && existsSync('dist' + new URL(url).pathname), url);
    }
    const html = read(path + 'index.html');
    assert.ok(html.includes('href="' + raw + '"'), path);
    for (const [,link] of html.matchAll(/(?:href|src)="([^"]+)"/g)) {
      const url = new URL(link, site + path);
      if (url.origin !== site) continue;
      let file = 'dist' + url.pathname;
      assert.ok(existsSync(file), path + ' → ' + link);
      if (statSync(file).isDirectory()) file += '/index.html';
      assert.ok(existsSync(file), file);
      if (url.hash) assert.ok(readFileSync(file, 'utf8').includes('id="' + decodeURIComponent(url.hash.slice(1)) + '"'), link);
    }
  }
  assert.equal(read(prefix + 'llms-full.txt'), pages.join('\n---\n\n'));
  assert.match(read(prefix + 'mcp.md'), /project_overview/);
}
assert.deepEqual(new Set(readdirSync('dist',{recursive:true}).filter(f => /\.(md|html)$/.test(f))), expected);
assert.ok(existsSync('dist/pagefind/pagefind.js'));
console.log('Verified links, page inventory and both Markdown exports.');
