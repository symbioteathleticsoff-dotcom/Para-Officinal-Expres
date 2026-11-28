const assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

async function main() {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    await page.goto('http://127.0.0.1:8003/');
    await page.getByText('Votre brouillon est vide',{exact:true}).waitFor();
    await page.getByRole('button',{name:/Commande par liste/}).click();
    await page.locator('#bulk-text').fill('Bghit 12 savon Novobac, zid 5 Cystiphane lotion, la Novobac dir ghi 8, w Cystiphane zid 2.');
    await page.getByRole('button',{name:'Identifier les références',exact:true}).click();
    await page.locator('.bulk-line').nth(1).waitFor();
    const rows = await page.locator('.bulk-line').evaluateAll((items) => items.map((item) => [
      item.querySelector('select').value,item.querySelector('input').value
    ]));
    assert.deepEqual(rows, [['2102','8'],['630','7']]);
    await page.getByRole('button',{name:'Ajouter les références choisies',exact:true}).click();
    await page.getByText('15 unités',{exact:true}).waitFor();
    console.log('Named edits, populated UI quantities and explicit add-to-draft verified.');
  } finally {
    await browser.close();
  }
}
main().catch((error) => {console.error(error);process.exitCode=1;});
