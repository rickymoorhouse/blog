(() => {
  const widget = document.querySelector('[data-journal-filters]');
  if (!widget) return;
  const controls = widget.querySelector('.journal-filter-buttons');
  const buttons = [...controls.querySelectorAll('button[data-topic]')];
  const all = widget.querySelector('[data-journal-all]');
  const results = widget.querySelector('[data-journal-results]');
  const more = widget.querySelector('[data-journal-more]');
  const status = widget.querySelector('.journal-filter-status');
  const templates = new Map([...widget.querySelectorAll('template[data-journal-topic]')].map(t => [t.dataset.journalTopic,t]));
  let active = 'all', shown = 0;
  function reloadLightbox() {
    if (typeof lightbox !== 'undefined' && typeof lightbox.reload === 'function') lightbox.reload();
  }
  function render() {
    if (active === 'all') {
      results.replaceChildren();
      all.hidden = false; results.hidden = true; more.hidden = true;
      status.textContent = '';
    } else {
      const nodes = [...templates.get(active).content.children];
      results.replaceChildren(...nodes.slice(0, shown).map(n => n.cloneNode(true)));
      all.hidden = true; results.hidden = false; more.hidden = shown >= nodes.length;
      status.textContent = nodes.length ? 'Showing ' + Math.min(shown,nodes.length) + ' recent ' + active + ' entries' : 'No recent entries in this topic.';
    }
    reloadLightbox();
  }
  function select(topic) {
    if (topic !== 'all' && !templates.has(topic)) topic = 'all';
    active = topic; shown = 10;
    buttons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.topic === topic)));
    render();
  }
  controls.addEventListener('click', e => {
    const button = e.target.closest('button[data-topic]');
    if (button) select(button.dataset.topic);
  });
  more.addEventListener('click', () => { shown += 10; render(); });
  controls.hidden = false;
})();
