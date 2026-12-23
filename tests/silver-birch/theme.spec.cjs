const path = require('node:path');
const { test, expect } = require('@playwright/test');

const article = '/blog/2026/gitops-deployment-of-api-connect/';
const apiErrorArticle = '/blog/2018/view-api-error-detail/';
const guide = '/style-guide/';
const walk = '/blog/2025/selborne/';
const sectionMap = '/blog/2024/france/';
const galleries = ['/photos/2026-02-12-stockholm/', '/photos/2026-04-copenhagen/'];

async function openPage(page, route) {
  const response = await page.goto(route);
  expect(response?.ok(), `HTTP response for ${route}`).toBeTruthy();
}

test.beforeEach(async ({ page, baseURL }) => {
  const origin = new URL(baseURL).origin;
  await page.route(url => url.origin !== origin, route => {
    const url = new URL(route.request().url());
    if (url.hostname === 'api.mapbox.com' && url.pathname.endsWith('/mapbox-gl.js')) {
      return route.fulfill({ path: path.join(__dirname, 'mapbox-fixture.js'), contentType: 'text/javascript' });
    }
    return route.abort();
  });
});

for (const [name, route, ready] of [
  ['home', '/', '[data-journal-filters] button[data-topic="all"]'],
  ['journal', '/stream/', 'main h1'],
  ['annual-archive', '/blog/2004/', 'main h1'],
  ['article', article, '.journal-metadata'],
  ['walk', walk, '#map svg'],
]) {
  for (const [label, theme] of [['daylight', 'light'], ['dusk', 'dark']]) {
    test(`${name} in ${label} @visual`, async ({ page }, info) => {
      await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
      await openPage(page, route);
      await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
      await expect(page.locator(ready).first()).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(info.project.use.viewport.width);
      await page.evaluate(() => document.fonts.ready);
      const nameWithTheme = `${name}-${label}.png`;
      await expect(page).toHaveScreenshot(nameWithTheme, {
        animations: 'disabled',
        timeout: 15_000,
      });
    });
  }
}

test('loads theme assets and the design guide', async ({ page, request }) => {
  await openPage(page, guide);
  await expect(page.locator('[data-style-guide] .sg-swatch').first()).toBeVisible();
  const bundle = page.locator('link[rel="stylesheet"][href^="/css/silver-birch.bundle.min."]');
  await expect(bundle).toHaveCount(1);
  await expect(page.locator('link[rel="stylesheet"][href^="/css/main.min."]')).toHaveCount(0);
  const stylesheet = await bundle.getAttribute('href');
  const artwork = await page.getByRole('link', { name: 'Transparent botanical artwork (WebP)' }).getAttribute('href');
  for (const asset of [stylesheet, artwork]) expect((await request.get(asset)).ok()).toBeTruthy();
  const flights = await request.get('/flights.json');
  expect(flights.ok()).toBeTruthy();
  expect((await flights.json()).features.length).toBeGreaterThan(0);
});

test('uses sans for interface text and metadata, serif for editorial content, and mono for code', { tag: '@presentation' }, async ({ page }) => {
  await openPage(page, article);
  const sans = /^system-ui, sans-serif$/;
  for (const selector of ['.journal-tagline', '.side nav a', '.journal-metadata', '.journal-metadata time']) {
    await expect(page.locator(selector).first()).toHaveCSS('font-family', sans);
  }
  await expect(page.locator('.journal-metadata time').first()).toHaveCSS('font-variant-numeric', 'tabular-nums');
  await expect(page.locator('h1').first()).toHaveCSS('font-family', /, serif$/);
  await expect(page.locator('.e-content p').first()).toHaveCSS('font-family', /, serif$/);
  await expect(page.locator('.e-content code').first()).toHaveCSS('font-family', /ui-monospace/);
});

test('shows the gallery date and location', async ({ page }) => {
  await openPage(page, '/photos/2026-10-10-beacon-hill/');
  const metadata = page.locator('.journal-article-header .journal-metadata');
  const date = metadata.locator('time');
  const location = metadata.locator('dd:has(svg use[href$="#map-pin"])');
  await expect(date).toBeVisible();
  await expect(location).toBeVisible();
});

test('aligns gallery dates with location labels', { tag: '@presentation' }, async ({ page }) => {
  await openPage(page, '/photos/2026-10-10-beacon-hill/');
  const metadata = page.locator('.journal-article-header .journal-metadata');
  const date = metadata.locator('time');
  const location = metadata.locator('dd:has(svg use[href$="#map-pin"])');
  const dateTop = await date.evaluate(element => {
    const range = document.createRange();
    range.selectNodeContents(element);
    return range.getBoundingClientRect().top;
  });
  const locationTop = await location.evaluate(element => {
    const value = element.lastChild;
    const range = document.createRange();
    range.selectNodeContents(value);
    return range.getBoundingClientRect().top;
  });
  expect(Math.abs(dateTop - locationTop)).toBeLessThan(1);
});

test('shows the number of published photographs only on multi-image entries', async ({ page }) => {
  await openPage(page, '/photos/');
  const entries = page.locator('.journal-photo-entry');
  expect(await entries.count()).toBeGreaterThan(1);
  let galleries = 0;
  let singles = 0;
  for (const entry of await entries.all()) {
    const link = entry.getByRole('link');
    const count = entry.locator('.journal-photo-count');
    if (await link.evaluate(anchor => anchor.classList.contains('glightbox'))) {
      await expect(count).toHaveCount(0);
      singles++;
      continue;
    }

    const href = await link.getAttribute('href');
    const gallery = await page.context().newPage();
    try {
      await gallery.route(url => url.origin !== new URL(page.url()).origin, route => route.abort());
      await openPage(gallery, href);
      const photos = await gallery.locator('.photo-list .photo-image-wrapper img').count();
      expect(photos).toBeGreaterThan(1);
      await expect(count).toHaveText(`${photos} photos`);
      await expect(count.locator('svg[aria-hidden="true"] use')).toHaveAttribute('href', /#gallery$/);
      galleries++;
    } finally {
      await gallery.close();
    }
  }
  expect(galleries).toBeGreaterThan(0);
  expect(singles).toBeGreaterThan(0);

  const single = entries.locator('a.glightbox').first();
  const original = await single.evaluate(anchor => anchor.href);
  await single.click();
  await expect(page.locator('.gslide.current .gslide-image img')).toHaveAttribute('src', original);
});

test('uses WebP gallery previews while linking to the originals', async ({ page }) => {
  for (const gallery of galleries) {
    await openPage(page, gallery);
    const images = page.locator('.photo-image-wrapper a.glightbox');
    await expect(images.first().locator('img')).toBeVisible();
    for (const image of await images.all()) {
      const preview = image.locator('img');
      const src = await preview.getAttribute('src');
      expect(src).toMatch(/\.webp(?:$|\?)/);
      expect(src).not.toBe(await image.getAttribute('href'));
      expect(Number(await preview.getAttribute('width'))).toBeLessThanOrEqual(1000);
      expect(Number(await preview.getAttribute('height'))).toBeLessThanOrEqual(1000);
    }
  }
});

test('places the photography heading above masonry and captions below covers', async ({ page }) => {
  await openPage(page, '/photos/');
  const masonry = page.getByRole('region', { name: 'Photo entries' });
  const heading = page.getByRole('heading', { name: 'Photos', exact: true });
  const cover = masonry.locator('img').first();
  const caption = masonry.locator('img + h2').first();
  const date = masonry.locator('time').first();

  expect((await heading.boundingBox()).y).toBeLessThan((await masonry.boundingBox()).y);
  await expect(masonry.locator('h1')).toHaveCount(0);
  const imageBox = await cover.boundingBox();
  expect((await caption.boundingBox()).y).toBeGreaterThanOrEqual(imageBox.y + imageBox.height);
  expect((await date.boundingBox()).y).toBeGreaterThan((await caption.boundingBox()).y);
});

test('keeps natural photo proportions, below-image EXIF and original-image lightbox', async ({ page }) => {
  await openPage(page, galleries[0]);
  const figure = page.locator('.photo-image-wrapper').first();
  const link = figure.getByRole('link');
  const photo = link.locator('img');
  const metadata = figure.locator('figcaption .journal-photo-meta');
  await expect(metadata).toContainText(/mm/);
  const shownRatio = await photo.evaluate(img => img.clientWidth / img.clientHeight);
  const imageRatio = Number(await photo.getAttribute('width')) / Number(await photo.getAttribute('height'));
  expect(shownRatio).toBeCloseTo(imageRatio, 2);
  const photoBox = await photo.boundingBox();
  expect((await metadata.boundingBox()).y).toBeGreaterThanOrEqual(photoBox.y + photoBox.height);

  const original = await link.evaluate(anchor => anchor.href);
  await link.click();
  await expect(page.locator('.gslide.current .gslide-image img')).toHaveAttribute('src', original);
  await page.keyboard.press('Escape');
  await expect(page.locator('#glightbox-body')).toBeHidden();
});

test('keeps consecutive inline photos aligned and separated', async ({ page }) => {
  await openPage(page, '/blog/2026/netherlands/');
  const photos = page.locator('.e-content .journal-inline-photo img');
  const first = await photos.nth(0).boundingBox();
  const second = await photos.nth(1).boundingBox();
  expect(Math.abs(second.y - first.y)).toBeLessThanOrEqual(2);
  const gap = second.x - (first.x + first.width);
  expect(gap).toBeGreaterThan(0);
});

test('embeds the optimized API error demo as a controlled video', async ({ page, request }) => {
  await openPage(page, apiErrorArticle);
  const video = page.locator('video');
  await expect(video).toHaveAttribute('controls', '');
  await expect(video).toHaveAttribute('preload', 'none');
  const source = video.locator('source[type="video/mp4"]');
  const poster = await video.getAttribute('poster');
  expect(poster).toMatch(/\.webp$/);
  expect((await request.get(poster)).ok()).toBeTruthy();
  expect((await request.get(await source.getAttribute('src'))).ok()).toBeTruthy();
});

test('renders travel and section maps with their controls and overlays', async ({ page, isMobile }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await openPage(page, '/travel/');
  await expect(page.getByRole('checkbox', { name: 'Flights' })).toBeVisible();
  await expect(page.getByRole('checkbox', { name: 'Places' })).toBeVisible();
  await expect(page.locator('#map')).toBeVisible();

  await openPage(page, sectionMap);
  await expect(page.locator('.journal-section-map')).toBeVisible();
  const map = page.locator('#map');
  await expect(map).toHaveAttribute('data-point-color', /.+/);
  const lightPoint = await map.getAttribute('data-point-color');
  await expect(map).toHaveAttribute('data-fitted-points', /^[1-9]\d*$/);
  const heading = page.getByRole('heading', { level: 1, name: 'France 2024' });
  const itinerary = page.getByRole('region', { name: 'Itinerary' });
  await expect(itinerary.getByRole('link', { name: 'Cherbourg' })).toBeVisible();
  const [titleBox, mapBox, itineraryBox] = await Promise.all(
    [heading, map, itinerary].map(element => element.boundingBox())
  );
  expect(titleBox.y + titleBox.height).toBeLessThanOrEqual(mapBox.y);
  if (isMobile) {
    expect(itineraryBox.y).toBeGreaterThanOrEqual(mapBox.y + mapBox.height);
  } else {
    expect(itineraryBox.x).toBeGreaterThanOrEqual(mapBox.x + mapBox.width);
    expect(itineraryBox.x + itineraryBox.width).toBeLessThanOrEqual(page.viewportSize().width + 1);
  }
  await page.getByRole('button', { name: 'Appearance: System' }).click();
  await page.getByRole('group', { name: 'Appearance' }).getByRole('button', { name: 'Dark' }).click();
  await expect(map).toHaveAttribute('data-point-color', /.+/);
  await expect(map).not.toHaveAttribute('data-point-color', lightPoint);

  await openPage(page, '/blog/2026/netherlands/');
  await expect(page.locator('#map')).toHaveAttribute('data-line-color', /.+/);
});

test('justifies a historical run of mixed orientations and keeps its lightbox order', async ({ page, isMobile }) => {
  await openPage(page, '/blog/2026/netherlands/');
  const rows = page.locator('.journal-section-story .journal-article-photos--row');
  const sizes = await rows.evaluateAll(items => items.map(item => item.children.length));
  expect(sizes).toContain(4);
  expect(sizes.every(size => size >= 2 && size <= 4)).toBeTruthy();
  const row = rows.filter({ has: page.locator('a[href$="/IMG_2043.jpeg"]') });
  const images = row.locator('img');
  await images.first().scrollIntoViewIfNeeded();
  const [landscape, portrait] = await images.evaluateAll(items => items.slice(1, 3).map(image => {
    const { y, width, height } = image.getBoundingClientRect();
    return { y, width, height, ratio: Number(image.getAttribute('width')) / Number(image.getAttribute('height')) };
  }));
  expect(landscape.ratio).toBeGreaterThan(1);
  expect(portrait.ratio).toBeLessThan(1);
  expect(landscape.width / landscape.height).toBeCloseTo(landscape.ratio);
  expect(portrait.width / portrait.height).toBeCloseTo(portrait.ratio);
  if (isMobile) {
    expect(portrait.y).toBeGreaterThan(landscape.y);
  } else {
    expect(Math.abs(portrait.height - landscape.height)).toBeLessThan(1);
    expect(Math.abs(portrait.y - landscape.y)).toBeLessThanOrEqual(2);
  }
  await row.locator('a').nth(1).click();
  await expect(page.locator('.gslide.current img')).toHaveAttribute('src', /IMG_2043\.jpeg$/);
  await page.keyboard.press('ArrowRight');
  await expect(page.locator('.gslide.current img')).toHaveAttribute('src', /IMG_2054\.jpeg$/);
});

test('loads projects and shows listings', async ({ page }) => {
  await openPage(page, '/projects/');
  await expect(page.locator('main.journal-projects h1')).toBeVisible();
  await expect(page.locator('.journal-project')).not.toHaveCount(0);

  await openPage(page, '/shows/');
  await expect(page.locator('main h1')).toBeVisible();
  await expect(page.locator('.journal-show')).not.toHaveCount(0);
});

test('filters recent entries and restores the full feed', async ({ page }) => {
  await openPage(page, '/');
  const filters = page.getByRole('group', { name: 'Filter recent journal entries' });
  const technology = filters.getByRole('button', { name: 'Technology' });
  await technology.click();
  await expect(technology).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('[data-journal-results] > li').first()).toBeVisible();
  await expect(page.locator('[data-journal-all]')).toBeHidden();
  await filters.getByRole('button', { name: 'All', exact: true }).click();
  await expect(page.locator('[data-journal-all]')).toBeVisible();
  await expect(page.locator('[data-journal-results]')).toBeHidden();
});

test('persists explicit theme choices and resumes following the system', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await openPage(page, '/');
  const trigger = page.getByRole('button', { name: /^Appearance:/ });
  const picker = page.getByRole('group', { name: 'Appearance' });
  await expect(trigger).toHaveAccessibleName('Appearance: System');
  await trigger.press('Enter');
  await expect(picker.getByRole('button', { name: 'System', pressed: true })).toBeVisible();
  await trigger.press('Escape');
  await expect(picker).toBeHidden();
  await trigger.click();
  await picker.getByRole('button', { name: 'Dark' }).click();
  await openPage(page, walk);
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  const line = page.locator('#map polyline');
  const map = page.locator('#map');
  await expect(line).toHaveAttribute('stroke', /.+/);
  await expect(map).toHaveAttribute('data-point-color', /.+/);
  const darkStroke = await line.getAttribute('stroke');
  const darkPoint = await map.getAttribute('data-point-color');
  await expect(page.locator('.journal-metadata')).toContainText('6.95 km');
  await expect(page.locator('#map')).toHaveAttribute('data-fitted-points', /^[1-9]\d+$/);
  await expect(page.locator('#map')).toHaveAttribute('data-route-padding', /^[1-9]\d*$/);
  await expect(trigger).toHaveAccessibleName('Appearance: Dark');
  await trigger.click();
  await picker.getByRole('button', { name: 'Light' }).click();
  await expect(line).toHaveAttribute('stroke', /.+/);
  await expect(line).not.toHaveAttribute('stroke', darkStroke);
  await expect(map).toHaveAttribute('data-point-color', /.+/);
  await expect(map).not.toHaveAttribute('data-point-color', darkPoint);
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.emulateMedia({ colorScheme: 'dark' });
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await trigger.click();
  await picker.getByRole('button', { name: 'System' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.reload();
  await expect(trigger).toHaveAccessibleName('Appearance: System');
  await page.emulateMedia({ colorScheme: 'light' });
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
});

test('finds an indexed article in Pagefind', async ({ page }) => {
  await openPage(page, '/');
  await page.locator('pagefind-modal-trigger').getByRole('button').click();
  await page.getByRole('searchbox', { name: 'Search this site' }).fill('GitOps Deployment of API Connect');
  const result = page.getByRole('list', { name: 'Search results' })
    .getByRole('link', { name: 'GitOps Deployment of API Connect' });
  await expect(result).toHaveAttribute('href', article);
});

test('archive fits tablet columns and links to a published tag', async ({ page, request }) => {
  await page.setViewportSize({ width: 601, height: 900 });
  await openPage(page, '/archive/');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(601);
  const archive = await page.locator('main.archive').boundingBox();
  const search = await page.locator('main.archive pagefind-modal-trigger button').boundingBox();
  expect(search.x + search.width).toBeLessThanOrEqual(archive.x + archive.width);
  const tag = await page.locator('.tags-list a').first().getAttribute('href');
  expect(tag).toMatch(/^\/tags\/[^/]+\/$/);
  expect((await request.get(tag)).ok()).toBeTruthy();
});

test('archive year bars preserve relative totals across columns', async ({ page }) => {
  await openPage(page, '/archive/');
  const years = page.locator('.years-list li');
  for (const width of [390, 601, 701, 844, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    const bars = await years.evaluateAll(rows => rows.map(row => {
      const bar = row.querySelector('.count');
      const rowBounds = row.getBoundingClientRect();
      const barBounds = bar.getBoundingClientRect();
      return {
        count: Number(bar.textContent),
        width: barBounds.width,
        fits: barBounds.right <= rowBounds.right,
      };
    }));
    const largest = bars.reduce((max, bar) => bar.count > max.count ? bar : max);
    expect(bars.every(bar => bar.fits)).toBe(true);
    expect(bars.filter(bar => bar.count < largest.count).every(bar => bar.width < largest.width)).toBe(true);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
  }
});

test('keeps the desktop birch inside the masthead gutter at 851px', { tag: '@presentation' }, async ({ page }) => {
  await page.setViewportSize({ width: 851, height: 900 });
  await openPage(page, '/');
  const logo = await page.locator('.journal-brand .logo').boundingBox();
  const artworkWidth = await page.evaluate(() => parseFloat(getComputedStyle(document.body, '::before').width));
  expect(artworkWidth).toBeLessThanOrEqual(logo.x);
});

test('keeps the selected entries visible and in order across widths', async ({ page, request }) => {
  await openPage(page, '/');
  const cards = page.locator('.featured-grid .featured-card');
  const links = cards.getByRole('link');
  const urls = await cards.locator('a').evaluateAll(nodes => nodes.map(a => a.pathname));
  // The published build is checked separately against params.silverBirch.featured.
  expect(new Set(urls).size).toBe(urls.length);
  for (const url of urls) expect((await request.get(url)).ok(), url).toBeTruthy();
  for (const width of [390, 600, 601, 850, 851, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await expect(cards).toHaveCount(urls.length);
    await expect(links).toHaveCount(urls.length);
    for (const [i, url] of urls.entries()) {
      await expect(links.nth(i)).toBeVisible();
      await expect(links.nth(i)).toHaveAttribute('href', url);
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width + 1);
  }
});

test('uses entry headings in historical archives and an article heading on the post', async ({ page }) => {
  await openPage(page, '/blog/2004/page/3/');
  const entries = page.locator('.journal-archive-month .post-list');
  await expect(entries.getByRole('heading', { level: 1 })).toHaveCount(0);

  const title = entries.getByRole('link', { name: 'Escuelita and Icons of Uruguay' });
  await expect(title.getByRole('heading', { level: 3 })).toHaveText('Escuelita and Icons of Uruguay');
  await title.click();
  await expect(page.locator('.journal-article-header').getByRole('heading', { level: 1 }))
    .toHaveText('Escuelita and Icons of Uruguay');
});

test('restores the personal welcome and site exploration links', async ({ page }) => {
  await openPage(page, '/');
  await expect(page.locator('main.landing .bio')).toBeVisible();
  const footer = page.locator('body > footer.journal-site-footer');
  await expect(footer.getByRole('link', { name: 'Blogroll' })).toHaveAttribute('href', '/blogroll/');
  await expect(footer.getByRole('link', { name: 'Reading journal' })).toHaveAttribute('href', '/reading/');
});

test('welcome signature and mobile footer alignment', { tag: '@presentation' }, async ({ page }) => {
  await openPage(page, '/');
  const signature = await page.locator('main.landing .bio').evaluate(el => {
    const style = getComputedStyle(el, '::after');
    return { display: style.display, mask: style.maskImage, color: style.backgroundColor };
  });
  expect(signature.display).toBe('block');
  expect(signature.mask).toContain('signature.svg');
  expect(signature.color).not.toBe('rgba(0, 0, 0, 0)');
  const footer = page.locator('body > footer.journal-site-footer');
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(footer).toHaveCSS('margin-left', '0px');
});

test('desktop birch uses full-height trunk artwork rather than a mobile twig', { tag: '@presentation' }, async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await openPage(page, '/');
  const artwork = await page.evaluate(async () => {
    const style = getComputedStyle(document.body, '::before');
    const url = style.backgroundImage.match(/url\(["']?(.*?)["']?\)/)?.[1];
    if (!url) throw new Error('Desktop birch background missing');
    const img = new Image();
    img.src = url;
    await img.decode();
    return { width: img.naturalWidth, height: img.naturalHeight };
  });
  expect(artwork.height).toBeGreaterThan(artwork.width * 2);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => getComputedStyle(document.body, '::before').content)).toBe('none');
});

test('loads each seasonal mobile twig in daylight and dusk', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const branches = [
    [0, 'winter', 'twig-winter-ink'],
    [3, 'spring', 'twig-spring-ink'],
    [6, 'summer', 'twig-summer'],
    [9, 'autumn', 'twig-autumn'],
  ];
  for (const [month, season, asset] of branches) {
    await page.clock.setFixedTime(new Date(2026, month, 15, 12));
    await openPage(page, '/');
    await expect(page.locator('html')).toHaveAttribute('data-season', season);
    for (const scheme of ['light', 'dark']) {
      await page.emulateMedia({ colorScheme: scheme });
      await expect(page.locator('html')).toHaveAttribute('data-theme', scheme);
      const url = await page.locator('.journal-brand').evaluate(async brand => {
        const style = getComputedStyle(brand, '::before');
        const url = style.backgroundImage.match(/url\(["']?(.*?)["']?\)/)?.[1];
        const twig = new Image();
        twig.src = url;
        await twig.decode();
        return twig.src;
      });
      expect(url).toContain(`/${asset}.`);
    }
  }
});

test('photo styling and typography', { tag: '@presentation' }, async ({ page }) => {
  await openPage(page, '/photos/');
  const list = page.locator('.photo-list');
  await expect(list.locator('img').first()).toHaveCSS('border-radius', '2px');
  await expect(list.locator('h2').first()).toHaveCSS('font-weight', '400');
  await expect(list.locator('h2').first()).toHaveCSS('font-family', /, serif$/);
  await expect(list.locator('time').first()).toHaveCSS('font-family', /^system-ui, sans-serif$/);
  await openPage(page, galleries[0]);
  const figure = page.locator('.photo-image-wrapper').first();
  await expect(figure.locator('img')).toHaveCSS('border-radius', '2px');
  await expect(figure.locator('figcaption .journal-photo-meta')).toHaveCSS('font-family', /^system-ui, sans-serif$/);
});

test('featured images keep a consistent 3:2 frame', { tag: '@presentation' }, async ({ page }) => {
  await openPage(page, '/');
  for (const width of [390, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    const frames = await page.locator('.featured-grid .journal-feature-image').evaluateAll(elements => elements.map(el => {
      const { width, height } = el.getBoundingClientRect();
      return { width, height };
    }));

    for (const frame of frames) {
      expect(Math.abs(frame.width / frame.height - 1.5)).toBeLessThan(0.02);
      expect(Math.abs(frame.height - frames[0].height)).toBeLessThan(1);
    }
  }
});

test('footer headings remain legible in both themes', async ({ page }) => {
  for (const scheme of ['light', 'dark']) {
    await page.emulateMedia({ colorScheme: scheme });
    await openPage(page, '/');
    const headings = page.locator('body > footer :is(.journal-footer-welcome,.journal-footer-links h2)');
    await expect(headings.first()).toBeVisible();
    for (const heading of await headings.all()) {
      await expect(heading).toBeVisible();
      const contrast = await heading.evaluate(el => {
        // Composite the computed text and background colours onto a single pixel.
        const ctx = document.createElement('canvas').getContext('2d');
        function paint(colour) {
          ctx.fillStyle = colour;
          ctx.fillRect(0, 0, 1, 1);
        }
        function luminance() {
          const [r, g, b] = Array.from(ctx.getImageData(0, 0, 1, 1).data, byte => {
            const c = byte / 255;
            return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
          });
          return 0.2126 * r + 0.7152 * g + 0.0722 * b;
        }
        const backgrounds = [];
        for (let node = el; node; node = node.parentElement) {
          backgrounds.unshift(getComputedStyle(node).backgroundColor);
        }
        paint('white');
        backgrounds.forEach(paint);
        const bg = luminance();
        paint(getComputedStyle(el).color);
        const fg = luminance();
        return (Math.max(bg, fg) + 0.05) / (Math.min(bg, fg) + 0.05);
      });
      expect(contrast, scheme).toBeGreaterThanOrEqual(4.5);
    }
  }
});

test('reading notes retain original prose and use the journal reading treatment', async ({ page }) => {
  await openPage(page, '/');
  await page.getByRole('group', { name: 'Filter recent journal entries' }).getByRole('button', { name: 'Reading', exact: true }).click();
  const note = page.locator('[data-journal-results] .journal-reading').first();
  await expect(note).toBeVisible();
  await expect(note.getByRole('link', { name: 'Reading', exact: true })).toHaveAttribute('href', '/reading/');
  await expect(note.locator('.e-content')).toHaveText(/\S/);
  await expect(note.locator('.e-content').getByRole('link').first()).toBeVisible();
});

test('article heading scale and footer alignment remain restrained', { tag: '@presentation' }, async ({ page }) => {
  for (const width of [390, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await openPage(page, '/blog/2026/gitops-deployment-of-api-connect/');
    const title = page.locator('.journal-article-header h1');
    const sizes = await title.evaluate(el => ({ heading: parseFloat(getComputedStyle(el).fontSize), rem: parseFloat(getComputedStyle(document.documentElement).fontSize) }));
    expect(sizes.heading / sizes.rem).toBeLessThanOrEqual(2.16);
    const footer = page.locator('body > footer.journal-site-footer');
    const alignment = await footer.evaluate(el => {
      const heading = el.querySelector('.journal-footer-welcome').getBoundingClientRect();
      const firstSection = el.querySelector('.journal-footer-links section').getBoundingClientRect();
      return { heading: heading.x, section: firstSection.x, edge: el.getBoundingClientRect().x };
    });
    expect(Math.abs(alignment.heading - alignment.section)).toBeLessThan(1);
    expect(alignment.heading - alignment.edge).toBeGreaterThan(10);
  }
});

test('woodland identity is permanent and does not depend on prototype parameters', { tag: '@presentation' }, async ({ page }) => {
  await openPage(page, '/?birch-identity=baseline&birch-green=forest');
  await expect(page.locator('body > footer.journal-site-footer')).toHaveCSS('background-color', 'rgb(36, 84, 62)');
  expect(await page.evaluate(() => document.documentElement.hasAttribute('data-birch-identity'))).toBe(false);
});

test('standalone pages have a single primary heading and keyboard skip target', async ({ page }) => {
  for (const route of ['/about/', '/contact/', '/colophon/', '/blogroll/', '/archive/', '/page/2/']) {
    await openPage(page, route);
    await expect(page.locator('main')).toHaveCount(1);
    await expect(page.locator('main h1')).toHaveCount(1);
    await expect(page.locator('#main-content')).toHaveAttribute('tabindex', '-1');
    const skip = page.getByRole('link', { name: 'Skip to content', exact: true });
    await skip.focus();
    await expect(skip).toBeFocused();
    await skip.press('Enter');
    await expect(page.locator('#main-content')).toBeFocused();
  }
  await openPage(page, '/contact/');
  await expect(page.locator('main h1')).toHaveText('Let’s talk about APIs');
  await expect(page.locator('.contact-message')).toBeVisible();
});

test('historical listings expose named pagination and entry headings', async ({ page }) => {
  await openPage(page, '/blog/2004/page/3/');
  await expect(page.locator('main h1')).toHaveCount(1);
  await expect(page.locator('.journal-archive-month').getByRole('heading', { level: 2 }).first()).toBeVisible();
  await expect(page.locator('.journal-archive-month').getByRole('heading', { level: 3 }).first()).toBeVisible();
  await expect(page.getByRole('navigation', { name: 'Pagination', exact: true })).toHaveCount(1);
  await expect(page.getByRole('link', { name: 'Previous page', exact: true })).toHaveAttribute('rel', 'prev');
});

test('show metadata is not a heading and review structured data parses', async ({ page }) => {
  await openPage(page, '/shows/');
  const href = await page.locator('.journal-show-link').first().getAttribute('href');
  await openPage(page, href);
  await expect(page.locator('main h1')).toHaveCount(1);
  await expect(page.locator('.show-meta')).toBeVisible();
  await expect(page.locator('main header h5')).toHaveCount(0);
  for (const script of await page.locator('script[type="application/ld+json"]').all()) {
    expect(JSON.parse(await script.textContent())['@context']).toBe('https://schema.org');
  }
});

test('concert photographs respond to the viewport and open the original in the lightbox', async ({ page }) => {
  await openPage(page, '/shows/passenger-live-at-hove-park/');
  await expect(page.locator('.journal-article-header .show-meta')).toContainText('Concert');
  const gallery = page.getByRole('region', { name: 'Photographs' });
  const first = gallery.getByRole('link', { name: /^Open photo:/ }).first();
  const second = gallery.getByRole('link', { name: /^Open photo:/ }).nth(1);
  await expect(first).toBeVisible();
  const firstBox = await first.boundingBox();
  const secondBox = await second.boundingBox();
  if (page.viewportSize().width <= 600) {
    expect(secondBox.y).toBeGreaterThan(firstBox.y);
    expect(secondBox.x).toBeCloseTo(firstBox.x);
  } else {
    expect(secondBox.y).toBeCloseTo(firstBox.y);
    expect(secondBox.x).toBeGreaterThan(firstBox.x);
  }
  const original = await first.evaluate(anchor => anchor.href);
  await first.focus();
  await page.keyboard.press('Enter');
  await expect(page.locator('.glightbox-container .gslide.current img')).toHaveAttribute('src', original);
  await page.keyboard.press('Escape');
  await expect(page.locator('#glightbox-body')).toBeHidden();
});

test('historical theatre inline photographs are still visible with hideImages set', async ({ page }) => {
  await openPage(page, '/shows/strictly-come-dancing-live-tour/');
  await expect(page.locator('.journal-article-header .show-meta')).toContainText('Theatre');
  await expect(page.locator('.e-content .journal-inline-photo').first()).toBeVisible();
  await expect(page.getByRole('region', { name: 'Photographs' })).toHaveCount(0);
});

for (const [name, route] of [
  ['about', '/about/'], ['contact', '/contact/'], ['colophon', '/colophon/'],
  ['blogroll', '/blogroll/'], ['archive', '/archive/'], ['projects', '/projects/'],
  ['photos', '/photos/'], ['gallery', galleries[0]], ['shows', '/shows/'],
  ['travel', '/travel/'], ['historical', '/blog/2004/page/3/'],
  ['reading', '/reading/'], ['reading-2026', '/reading/2026/'], ['article-ending', article]
]) {
  for (const scheme of ['light', 'dark']) {
    test(`${name} full review ${scheme} @visual`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
      await openPage(page, route);
      await expect(page.locator('html')).toHaveAttribute('data-theme', scheme);
      if (name === 'article-ending') await page.locator('body > footer').scrollIntoViewIfNeeded();
      await page.evaluate(() => document.fonts.ready);
      await expect(page).toHaveScreenshot(`${name}-review-${scheme}.png`, { animations: 'disabled', timeout: 15000, fullPage: name !== 'article-ending' });
    });
  }
}

for (const scheme of ['light','dark']) {
  test(`contact tablet ${scheme} @visual`, async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'Tablet capture only once');
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
    await openPage(page, '/contact/');
    await expect(page.locator('#contact-title')).toBeVisible();
    await page.evaluate(() => document.fonts.ready);
    await expect(page).toHaveScreenshot(`contact-tablet-${scheme}.png`, { animations: 'disabled', fullPage: true, timeout: 15000 });
  });
}

test('birch covers the desktop viewport and dusk footer uses its own woodland tone', { tag: '@presentation' }, async ({ page }) => {
  for (const [width, height] of [[601,1200],[768,650],[850,900],[851,900],[1024,1200],[1440,1000],[1600,720],[1800,1100]]) {
    await page.setViewportSize({ width, height });
    await openPage(page, '/about/');
    const coverage = await page.evaluate(async () => {
      const style = getComputedStyle(document.body, '::before');
      const image = new Image();
      const url = style.backgroundImage.match(/url\(["']?(.*?)["']?\)/)?.[1];
      if (!url) throw new Error('Desktop birch background missing');
      image.src = url;
      await image.decode();
      const footer = document.querySelector('body > footer.journal-site-footer');
      const imageWidth = parseFloat(style.backgroundSize);
      const imageLeft = parseFloat(style.backgroundPositionX);
      return {
        height: imageWidth * image.naturalHeight / image.naturalWidth / innerHeight,
        // The footer meets the trunk 38% across the artwork, including its transparent margin.
        trunkEdge: imageLeft + 0.38 * imageWidth,
        footerLeft: footer.getBoundingClientRect().left,
      };
    });
    expect(coverage.height).toBeGreaterThanOrEqual(1.04);
    expect(coverage.footerLeft).toBeCloseTo(coverage.trunkEdge, 1);
    for (const [scheme, colour] of [['light','rgb(36, 84, 62)'],['dark','rgb(27, 56, 43)']]) {
      await page.emulateMedia({ colorScheme: scheme });
      await expect(page.locator('body > footer.journal-site-footer')).toHaveCSS('background-color', colour);
    }
  }
});

test('reading journal links years and shows excerpts and accessible ratings', async ({ page }) => {
  await openPage(page, '/reading/');
  const years = page.getByRole('navigation', { name: 'Reading archive by year' });
  const yearPaths = await years.getByRole('link').evaluateAll(links => links.map(link => link.pathname));
  const establishedYears = Array.from({ length: 13 }, (_, index) => `/reading/${2014 + index}/`);
  expect(yearPaths).toEqual(expect.arrayContaining(establishedYears));
  expect(new Set(yearPaths).size).toBe(yearPaths.length);
  await expect(years.getByRole('link', { name: '2014' })).toHaveAttribute('href', '/reading/2014/');
  const recent = page.getByRole('region', { name: 'Recent reading' });
  await expect(recent.getByRole('heading', { level: 3 }).first()).toBeVisible();
  for (const rating of await recent.locator('.reading-rating').all()) {
    await expect(rating).toHaveRole('img');
    const stars = (await rating.innerText()).split('★').length - 1;
    expect(stars).toBeGreaterThan(0);
    await expect(rating).toHaveAccessibleName(`${stars} out of 5 stars`);
  }
  await expect(page.locator('main a[href^="/microblog/"]')).toHaveCount(0);
  await years.getByRole('link', { name: '2026' }).click();
  await expect(years.getByRole('link', { name: '2026' })).toHaveAttribute('aria-current', 'page');
  await expect(page.getByRole('heading', { name: 'The Sixth Factor', exact: true })).toHaveCount(0);
  const faction = page.locator('[id="2026-the-sixth-faction"]');
  await expect(faction.locator('[id="2026-the-sixth-factor"]')).toHaveCount(1);
  await expect(faction.getByRole('img', { name: '5 out of 5 stars' })).toBeVisible();
  await expect(page.locator('[id="2026-talon"]')).toContainText('Reread');
  await expect(page.locator('[id="2026-wool"]')).not.toContainText('Reread');
  await years.getByRole('link', { name: '2022' }).click();
  await expect(page.locator('[id="2022-blue-fall"]')).toContainText('Reread');
  await years.getByRole('link', { name: '2026' }).click();
  await expect(page.locator('[id="2026-the-raven-scholar"]')).toContainText('Antonia Hodgson');
  await expect(page.locator('[id="2026-the-raven-scholar"]').getByRole('img')).toHaveCount(0);
  await expect(page.locator('[id="2026-wool"] .reading-excerpt')).toHaveText(/\S/);
  await expect(page.locator('main a[href^="/microblog/"]')).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'View Markdown', exact: true })).toHaveAttribute('href', '/reading/2026/index.md');
  await years.getByRole('link', { name: '2014' }).click();
  await expect(page.locator('[id="2014-the-braque-connection"]')).toContainText('Estelle Ryan');
  await expect(page.locator('main')).not.toContainText('Recent reading');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize().width);
});

for (const [label, scheme] of [['daylight', 'light'], ['dusk', 'dark']]) {
  test(`journal discovery and historical archives in ${label}`, async ({ page, request }, info) => {
    await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
    await openPage(page, '/stream/');
    await expect(page.locator('html')).toHaveAttribute('data-theme', scheme);
    await expect(page.getByRole('heading', { name: 'Journal', exact: true })).toBeVisible();
    const collections = page.getByRole('navigation', { name: 'Journal collections' });
    for (const link of await collections.getByRole('link').all()) {
      expect((await request.get(await link.getAttribute('href'))).ok()).toBeTruthy();
    }
    const technology = page.getByRole('button', { name: 'Technology', exact: true });
    await technology.click();
    await expect(technology).toHaveAttribute('aria-pressed', 'true');
    await expect(page.locator('[data-journal-results] > li').first()).toBeVisible();
    await page.getByRole('button', { name: 'All', exact: true }).click();
    await expect(page.locator('[data-journal-all] > ul > li').first()).toBeVisible();

    await openPage(page, '/archive/');
    await expect(page.locator('main.archive pagefind-modal-trigger button')).toBeVisible();
    await expect(page.locator('.tags-list').getByRole('link', { name: 'API Connect', exact: true }))
      .toHaveAttribute('href', '/tags/apiconnect/');
    const yearCount = page.locator('.years-list li').filter({ has: page.getByRole('link', { name: '2004', exact: true }) }).locator('.count');
    await expect(yearCount).toHaveText(/^[1-9]\d*$/);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(info.project.use.viewport.width);

    for (const [year, suffix] of [['2003', ''], ['2004', ''], ['2004', 'page/2/'], ['2025', ''], ['2026', '']]) {
      await openPage(page, `/blog/${year}/${suffix}`);
      const archive = page.locator('main.journal-period-archive');
      await expect(archive.getByRole('heading', { name: year, level: 1 })).toBeVisible();
      const months = archive.locator('.journal-archive-month');
      for (const month of await months.all()) {
        const heading = await month.getByRole('heading', { level: 2 }).textContent();
        expect(heading).toMatch(new RegExp(`^[A-Z][a-z]+ ${year}$`));
        const dates = await month.locator('.post-date').evaluateAll(nodes => nodes.map(node => node.getAttribute('content')));
        expect(dates.length).toBeGreaterThan(0);
        for (const date of dates) {
          const period = new Date(date).toLocaleDateString('en-GB', { month: 'long', year: 'numeric', timeZone: 'UTC' });
          expect(period).toBe(heading);
        }
      }
      const dates = await archive.locator('.post-date').evaluateAll(nodes => nodes.map(node => node.getAttribute('content')));
      expect(dates.length).toBeGreaterThan(0);
      expect(dates).toEqual([...dates].sort().reverse());
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(info.project.use.viewport.width);
    }
  });
}

test('tag labels agree across taxonomy headings, metadata and article links', async ({ page }) => {
  for (const [slug, name] of [['apiconnect', 'API Connect'], ['aws', 'AWS'], ['javascript', 'JavaScript']]) {
    await openPage(page, `/tags/${slug}/`);
    await expect(page).toHaveTitle(name);
    await expect(page.getByRole('heading', { name, exact: true, level: 1 })).toBeVisible();
    await expect(page.locator('meta[property="og:title"]')).toHaveAttribute('content', name);
    await expect(page.locator('main .post-list > li').first()).toBeVisible();
  }
  await openPage(page, article);
  await expect(page.locator('.journal-tags').getByRole('link', { name: 'API Connect', exact: true }))
    .toHaveAttribute('href', '/tags/apiconnect/');
});

for (const scheme of ['light', 'dark']) {
  test(`article endings across content types in ${scheme}`, async ({ page, request }, info) => {
    await page.emulateMedia({ colorScheme: scheme });
    for (const [route, destination, markdown] of [
      [article, '/stream/', true],
      [walk, '/travel/', true],
      [sectionMap, '/travel/', false],
      ['/shows/strictly-come-dancing-live-tour/', '/shows/', true],
      [galleries[0], '/photos/', true],
    ]) {
      await openPage(page, route);
      await expect(page.locator('html')).toHaveAttribute('data-theme', scheme);
      const ending = page.locator('.journal-article-footer');
      await expect(ending.locator('.journal-endmark')).toBeVisible();
      const back = page.getByRole('navigation', { name: 'Article navigation' })
        .getByRole('link', { name: /^Back to / });
      await expect(back).toHaveAttribute('href', destination);
      const view = ending.getByRole('link', { name: 'View Markdown' });
      await expect(view).toHaveCount(markdown ? 1 : 0);
      if (markdown) {
        expect((await request.get(await view.getAttribute('href'))).ok()).toBeTruthy();
      }
      const rightEdge = await ending.evaluate(footer => footer.getBoundingClientRect().right);
      expect(rightEdge).toBeLessThanOrEqual(info.project.use.viewport.width);
    }
  });
}

test('omits Connections when none are configured', async ({ page }) => {
  test.skip(Boolean(process.env.BIRCH_TEST_URL), 'Requires the fixture content mount');
  await openPage(page, '/test-no-connections/');
  await expect(page.locator('.journal-article-footer')).toBeVisible();
  await expect(page.locator('.journal-connections')).toHaveCount(0);
});

test('renders curated Connections in editorial order with stream rows and no duplicate onward link', async ({ page, context, request, isMobile }) => {
  test.skip(Boolean(process.env.BIRCH_TEST_URL), 'Requires the fixture content mount');
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await openPage(page, '/test-connections/');
  const connections = page.getByRole('region', { name: 'Connections' });
  const rows = connections.locator('.journal-connection-list > li');
  await expect(rows).toHaveCount(3);
  await expect(rows.nth(0).locator('.journal-show-link')).toHaveAttribute('href', '/shows/strictly-come-dancing-live-tour/');
  await expect(rows.nth(0).locator('.journal-connection-note')).toHaveText('An editorial note about the performance.');
  await expect(rows.nth(1).locator('.journal-photo-note img')).toBeVisible();
  await expect(rows.nth(1).locator('.journal-connection-note')).toHaveCount(0);
  await expect(rows.nth(2).getByRole('link', { name: 'Gilbert White walk, Selborne' })).toHaveAttribute('href', /\/blog\/2025\/selborne\/$/);
  if (isMobile) {
    for (const row of await rows.all()) {
      const date = await row.locator('.post-date').boundingBox();
      const content = await row.locator('.post').boundingBox();
      expect(date.y + date.height).toBeLessThanOrEqual(content.y);
    }
  }
  await expect(page.getByRole('group', { name: 'Tags' })).toHaveCount(0);
  await expect(page.getByRole('navigation', { name: 'Article navigation' }).getByRole('link')).toHaveCount(1);

  const view = page.getByRole('link', { name: 'View Markdown' });
  const markdown = await request.get(await view.getAttribute('href'));
  await view.focus();
  await page.keyboard.press('Tab');
  const copy = page.getByRole('button', { name: 'Copy Markdown' });
  await expect(copy).toBeFocused();
  await expect(copy).not.toHaveCSS('outline-style', /^(none|hidden)$/);
  await page.keyboard.press('Enter');
  await expect(page.getByRole('status').filter({ hasText: 'Markdown copied to clipboard.' })).toBeAttached();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(await markdown.text());

  await openPage(page, '/test-connections-heading/');
  await expect(page.getByRole('region', { name: 'From the notebook' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'View Markdown' })).toHaveCount(0);
  const nav = page.getByRole('navigation', { name: 'Article navigation' });
  await expect(nav.getByRole('link', { name: 'Stockholm' })).toHaveAttribute('href', '/photos/2026-02-12-stockholm/');
});
