(() => {
  const widget = document.querySelector('[data-journal-filters]');
  if (!widget) return;

  const controls = widget.querySelector('.journal-filter-buttons');
  const buttons = [...controls.querySelectorAll('button[data-topic]')];
  const all = widget.querySelector('[data-journal-all]');
  const results = widget.querySelector('[data-journal-results]');
  const more = widget.querySelector('[data-journal-more]');
  const status = widget.querySelector('.journal-filter-status');
  const topics = new Map();
  let selection = 0;
  let shown = 0;
  let entries = [];

  function reloadLightbox() {
    if (typeof lightbox !== 'undefined') lightbox.reload();
  }

  function render(topic) {
    results.replaceChildren(...entries.slice(0, shown).map(entry => entry.cloneNode(true)));
    all.hidden = topic !== 'all';
    results.hidden = topic === 'all';
    more.hidden = shown >= entries.length;
    if (topic === 'all') {
      status.textContent = '';
    } else if (entries.length) {
      status.textContent = 'Showing ' + Math.min(shown, entries.length) + ' recent ' + topic + ' entries';
    } else {
      status.textContent = 'No recent entries in this topic.';
    }
    reloadLightbox();
  }

  function loadTopic(source) {
    if (!topics.has(source)) {
      topics.set(source, fetch(source).then(response => {
        if (!response.ok) throw new Error('Topic entries are unavailable');
        return response.text();
      }).then(html => {
        const template = document.createElement('template');
        template.innerHTML = html;
        return [...template.content.children];
      }).catch(error => {
        topics.delete(source);
        throw error;
      }));
    }
    return topics.get(source);
  }

  controls.addEventListener('click', async event => {
    const button = event.target.closest('button[data-topic]');
    if (!button) return;

    const current = ++selection;
    const topic = button.dataset.topic;
    const source = button.dataset.topicSource;
    let nextEntries = [];
    if (source) {
      status.textContent = 'Loading recent ' + topic + ' entries…';
      try {
        nextEntries = await loadTopic(source);
      } catch {
        if (current === selection) status.textContent = 'Could not load entries. Select the topic to try again.';
        return;
      }
    }
    if (current !== selection) return;

    entries = nextEntries;
    shown = 10;
    buttons.forEach(item => item.setAttribute('aria-pressed', String(item === button)));
    render(topic);
  });

  more.addEventListener('click', () => {
    shown += 10;
    render(controls.querySelector('[aria-pressed="true"]').dataset.topic);
  });
  controls.hidden = false;
})();
