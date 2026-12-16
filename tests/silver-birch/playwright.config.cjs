const path = require('node:path');
const { defineConfig } = require('@playwright/test');

const root = path.resolve(__dirname, '../..');
const port = process.env.BIRCH_PORT || '1314';
const baseURL = process.env.BIRCH_TEST_URL || `http://localhost:${port}`;

module.exports = defineConfig({
  testDir: __dirname,
  snapshotPathTemplate: path.join(root, '.preview/birch-snapshots/{projectName}/{arg}{ext}'),
  updateSnapshots: 'none',
  workers: 2,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: { baseURL, trace: 'retain-on-failure', timezoneId: 'Europe/London' },
  projects: [
    { name: 'desktop', testMatch: ['theme.spec.cjs', 'search.spec.cjs'], use: { viewport: { width: 1440, height: 1000 } } },
    { name: 'mobile', testMatch: ['theme.spec.cjs', 'search.spec.cjs'], use: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
    ...['chromium', 'firefox', 'webkit'].map(browserName => ({
      name: `masonry-${browserName}`,
      testMatch: 'photo-masonry.spec.cjs',
      use: { browserName },
    })),
  ],
  webServer: process.env.BIRCH_TEST_URL ? undefined : {
    command: 'bash scripts/preview-birch.sh --config config.yaml,tests/silver-birch/fixtures/hugo.yaml',
    // Absolute Hugo links must stay on the origin allowed by the tests.
    env: { BIRCH_BASE_URL: baseURL + "/" },
    cwd: root,
    url: baseURL,
    timeout: 180_000,
    stderr: 'ignore',
  },
});
