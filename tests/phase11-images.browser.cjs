const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

async function verify(browser, viewport) {
  const context = await browser.newContext({viewport});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror',error => errors.push(error.message));
  await page.goto(process.env.EXPRESS_URL || 'http://127.0.0.1:8017');
  await page.waitForFunction(() => sessionStorage.getItem('express-conversation') && !document.querySelector('main').inert);
  await page.getByRole('textbox',{name:'Votre commande'}).fill('Bghit 5 CeraVe khder.');
  await page.getByRole('button',{name:'Envoyer le message'}).click();
  const chat = page.locator('.turn.assistant').filter({hasText:'Vérifiez les caractéristiques visuelles'});
  await chat.locator('img.catalogue-photo').first().waitFor();
  const before = await page.evaluate(() => api('workspace'));
  await chat.getByRole('button',{name:'Choisir cette référence'}).first().click();
  await chat.getByRole('button',{name:'Référence proposée'}).waitFor();
  const picked = await page.evaluate(() => api('workspace'));
  assert.equal(before.intentions[0].quantity,5);
  assert.equal(picked.intentions[0].suggested,before.intentions[0].items[0].sku);
  assert.deepEqual(picked.cart,{});

  await page.locator('#chat-bulk').click();
  await page.locator('#bulk-text').fill('5 CeraVe khder');
  await page.getByRole('button',{name:'Identifier les références'}).click();
  const bulk = page.locator('.bulk-line');
  await bulk.locator('img.catalogue-photo').first().waitFor();
  for (const photo of [chat.locator('img.catalogue-photo').first(),bulk.locator('img.catalogue-photo').first()]) {
    const source = await photo.getAttribute('src');
    assert.match(source,/^\/catalogue-photo\/[0-9a-f]{64}\.jpg$/);
    const response = await page.request.get(new URL(source,page.url()).href);
    assert.equal(response.status(),200);
    const jpeg = await response.body();
    assert.deepEqual([...jpeg.slice(0,2)],[255,216]);
  }
  await bulk.getByRole('button',{name:'Choisir cette référence'}).first().click();
  assert.equal(await bulk.locator('select').inputValue(),before.intentions[0].items[0].sku);
  await bulk.getByRole('button',{name:'Chercher une référence',exact:true}).click();
  await bulk.getByRole('textbox',{name:'Rechercher pour la ligne 1'}).fill(before.intentions[0].items[0].sku);
  await bulk.getByRole('button',{name:'Rechercher',exact:true}).click();
  const replacement = bulk.locator('.bulk-manual-results button');
  await replacement.locator('img.catalogue-photo').waitFor();
  await replacement.click();
  await page.getByRole('dialog').getByRole('button',{name:'Ajouter les références choisies',exact:true}).click();
  await page.getByRole('dialog').waitFor({state:'hidden'});
  if (viewport.width < 900) await page.locator('#mobile-cart').click();
  await page.locator('#cart-lines img.catalogue-photo').first().waitFor();
  await page.locator('#cart-foot').getByRole('button',{name:'Vérifier la commande'}).click();
  await page.getByRole('dialog').locator('img.catalogue-photo').first().waitFor();
  await page.getByRole('button',{name:'Fermer',exact:true}).click();
  const search = await page.evaluate(() => api('search?q='+encodeURIComponent('Bioderma bouchon rose')));
  assert.ok(search.items.some(item => item.visual_match && item.photo));
  assert.deepEqual((await page.evaluate(() => api('workspace'))).orders,[]);
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({viewport,sku:picked.intentions[0].suggested,
    quantity:5,chatImage:true,bulkImage:true,cartUntouchedBeforeAdd:true,replacementImage:true,searchImage:true,draftImage:true,reviewImage:true,confirmed:false}));
  const resolvedSku = picked.intentions[0].suggested;
  await context.close();
  return resolvedSku;
}

(async () => {
  const browser = await chromium.launch();
  try {
    const one = await verify(browser,{width:1440,height:900});
    const two = await verify(browser,{width:390,height:844});
    assert.equal(one,two);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
