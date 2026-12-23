const { test, expect } = require('@playwright/test');

const routes = [
  '/photos/',
  '/photos/2026-10-10-beacon-hill/',
  '/photos/2026-02-12-stockholm/',
];

// CSS columns can balance four similar photographs into two occupied columns
// even when the stylesheet allows three. Inspect the actual placement first.
async function checkLayout(list, width, expectedColumns, controlled = false) {
  await expect(async () => {
    const { left, right, items } = await list.evaluate(element => {
      const box = element.getBoundingClientRect();
      const items = Array.from(element.children, item => {
        const image = item.querySelector('img').getBoundingClientRect();
        return { x: image.left, end: image.right, y: image.top - box.top,
          bottom: item.getBoundingClientRect().bottom - box.top };
      });
      return { left: box.left, right: box.right, items };
    });
    const tolerance = 2;
    expect(items.length).toBeGreaterThan(0);
    expect(left).toBeGreaterThanOrEqual(-tolerance);
    expect(right).toBeLessThanOrEqual(width + tolerance);
    const columns = [];
    for (const item of items) {
      expect(item.x).toBeGreaterThanOrEqual(left - tolerance);
      expect(item.end).toBeLessThanOrEqual(right + tolerance);
      expect(item.end).toBeGreaterThan(item.x);
      expect(item.bottom).toBeGreaterThan(item.y);
      const column = columns.find(c => Math.abs(c.x - item.x) <= tolerance);
      if (column) {
        expect(item.y).toBeGreaterThanOrEqual(column.bottom - tolerance);
        column.bottom = item.bottom;
        column.end = Math.max(column.end, item.end);
      } else {
        expect(Math.abs(item.y)).toBeLessThanOrEqual(tolerance);
        columns.push(item);
      }
    }
    columns.sort((a, b) => a.x - b.x);
    for (let i = 1; i < columns.length; i++) {
      expect(columns[i].x).toBeGreaterThanOrEqual(columns[i - 1].end - tolerance);
    }
    if (controlled || expectedColumns === 1) expect(columns).toHaveLength(expectedColumns);
    else if (items.length >= expectedColumns) expect(columns.length).toBeGreaterThan(1);
  }).toPass({ timeout: 4000 });
}

for (const [width, columns] of [[390, 1], [700, 2], [1024, 3], [1440, 3]]) {
  test(`photo columns align without overlap at ${width}px`, async ({ page, baseURL }) => {
    await page.setViewportSize({ width, height: 1000 });
    await page.route(url => url.origin !== new URL(baseURL).origin, route => route.abort());
    for (const route of routes) {
      await test.step(route, async () => {
        const response = await page.goto(route);
        expect(response?.ok()).toBeTruthy();
        await page.evaluate(() => document.fonts.ready);
        const list = page.locator('.photo-list');
        await checkLayout(list, width, columns);
        // Twelve identical entries divide evenly across every breakpoint.
        await list.evaluate(element => {
          const entry = element.firstElementChild;
          element.replaceChildren(...Array.from({ length: 12 }, () => entry.cloneNode(true)));
        });
        await checkLayout(list, width, columns, true);
      });
    }
  });
}
