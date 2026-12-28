const main = document.querySelector('[data-live]');
document.querySelector('#project')?.addEventListener('change', event => event.target.form.submit());
document.addEventListener('input', event => {
  const form = event.target.closest('form[data-edit]');
  if (form) form.dataset.dirty = '';
});
setTimeout(() => document.querySelector('[data-flash]:not(.failure)')?.remove(), 7000);

const dialog = document.querySelector('#new-task');

document.querySelectorAll('[data-open-task]').forEach(button => {
  button.addEventListener('click', () => dialog?.showModal());
});
dialog?.querySelector('[data-close]').addEventListener('click', () => dialog.close());

if (main) {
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
        main.replaceChildren(...fresh.childNodes);
        document.querySelector('[data-updated]').textContent = 'Только что';
      }
    } catch {
      if (canRefresh()) document.querySelector('[data-updated]').textContent = 'Нет связи';
    }
  }, 12000);
}
