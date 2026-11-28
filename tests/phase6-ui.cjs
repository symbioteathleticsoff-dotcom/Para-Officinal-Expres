const assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

async function main() {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    await page.goto('http://127.0.0.1:8006/');
    await page.getByText('Votre brouillon est vide',{exact:true}).waitFor();
    await page.getByRole('button',{name:/Commande par liste/}).click();
    await page.locator('#bulk-text').fill(
      'Bghit 5 dyal dak gel CeraVe li khder, la dir ghi 3, w zid lia 7 lotion Cystiphane.'
    );
    await page.getByRole('button',{name:'Identifier les références',exact:true}).click();
    await page.locator('.bulk-line').nth(1).waitFor();
    const rows = await page.locator('.bulk-line').evaluateAll((items) => items.map((item) =>
      [item.querySelector('select').value,item.querySelector('input').value]));
    assert.deepEqual(rows,[['','3'],['630','7']]);
    await page.getByRole('button',{name:'Ajouter les références choisies',exact:true}).click();
    const bulk = page.locator('#bulk-text');
    await page.waitForFunction(() => !document.querySelector('#bulk-text').value.includes('Cystiphane'));
    assert.match(await bulk.inputValue(), /la dir ghi 3/);
    await page.getByRole('button',{name:'Fermer',exact:true}).click();
    await page.getByText('7 unités',{exact:true}).waitFor();
    await page.reload();
    await page.getByRole('button',{name:/Commande par liste/}).click();
    assert.match(await bulk.inputValue(), /la dir ghi 3/);
    await page.getByRole('button',{name:'Identifier les références',exact:true}).click();
    await page.locator('.bulk-line').waitFor();
    assert.equal(await page.locator('.bulk-line input').inputValue(),'3');
    assert.equal(await page.locator('.bulk-line select').inputValue(),'');
    console.log('Unresolved intention and quantity correction persisted; only Cystiphane entered the draft.');
  } finally {
    await browser.close();
  }
}
main().catch(error => {console.error(error);process.exitCode=1;});
