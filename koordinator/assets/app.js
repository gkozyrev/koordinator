const updated = document.querySelector('[data-updated]');
document.querySelector('[data-language]')?.addEventListener('change', event => {
  const language = event.target.value;
  document.cookie = `koordinator_lang=${language}; Path=/; Max-Age=31536000; SameSite=Lax`;
  location.replace(location.href.split('#')[0]);
});

const main = document.querySelector('[data-live]');
document.querySelector('#project')?.addEventListener('change', event => event.target.form.submit());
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

document.querySelector('[data-connect]')?.addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector('button');
  button.disabled = true;
  const error = document.querySelector('[data-error]');
  const instructions = document.querySelector('[data-instructions]');
  const manual = document.querySelector('[data-manual]');
  error.hidden = instructions.hidden = manual.hidden = true;
  try {
    const response = await fetch(location.href, {method: 'POST', body: new FormData(form)});
    if (!response.ok) throw new Error();
    const blob = await response.blob();
    const {agent, client} = JSON.parse(await blob.text());
    if (!/^(codex|claude|cursor|other)-[a-f0-9]{20}$/.test(agent)) throw new Error();
    const link = document.createElement('a');
    link.download = agent + '.json';
    link.href = URL.createObjectURL(blob);
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
    manual.hidden = client !== 'other';
    instructions.hidden = !manual.hidden;
    instructions.querySelector('input').value = 'file=$(mktemp) && curl -fsSL https://raw.githubusercontent.com/gkozyrev/koordinator/v0.2.1/install/connect.py -o "$file" && python3 "$file" ~/Downloads/' + link.download;
    const fresh = await (await fetch(location.href)).text();
    const updatedList = new DOMParser().parseFromString(fresh, 'text/html').querySelector('.ai-connect .office-card:last-child');
    if (updatedList) document.querySelector('.ai-connect .office-card:last-child').replaceWith(updatedList);
  } catch {
    error.hidden = false;
  } finally {
    button.disabled = false;
  }
});
