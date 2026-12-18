// Renders the thesis figures to docs/thesis/el/figures/*.png.
// Needs Chrome and playwright-core; the site pages need the front end on :5173 and the back end running.
// Usage: node shots.js [diagrams|site|all]
const path = require('path');
const { chromium } = require(require.resolve('playwright-core', { paths: [process.env.USERPROFILE + '/node_modules', __dirname] }));

const OUT = path.join(__dirname, '..', 'el', 'figures');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const SITE = process.env.SITE || 'http://localhost:5173';
const what = process.argv[2] || 'all';

(async () => {
  const browser = await chromium.launch({ executablePath: CHROME });
  const ctx = await browser.newContext({ viewport: { width: 1400, height: 1000 }, deviceScaleFactor: 2 });
  const page = await ctx.newPage();

  if (what !== 'site') {
    await page.goto('file:///' + path.join(__dirname, 'figures.html').replace(/\\/g, '/'));
    for (const [id, file] of [['architecture', 'architecture'], ['retrieval', 'retrieval'], ['fourth', 'fourth-set'], ['readerprog', 'reader-progress'], ['simprog', 'similarity-progress']]) {
      await page.locator('#' + id).screenshot({ path: path.join(OUT, file + '.png') });
      console.log('wrote', file);
    }
  }

  if (what !== 'diagrams') {
    await page.goto(SITE + '/#how', { waitUntil: 'networkidle' });
    await page.waitForTimeout(2500);
    // hide the sticky header and section menu so they do not cover the shot
    await page.evaluate(() => { for (const e of document.querySelectorAll('body *')) { const p = getComputedStyle(e).position; if (p === 'fixed' || p === 'sticky') e.style.visibility = 'hidden'; } });
    for (const [sel, file] of [['#hw-vectors .pmap', 'player-map'], ['#hw-pipeline', 'pipeline']]) {
      const sec = page.locator(sel);
      await sec.scrollIntoViewIfNeeded();
      await page.waitForTimeout(1500);
      await sec.screenshot({ path: path.join(OUT, file + '.png') });
      console.log('wrote', file);
    }
    await page.goto(SITE + '/#projections', { waitUntil: 'networkidle' });
    await page.waitForTimeout(2000);
    await page.getByRole('radio', { name: "Check last year's calls" }).or(page.getByRole('button', { name: "Check last year's calls" })).first().click();
    await page.waitForTimeout(2500);
    const band = page.locator('section.called-real');
    await band.scrollIntoViewIfNeeded();
    await page.waitForTimeout(1500);
    await band.screenshot({ path: path.join(OUT, 'projections.png') });
    console.log('wrote projections');
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
