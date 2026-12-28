import { readFileSync, writeFileSync, mkdirSync, rmSync, copyFileSync } from 'node:fs';
import { site, locales, ids } from './catalog.mjs';

const read = file => readFileSync(file, 'utf8').trim();
// Only copy these headings and code blocks, never the surrounding operator notes.
function section(file, heading) {
  const part = read('../docs/' + file).split('## ' + heading + '\n')[1];
  if (!part) throw Error('Missing heading ' + heading);
  return part.split('\n## ')[0].trim();
}
function shell(section) {
  const block = section.match(/```sh\n[\s\S]*?\n```/);
  if (!block) throw Error('Missing shell example');
  return block[0];
}
const installation = shell(section('POSTGRES.md','Native Python'));
const cutoff = installation.indexOf('\n.venv/bin/python local.py demo');
if (cutoff < 0) throw Error('Review the native installation example');
const snippets = {
  compose: shell(read('../START.md').split('## From a release')[1]),
  sourceBuild: shell(read('../START.md').split('## From source')[1]).replace('git clone https://github.com/gkozyrev/koordinator.git\ncd koordinator\n', ''),
  install: installation.slice(0,cutoff) + '\n```',
  team: shell(section('LOCAL.md','Create a team')),
  grant: shell(section('LOCAL.md','Connect an agent')),
  backup: shell(section('POSTGRES.md','PostgreSQL upgrades and backups')).replaceAll('koordinator.dump', '"$backup_dir/koordinator.dump"'),
  roles: section('LOCAL_RU.md','Оператор').split('\n\n').find(p => p.startsWith('| Роль')),
};
for (const dir of ['public','src/content/docs']) {
  rmSync(dir, {recursive:true, force:true});
  mkdirSync(dir, {recursive:true});
}
for (const asset of ['plex-latin.woff2','plex-cyrillic.woff2','plex-OFL.txt']) {
  copyFileSync('../koordinator/assets/' + asset, 'public/' + asset);
}
copyFileSync('../brand/relay/favicon.svg','public/favicon.svg');
copyFileSync('../brand/relay/favicon.svg','src/mark.svg');
copyFileSync('relay.svg','public/relay.svg');

for (const [lang, prefix] of Object.entries(locales)) {
  const root = site + prefix;
  const lines = [], full = [];
  for (const dir of ['public','src/content/docs']) mkdirSync(dir + prefix, {recursive:true});
  for (const id of ids) {
    const source = read('pages/' + lang + '/' + id + '.md')
      .replace(/\{\{(\w+)\}\}/g, (_, key) => {
        if (!snippets[key]) throw Error(key);
        return snippets[key];
      });
    const [heading, description] = source.split('\n\n');
    const title = heading.slice(2);
    const render = raw => source.replace(/\]\(@([\w.-]+)\)/g, (_, key) => {
      if (key.endsWith('.txt')) return '](' + root + key + ')';
      if (!ids.includes(key)) throw Error(key);
      return '](' + (raw ? root + key + '.md' : prefix + (key === 'index' ? '' : key + '/')) + ')';
    });
    writeFileSync('src/content/docs' + prefix + id + '.md',
      '---\ntitle: ' + JSON.stringify(title) + '\ndescription: ' + JSON.stringify(description)
      + '\n---\n' + render(false).slice(heading.length).trim() + '\n');
    const md = render(true) + '\n';
    writeFileSync('public' + prefix + id + '.md', md);
    lines.push('- [' + title + '](' + root + id + '.md): ' + description);
    full.push(md);
  }
  const intro = lang === 'ru' ? 'Локальная версия для команд и их ИИ-агентов' : 'Local preview for teams and their AI agents';
  writeFileSync('public' + prefix + 'llms.txt', '# Koordinator\n\n> ' + intro + '\n\n## Markdown\n\n' + lines.join('\n') + '\n');
  writeFileSync('public' + prefix + 'llms-full.txt', full.join('\n---\n\n'));
}
