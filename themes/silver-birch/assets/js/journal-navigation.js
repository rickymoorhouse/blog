(() => {
  const ukMonth = new Intl.DateTimeFormat('en-GB', { month: 'numeric', timeZone: 'Europe/London' });
  const seasons = ['winter', 'spring', 'summer', 'autumn'];
  function setSeason() {
    const month = Number(ukMonth.format(new Date()));
    document.documentElement.dataset.season = seasons[Math.floor((month % 12) / 3)];
  }
  setSeason();
  window.addEventListener('pageshow', setSeason);

  const titleSelector = '.featured-card > a, .post a:has(.post-title), .post-list h4 a, .journal-project-copy h2 a';
  let selectedTitle;
  document.addEventListener('click', event => {
    const link = event.target.closest?.(titleSelector);
    const title = link?.querySelector('h3, .post-title') ?? link;
    selectedTitle = title && { title, url: link.href };
  });

  function animateTitle(transition, title) {
    if (!transition) return;
    if (!title) {
      transition.skipTransition();
      return;
    }
    title.style.viewTransitionName = 'journal-post-title';
    transition.finished.then(() => title.style.removeProperty('view-transition-name'));
  }

  window.addEventListener('pageswap', event => {
    const target = event.activation?.entry?.url;
    animateTitle(event.viewTransition, selectedTitle?.url === target ? selectedTitle?.title : null);
    selectedTitle = null;
  });
  window.addEventListener('pagereveal', event => {
    animateTitle(event.viewTransition, document.querySelector('.journal-article-header h1'));
  });
})();
