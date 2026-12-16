const { test, expect } = require('@playwright/test');

const routes = [
  '/photos/',
  '/photos/2026-10-10-beacon-hill/',
  '/photos/2026-02-12-stockholm/',
];

for (const [width, columns] of [[390, 1], [700, 2], [1024, 3], [1440, 3]]) {
  test(`starts all photo columns at the same height at ${width}px`, async ({ page, baseURL }) => {
    await page.setViewportSize({ width, height: 1000 });
    await page.route(url => url.origin !== new URL(baseURL).origin, route => route.abort());
    for (const route of routes) {
      const response = await page.goto(route);
      expect(response?.ok(), route).toBeTruthy();
      await page.evaluate(() => document.fonts.ready);

      const starts = await page.locator('.photo-list').evaluate(list => {
        const top = list.getBoundingClientRect().top;
        const columns = new Map();
        for (const image of list.querySelectorAll('img')) {
          const { x, y } = image.getBoundingClientRect();
          columns.set(x, Math.min(y - top, columns.get(x) ?? Infinity));
        }
        return [...columns.values()];
      });

      expect(starts, route).toHaveLength(columns);
      for (const offset of starts) expect(Math.abs(offset), route).toBeLessThan(1);
    }
  });
}
