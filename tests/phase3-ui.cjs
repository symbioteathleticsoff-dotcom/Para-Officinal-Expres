const assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

async function main() {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    await page.goto('http://127.0.0.1:8003/');
    await page.getByText('Votre brouillon est vide',{exact:true}).waitFor();
    await page.getByRole('button',{name:/Commande par liste/}).click();
    await page.locator('#bulk-text').fill(
      '3 Savon Novobac\n2 huiles lavantes Uriage 1 L à 100 DH pièce (prix à vérifier)'
    );
    await page.getByRole('button',{name:'Identifier les références',exact:true}).click();
    await page.locator('.bulk-line').nth(1).waitFor();
    const rows = await page.locator('.bulk-line').evaluateAll((items) => items.map((item) => {
      const select = item.querySelector('select');
      return [select.value,item.querySelector('input').value,
              Array.from(select.options).map((option)=>option.value).filter(Boolean)];
    }));
    assert.deepEqual(rows,[['2102','3',['2102']],['','2',['113651']]]);
    await page.getByRole('button',{name:'Ajouter les références choisies',exact:true}).click();
    await page.getByRole('button',{name:'Fermer',exact:true}).click();
    await page.getByText('3 unités',{exact:true}).waitFor();
    await page.getByRole('button',{name:/Commande par liste/}).click();
    assert.match(await page.locator('#bulk-text').inputValue(), /Uriage 1 L/);
    console.log('Strict singleton selected, recovered candidate held for manual review, and unresolved line retained.');
  } finally {
    await browser.close();
  }
}
main().catch((error) => {console.error(error);process.exitCode=1;});
