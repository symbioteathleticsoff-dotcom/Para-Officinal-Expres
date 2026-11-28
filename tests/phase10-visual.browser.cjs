const assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

async function check(browser, viewport) {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(process.env.EXPRESS_URL || 'http://127.0.0.1:8012');
  await page.waitForFunction(() => sessionStorage.getItem('express-conversation') && !document.querySelector('main').inert);
  const message = page.getByRole('textbox', { name: 'Votre commande' });
  const workspace = () => page.evaluate(() => api('workspace'));
  async function send(text) {
    await message.fill(text);
    await page.getByRole('button', { name: 'Envoyer le message' }).click();
    await page.waitForFunction(() => document.querySelector('#message').value === '');
    return workspace();
  }
  let state = await send('Bghit 5 CeraVe khder.');
  const first = state.intentions[0];
  assert.equal(first.quantity, 5);
  assert.equal(first.visual.color, 'green');
  assert.ok(first.items.length > 1);
  assert.ok(first.items.every(product => /cerave/i.test(product.name)));
  assert.ok(first.items.every(product => !product.photo));
  await page.getByRole('button', { name:'Aucun de ces produits' }).click();
  await page.getByRole('dialog').getByText('Chercher une référence').waitFor();
  await page.keyboard.press('Escape');
  const pick = page.getByRole('button', { name:'Choisir cette référence' });
  await pick.first().click();
  await page.getByRole('button', { name:'Référence proposée' }).waitFor();
  state = await send('Le deuxième.');
  assert.equal(state.intentions[0].suggested, first.items[1].sku);
  await send('La dir ghi 3.');
  state = await send('W zid lia 7 lotion Cystiphane.');
  assert.deepEqual(state.intentions.map(row => row.quantity), [3, 7]);
  assert.deepEqual(state.cart, {});
  await page.reload();
  await page.getByText('W zid lia 7 lotion Cystiphane.', { exact:true }).waitFor();
  state = await workspace();
  assert.equal(state.intentions[0].candidate_set, first.candidate_set);
  assert.equal(state.intentions[0].suggested, first.items[1].sku);
  assert.deepEqual(errors, []);
  console.log(JSON.stringify({ viewport, quantities:[3,7], stableSnapshot:true, imageFallback:true, cartUntouched:true }));
  await context.close();
}

(async () => {
  const browser = await chromium.launch();
  try {
    await check(browser, { width:1440,height:900 });
    await check(browser, { width:390,height:844 });
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
