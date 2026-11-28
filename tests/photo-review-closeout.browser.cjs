const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const browser = await chromium.launch();
  try {
    for (const viewport of [{width:1440,height:900},{width:390,height:844}]) {
      const page = await browser.newPage({viewport});
      const base = process.env.EXPRESS_URL || 'http://127.0.0.1:8023';
      await page.goto(base+'/internal/photo-review');
      assert.equal((await page.request.get(base+'/api/photo-review?group=1')).status(),403);
      await page.getByLabel('Clé de revue').fill(fs.readFileSync('data/phase12-review.key','utf8').trim());
      await page.getByLabel('Famille, produit ou SKU').fill('5420');
      await page.locator('#review-cause').selectOption('pilot_variant');
      await page.getByRole('button',{name:'Filtrer'}).click();
      await page.getByRole('heading',{name:'EUCERIN AQUAPHOR BAUME',exact:true}).waitFor();
      assert.equal(await page.locator('#queue optgroup').count(),1);
      const evidence = page.getByRole('img',{name:/Photo à vérifier pour/});
      await evidence.waitFor();
      assert.match(await evidence.getAttribute('src'),/^blob:/);
      const comparison = page.getByRole('img',{name:/Photo publiée/}).first();
      await comparison.waitFor();
      assert.match(await comparison.getAttribute('src'),/^\/catalogue-photo\//);
      await page.locator('.comparison-conflict').first().waitFor();
      assert.match(await page.locator('#evidence').innerText(),/En attente/);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),true);
      console.log(JSON.stringify({viewport,family:true,photoComparison:true,catalogueDifferences:true,approved:false}));
      await page.close();
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
