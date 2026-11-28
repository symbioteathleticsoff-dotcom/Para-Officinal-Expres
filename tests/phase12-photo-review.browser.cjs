const assert = require('node:assert/strict');
const fs = require('node:fs');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport:{width:1100,height:800} });
    const base = process.env.EXPRESS_URL || 'http://127.0.0.1:8018';
    await page.goto(base+'/internal/photo-review');
    assert.equal((await page.request.get(base+'/api/photo-review')).status(),403);
    const key = fs.readFileSync('data/phase12-review.key','utf8').trim();
    await page.getByLabel('Clé de revue').fill(key);
    await page.getByRole('button',{name:'Charger'}).click();
    await page.getByRole('img',{name:/Photo à vérifier/}).waitFor();
    assert.match(await page.getByRole('img',{name:/Photo à vérifier/}).getAttribute('src'),/^blob:/);
    assert.ok(await page.getByRole('button',{name:'Approuver la photo'}).isVisible());
    assert.ok(await page.getByRole('button',{name:'Rejeter la photo'}).isVisible());
    assert.match(await page.locator('#evidence').innerText(),/En attente/);
    console.log(JSON.stringify({unauthorizedDenied:true,heldImageVisible:true,employeeDecisionSubmitted:false}));
  } finally {
    await browser.close();
  }
})().catch(error=>{ console.error(error); process.exitCode=1; });
