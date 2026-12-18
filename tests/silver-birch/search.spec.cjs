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

for (const [query, expected, limit] of queries) {
  test(`ranks published results for ${query}`, { tag: '@published-search' }, async ({ page }) => {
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

test('search provides keyboard navigation, readable metadata and empty feedback', { tag: '@published-search' }, async ({ page }) => {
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
  const item = page.getByRole('list', { name: 'Search results' }).getByRole('listitem').first();
  const result = item.getByRole('link');
  await expect(item.locator('.journal-search-meta')).toContainText(/Walk · \d+ \w+ 2025/);
  await expect(item.locator('mark').first()).toBeVisible();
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
  await expect(result).toHaveAttribute('href', '/blog/2025/selborne/');
  await input.press('ArrowDown');
  await expect(result).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/blog\/2025\/selborne\/$/);
});

test('clicking Traffic Pi opens its own page among multiple results', { tag: '@published-search' }, async ({ page }) => {
  await page.goto('/');
  await page.locator('pagefind-modal-trigger').getByRole('button').click();
  await page.getByRole('searchbox', { name: 'Search this site' }).fill('raspberry pi');
  const results = page.getByRole('list', { name: 'Search results' });
  await expect(results.getByRole('link', { name: 'Status Light', exact: true })).toBeVisible();
  await results.getByRole('link', { name: 'Traffic Pi', exact: true }).click();
  await expect(page).toHaveURL(/\/blog\/2014\/traffic-pi\/$/);
  await expect(page.getByRole('heading', { name: 'Traffic Pi', exact: true })).toBeVisible();
});
