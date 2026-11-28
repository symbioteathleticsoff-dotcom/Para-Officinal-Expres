const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  if (!process.env.EXPRESS_FIXTURE_REVIEW_URL || !process.env.EXPRESS_FIXTURE_REVIEW_TOKEN) {
    throw new Error('This test requires a separately started isolated fixture server.');
  }
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    await page.goto(process.env.EXPRESS_FIXTURE_REVIEW_URL+'/internal/photo-review');
    const load = async (decision) => {
      await page.getByLabel('Clé de revue').fill(process.env.EXPRESS_FIXTURE_REVIEW_TOKEN);
      await page.locator('#review-filter').evaluate((select,value) => { select.value = value; },decision);
      await page.getByRole('button',{name:'Charger',exact:true}).click();
      await page.getByRole('img',{name:'Photo à vérifier pour FIXTURE BAUME 50 ML'}).waitFor();
      await page.locator('#decision').waitFor({state:'visible'});
      assert.match(await page.locator('#evidence').innerText(),/0042/);
    };
    await load('pending');
    await page.getByLabel('Justification').fill('Fixture synthétique approuvée pour test');
    await page.getByRole('button',{name:'Approuver la photo'}).click();
    await page.getByRole('status').filter({hasText:'Décision enregistrée'}).waitFor();
    await page.reload();
    await load('approve');
    assert.match(await page.locator('#evidence').innerText(),/approve/);

    await page.getByLabel('Justification').fill('Fixture synthétique rejetée pour test');
    await page.getByRole('button',{name:'Rejeter la photo'}).click();
    await page.getByRole('status').filter({hasText:'Décision enregistrée'}).waitFor();
    await page.reload();
    await load('reject');
    assert.match(await page.locator('#evidence').innerText(),/reject/);
    console.log('Isolated Chromium approval and rejection persisted through reload.');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
