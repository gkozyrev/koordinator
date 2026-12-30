const updated = document.querySelector('[data-updated]');
document.querySelector('[data-language]')?.addEventListener('change', event => {
  const language = event.target.value;
  document.cookie = `koordinator_lang=${language}; Path=/; Max-Age=31536000; SameSite=Lax`;
  location.replace(location.href.split('#')[0]);
});

const main = document.querySelector('[data-live]');
document.querySelector('#project')?.addEventListener('change', event => {
  const picker = event.target;
  if (picker.selectedOptions[0]?.hasAttribute('data-create-project')) {
    picker.form.reset();
    location.assign('team?new=project&project=' + encodeURIComponent(picker.value));
    return;
  }
  picker.form.submit();
});
document.addEventListener('input', event => {
  const form = event.target.closest('form[data-edit]');
  if (form) form.dataset.dirty = '';
});
setTimeout(() => document.querySelector('[data-flash]:not(.failure)')?.remove(), 7000);

const dialog = document.querySelector('#new-task');

document.addEventListener('click', event => {
  if (event.target.closest('[data-open-task]')) dialog?.showModal();
});
dialog?.querySelector('[data-close]').addEventListener('click', () => dialog.close());

if (main) {
  const active = main.querySelector('.queue a[aria-current]');
  if (active && matchMedia('(min-width: 761px)').matches) {
    active.scrollIntoView({ block: 'nearest' });
  }
  const canRefresh = () =>
    !document.hidden &&
    !dialog?.open &&
    !document.querySelector('form[data-edit]:focus-within, form[data-dirty], details[open]') &&
    !main.contains(document.activeElement) &&
    !document.querySelector('[data-flash]');

  setInterval(async () => {
    if (!canRefresh()) return;
    try {
      const response = await fetch(location.href, { cache: 'no-store' });
      if (!response.ok || !canRefresh()) return;
      const next = new DOMParser().parseFromString(await response.text(), 'text/html');
      const fresh = next.querySelector('[data-live]');
      if (fresh && canRefresh()) {
        if (!main.isEqualNode(fresh)) {
          const selected = '.queue a[aria-current]';
          const sameItem = main.querySelector(selected)?.href === fresh.querySelector(selected)?.href;
          const listOffset = main.querySelector('.queue')?.scrollTop;
          const textOffset = main.querySelector('.reader')?.scrollTop;
          main.replaceChildren(...fresh.childNodes);
          if (listOffset) main.querySelector('.queue')?.scrollTo(0, listOffset);
          if (sameItem && textOffset) main.querySelector('.reader')?.scrollTo(0, textOffset);
        }
        updated.textContent = updated.dataset.fresh;
      }
    } catch {
      if (canRefresh()) updated.textContent = updated.dataset.offline;
    }
  }, 12000);
}

const more = document.querySelector('.more');
document.addEventListener('click', event => {
  if (more?.open && !event.target.closest('.rail')) more.open = false;
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && more?.open) {
    more.open = false;
    more.querySelector('summary').focus();
  }
});

document.querySelector('[data-copy-link]')?.addEventListener('click', async event => {
  const button = event.currentTarget;
  const input = button.previousElementSibling;
  input.select();
  try {
    await navigator.clipboard.writeText(input.value);
  } catch {
    if (!document.execCommand('copy')) return;
  }
  button.textContent = button.dataset.done;
});

function connectionSettings({client, agent, token}, url) {
  const name = 'koordinator-' + agent;
  const headers = {Authorization: 'Bearer ' + token};
  if (client === 'codex') {
    return ['~/.codex/config.toml', '[mcp_servers.' + name + ']\nurl = ' + JSON.stringify(url) +
      '\nhttp_headers = { Authorization = "' + headers.Authorization + '" }'];
  }
  const server = {url, headers};
  if (client === 'claude') server.type = 'http';
  const settings = client === 'other' ? server : {mcpServers: {[name]: server}};
  const file = {cursor: '~/.cursor/mcp.json', claude: '.mcp.json', other: 'HTTP'}[client];
  return [file, JSON.stringify(settings, null, 2)];
}

const connectionPanel = document.querySelector('[data-instructions]');
function clearConnection() {
  connectionPanel.hidden = true;
  connectionPanel.querySelector('[data-key]').value = '';
  connectionPanel.querySelectorAll('[data-copy-field]').forEach(button => {
    button.onclick = null;
    button.textContent = button.dataset.label || button.textContent;
  });
}
if (connectionPanel) {
  connectionPanel.querySelector('[data-hide-key]').onclick = clearConnection;
  window.addEventListener('pagehide', clearConnection);
}

document.querySelector('[data-connect]')?.addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector('button');
  button.disabled = true;
  const error = document.querySelector('[data-error]');
  error.hidden = true;
  clearConnection();
  try {
    const response = await fetch(location.href, {method: 'POST', body: new FormData(form)});
    if (!response.ok) throw new Error();
    const issued = await response.json();
    // A reverse proxy can replace Host with the internal service address.
    const endpoint = new URL(issued.url);
    const url = endpoint.protocol === 'https:' ? endpoint.href : new URL(endpoint.pathname, location.origin).href;
    const [file, config] = connectionSettings(issued, url);
    connectionPanel.querySelector('[data-url]').value = url;
    connectionPanel.querySelector('[data-key]').value = issued.token;
    connectionPanel.querySelector('[data-guide]').textContent = file;
    const fields = {url, key: issued.token, config};
    connectionPanel.querySelectorAll('[data-copy-field]').forEach(copy => {
      copy.dataset.label = copy.textContent;
      copy.onclick = async () => {
        const value = fields[copy.dataset.copyField];
        try {
          await navigator.clipboard.writeText(value);
        } catch {
          const field = document.createElement('textarea');
          field.value = value;
          connectionPanel.append(field);
          field.select();
          const copied = document.execCommand('copy');
          field.remove();
          if (!copied) return;
        }
        copy.textContent = copy.dataset.done;
      };
    });
    connectionPanel.hidden = false;
    const fresh = await (await fetch(location.href)).text();
    const updatedList = new DOMParser().parseFromString(fresh, 'text/html').querySelector('.ai-connect .office-card:last-child');
    if (updatedList) document.querySelector('.ai-connect .office-card:last-child').replaceWith(updatedList);
  } catch {
    if (connectionPanel.hidden) error.hidden = false;
  } finally {
    button.disabled = false;
  }
});

document.querySelector('[name="permanent"]')?.addEventListener('change', event => {
  event.target.form.elements.expiration.disabled = event.target.checked;
});
document.addEventListener('input', event => {
  if (event.target.matches('[data-filter]')) {
    const query = event.target.value.toLocaleLowerCase().trim();
    document.querySelectorAll('[data-match]').forEach(row => {
      row.hidden = !row.textContent.toLocaleLowerCase().includes(query);
    });
  }
});
document.addEventListener('click', event => {
  const button = event.target.closest('[data-mark]');
  if (!button) return;
  const text = button.form.elements.text;
  const mark = button.dataset.mark;
  const start = text.selectionStart, end = text.selectionEnd;
  const suffix = mark.startsWith('*') ? mark : '';
  text.setRangeText(mark + text.value.slice(start, end) + suffix, start, end);
  text.setSelectionRange(start + mark.length, end + mark.length);
  text.dispatchEvent(new Event('input',{bubbles:true}));
  text.focus();
});
function sidePanel(details) {
  const summary = details.querySelector('summary');
  const form = details.querySelector('form');
  if (!form || !summary) return;
  const panel = document.createElement('dialog');
  panel.className = 'sheet-panel';
  const head = document.createElement('div');
  head.className = 'dialog-head';
  const title = document.createElement('h2');
  title.textContent = summary.textContent;
  const close = document.createElement('button');
  close.textContent = '×';
  close.setAttribute('aria-label', document.documentElement.lang === 'ru' ? 'Закрыть' : 'Close');
  close.onclick = () => panel.close();
  head.append(title, close);
  panel.append(head);
  summary.addEventListener('click', event => {
    event.preventDefault();
    document.body.append(panel);
    panel.append(form);
    panel.showModal();
  });
  panel.onclose = () => { details.append(form); panel.remove(); };
}
document.querySelectorAll('details.sheet,details.action.ask').forEach(sidePanel);
document.querySelectorAll('select[data-search],select[name=recipient]').forEach(select => {
  const box = document.createElement('details');
  box.className = 'lookup';
  const trigger = document.createElement('summary');
  const search = document.createElement('input');
  search.type = 'search';
  search.placeholder = select.dataset.search || (document.documentElement.lang === 'ru' ? 'Поиск сотрудников' : 'Search teammates');
  select.after(box);
  box.append(trigger, search);
  const buttons = Array.from(select.options, option => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = option.text;
    button.onclick = () => {
      select.selectedIndex = option.index;
      trigger.textContent = option.text;
      box.open = false;
      trigger.focus();
    };
    box.append(button);
    return button;
  });
  if (!buttons.length) return;
  select.hidden = true;
  trigger.textContent = select.selectedOptions[0].text;
  box.ontoggle = () => { if (box.open) search.focus(); };
  search.oninput = () => buttons.forEach(b => {
    b.hidden = !b.textContent.toLocaleLowerCase().includes(search.value.toLocaleLowerCase());
  });
  search.onkeydown = event => {
    if (event.key === 'Enter') { event.preventDefault(); buttons.find(b => !b.hidden)?.click(); }
  };
  select.oninvalid = event => { event.preventDefault(); box.open = true; search.focus(); };
});
document.addEventListener('keydown', event => {
  const search = document.querySelector('[data-project-search]');
  if (search && (event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k' &&
      !document.querySelector('dialog[open], [data-dirty]')) {
    event.preventDefault();
    search.click();
  }
});

const driveUpload = document.querySelector('[data-drive]');
if (driveUpload) driveUpload.elements.file.multiple = true;
driveUpload?.addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const files = Array.from(form.elements.file.files);
  const origin = form.elements.origin.value;
  const folder = form.elements.folder.value.replace(/^\/+|\/+$/g, '');
  const button = form.querySelector('button');
  const error = form.querySelector('output');
  const label = button.textContent;
  const post = async fields => {
    const response = await fetch(location.href, {method: 'POST', body: new URLSearchParams(fields)});
    if (!response.ok) throw new Error();
    return response.json();
  };
  button.disabled = true;
  error.hidden = true;
  try {
    for (const [index, file] of files.entries()) {
      button.textContent = label + ' ' + (index + 1) + '/' + files.length;
      const path = [folder, file.name].filter(Boolean).join('/');
      const {url, key} = await post({action: 'prepare', path, size: file.size, origin});
      if (url) {
        const response = await fetch(url, {
          method: 'PUT', body: file, credentials: 'omit', referrerPolicy: 'no-referrer',
          headers: {'If-None-Match': '*', 'Content-Disposition': 'attachment'}
        });
        if (!response.ok) throw new Error();
        await post({action: 'finish', key});
      } else {
        const body = new FormData();
        body.set('file', file);
        body.set('folder', folder);
        body.set('origin', origin);
        body.set('action', 'upload');
        const response = await fetch(location.href, {method: 'POST', body, headers: {Accept: 'application/json'}});
        if (!response.ok || !(await response.json()).id) throw new Error();
      }
    }
    location.search = new URLSearchParams({project: new URLSearchParams(location.search).get('project'), view: 'drive'});
  } catch {
    error.hidden = false;
    button.textContent = label;
    button.disabled = false;
  }
});

document.querySelectorAll('[data-copy-markdown]').forEach(button => {
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(button.dataset.copyMarkdown);
      const label = button.textContent;
      button.textContent = button.dataset.copied;
      setTimeout(() => { button.textContent = label; }, 1500);
    } catch {
      window.prompt('Markdown', button.dataset.copyMarkdown);
    }
  });
});
