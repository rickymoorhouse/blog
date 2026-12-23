const { test, expect } = require('@playwright/test');

test.beforeEach(async ({ page, baseURL }) => {
  const origin = new URL(baseURL).origin;
  await page.route(url => url.origin !== origin, route => route.abort());
});

const allanKingWay = [
  '/blog/2019/allan-king-way-part-1-kings-worthy-to-ovington/',
  '/blog/2019/allankingway-part2/',
];

const queries = [
  // Other posts can mention the route. Keep both walks near the top.
  ['Allan King Way', allanKingWay, 5],
  ['"allan KING way"', allanKingWay, 5],
  ['Gilbert White walk', ['/blog/2025/selborne/'], 1],
  ['As You Like It', ['/shows/2023-08-asyoulikeit/', '/shows/2026-10-as-you-like-it/'], 2],
  ['API Connect', ['/blog/2026/api-connect-is-saas-right-for-you/'], 10],
  ['Netherlands 2026', ['/blog/2026/netherlands/'], 1],
  ['Sunrise on the Reaping', ['/microblog/2026-12-05-sunrise-on-the-reaping/', '/reading/2026/'], 3],
  ['Waterfalls and Faith', ['/blog/2004/waterfalls-and-faith/'], 1],
  ['Google SafeSearch', ['/blog/2005/google-safesearch/'], 1],
  ['Butternut Squash Risotto', ['/blog/2006/butternut-squash-risotto/'], 1],
];

test('known articles are discoverable regardless of order', { tag: '@published-search' }, async ({ page }) => {
  await page.goto('/');
  await page.locator('pagefind-modal-trigger').getByRole('button').click();
  const input = page.getByRole('searchbox', { name: 'Search this site' });
  for (const [query, path] of [
    ['Gilbert White walk', '/blog/2025/selborne/'],
    ['Butternut Squash Risotto', '/blog/2006/butternut-squash-risotto/'],
  ]) {
    await input.fill(query);
    const item = page.getByRole('list', { name: 'Search results' }).getByRole('listitem')
      .filter({ has: page.locator(`a[href="${path}"]`) });
    await expect(item).toBeVisible();
    await expect(item.locator('mark').first()).toBeVisible();
    if (path.includes('selborne')) {
      await expect(item.locator('.journal-search-meta')).toContainText(/Walk · \d+ \w+ 2025/);
    }
  }
});

for (const [query, expected, limit] of queries) {
  test(`ranks published results for ${query}`, { tag: '@ranking' }, async ({ page }) => {
    await page.goto('/');
    await page.locator('pagefind-modal-trigger').getByRole('button').click();
    await page.getByRole('searchbox', { name: 'Search this site' }).fill(query);
    const results = page.getByRole('list', { name: 'Search results' }).getByRole('link');
    for (const url of expected) {
      await expect.poll(async () => (await results.evaluateAll(links =>
        links.map(link => link.getAttribute('href'))
      )).slice(0, limit)).toContain(url);
    }
    if (query === 'API Connect') {
      await expect(results.first()).toContainText(/API Connect/i);
    }
  });
}

test('search provides keyboard navigation and empty feedback', { tag: '@published-search' }, async ({ page }) => {
  await page.goto('/');
  const trigger = page.locator('pagefind-modal-trigger').getByRole('button');
  await trigger.focus();
  await page.keyboard.press('Enter');
  const input = page.getByRole('searchbox', { name: 'Search this site' });
  await expect(input).toBeFocused();
  await input.fill('"xqzjvprk"');
  await expect(page.locator('pagefind-summary')).toContainText('No results');
  await expect(page.getByText('Try fewer words or a name from the title.')).toBeVisible();
  await input.fill('Gilbert White walk');
  const result = page.getByRole('list', { name: 'Search results' }).getByRole('link').first();
  await expect(result).toBeVisible();
  const dialog = page.getByRole('dialog');
  const bounds = await dialog.boundingBox();
  expect(bounds.x).toBeGreaterThanOrEqual(0);
  expect(bounds.x + bounds.width).toBeLessThanOrEqual(page.viewportSize().width + 1);
  expect(await dialog.evaluate(element => element.scrollWidth)).toBeLessThanOrEqual(Math.ceil(bounds.width));
  await input.press('ArrowDown');
  await expect(result).toBeFocused();
  await result.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(trigger).toHaveAttribute('aria-expanded', 'false');
  await expect(trigger).toBeFocused();
});

test('opens the first search result with the keyboard', { tag: '@published-search' }, async ({ page }) => {
  await page.goto('/');
  await page.locator('pagefind-modal-trigger').getByRole('button').press('Enter');
  const input = page.getByRole('searchbox', { name: 'Search this site' });
  const result = page.getByRole('list', { name: 'Search results' }).getByRole('link').first();
  await input.fill('Gilbert White walk');
  await expect(result).toHaveAttribute('href', /^\//);
  const destination = await result.evaluate(link => link.href);
  await input.press('ArrowDown');
  await expect(result).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(destination);
});

test('clicking the second result opens its own page', { tag: '@published-search' }, async ({ page }) => {
  await page.goto('/');
  await page.locator('pagefind-modal-trigger').getByRole('button').click();
  await page.getByRole('searchbox', { name: 'Search this site' }).fill('raspberry pi');
  const results = page.getByRole('list', { name: 'Search results' });
  const links = results.getByRole('link');
  await expect(links.nth(1)).toBeVisible();
  const first = await links.first().getAttribute('href');
  const second = links.nth(1);
  const destination = await second.evaluate(link => link.href);
  expect(await second.getAttribute('href')).not.toBe(first);
  await second.click();
  await expect(page).toHaveURL(destination);
  await expect(page.locator('main h1').first()).toBeVisible();
});
