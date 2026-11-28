const assert = require('node:assert/strict');
const {randomUUID} = require('node:crypto');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const base = process.env.EXPRESS_URL || 'http://127.0.0.1:8017';

async function main() {
  const browser = await chromium.launch({args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']});
  try {
    const context = await browser.newContext({permissions:['microphone']});
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror',(error) => errors.push(error.message));
    await page.goto(base);
    await page.getByRole('heading',{name:'Que souhaitez-vous commander ?'}).waitFor();
    const message = page.getByRole('textbox',{name:'Votre commande'});
    const getWorkspace = () => page.evaluate(() => api('workspace'));
    await page.waitForFunction(() => sessionStorage.getItem('express-conversation') && !document.querySelector('main').inert);
    if (process.env.EXPRESS_DESKTOP_SCREENSHOT) await page.screenshot({path:process.env.EXPRESS_DESKTOP_SCREENSHOT});
    const first = await page.evaluate(() => sessionStorage.getItem('express-conversation'));
    async function send(text) {
      await message.fill(text);
      await message.press('Enter');
      await page.waitForFunction(() => document.querySelector('#message').value === '');
      return getWorkspace();
    }
    await page.route('**/api/message',(route) => route.fulfill({status:503,json:{error:'Recherche catalogue indisponible.'}}));
    await message.fill('Vous avez CeraVe gel moussant ?');
    await message.press('Enter');
    await page.getByRole('status').filter({hasText:'Recherche catalogue indisponible'}).waitFor();
    assert.equal(await message.inputValue(),'Vous avez CeraVe gel moussant ?');
    assert.deepEqual((await getWorkspace()).messages,[]);
    await page.unroute('**/api/message');
    await send('Vous avez CeraVe gel moussant ?');
    assert.equal(await page.locator('.reference-card').count() > 0,true);
    assert.deepEqual((await getWorkspace()).cart,{});
    await send('Salam bghit 10 savon Novobac w 5 lotion Cystiphane.');
    await send('La Novobac dir ghi 8.');
    let workspace = await send('Zid lia jouj Cystiphane.');
    assert.deepEqual(workspace.intentions.map((row) => row.quantity),[8,7]);
    await page.getByRole('button',{name:'Ajouter les références choisies'}).click();
    await page.getByText('15 unités',{exact:true}).waitFor();
    const qty = page.getByRole('spinbutton',{name:'Quantité dans le brouillon pour 2102'});
    await qty.fill('4');
    await qty.press('Tab');
    await page.getByText('11 unités',{exact:true}).waitFor();
    workspace = await send('Novobac dir ghi 6.');
    assert.equal(workspace.cart['2102'],6);
    workspace = await send('Bghit 3 gel CeraVe li khder.');
    const intention = workspace.intentions[0].id;
    await send('Le grand.');
    workspace = await send('473 ml.');
    assert.equal(workspace.intentions[0].id,intention);
    assert.equal(workspace.intentions[0].quantity,3);
    assert(workspace.intentions[0].items.every((item) => /473\s*ML/i.test(item.name)));
    assert.equal(await page.locator('.intention select').inputValue(),'');
    await send('Safi.');
    const prohibited = await page.evaluate(async () => {
      const response = await fetch('/api/confirm',{
        method:'POST',
        headers:{'Content-Type':'application/json','X-Express-Conversation':conversationId},
        body:JSON.stringify({revision:state.revision,confirmed:true})
      });
      return response.status;
    });
    assert.equal(prohibited,400);
    assert.equal((await getWorkspace()).orders.length,0);
    await page.getByRole('button',{name:'Vérifier la commande',exact:true}).first().click();
    const confirm = page.getByRole('button',{name:'Confirmer la commande simulée'});
    assert(await confirm.isDisabled());
    await page.getByRole('checkbox',{name:/Laisser ces demandes/}).check();
    await confirm.click();
    await page.getByText(/Commande simulée enregistrée/).waitFor();
    workspace = await getWorkspace();
    assert.deepEqual(workspace.cart,{});
    assert.equal(workspace.intentions[0].id,intention);
    assert.equal(workspace.orders[0].lines.length,2);
    await page.reload();
    await page.getByText('473 ml.',{exact:true}).waitFor();

    await page.getByRole('button',{name:'Nouvelle commande',exact:true}).click();
    await page.getByRole('heading',{name:'Que souhaitez-vous commander ?'}).waitFor();
    const second = await page.evaluate(() => sessionStorage.getItem('express-conversation'));
    assert.notEqual(second,first);
    const list = await page.evaluate(async () => {
      const catalogue = await Promise.all([0,25,50,75].map((offset) => api('search?offset='+offset)));
      return catalogue.flatMap((result) => result.items.map((product) => '1 x '+product.sku)).join('\n');
    });
    const large = await send(list);
    assert.equal(large.intentions.length,100);
    assert.equal(large.messages.at(-1).customer,list);
    await page.getByRole('button',{name:'Ajouter les références choisies'}).click();
    await page.getByText('100 unités',{exact:true}).waitFor();

    const request = randomUUID().replaceAll('-','');
    const race = await page.evaluate(async (requestId) => {
      const snapshot = await api('workspace');
      const post = (text, id) => fetch('/api/message',{
        method:'POST',
        headers:{'Content-Type':'application/json','X-Express-Conversation':conversationId},
        body:JSON.stringify({text,request:id,revision:snapshot.revision})
      });
      const first = await Promise.all([post('Bonjour',requestId),post('Bonjour',requestId)]);
      const stale = await post('Bonjour',crypto.randomUUID().replaceAll('-',''));
      const updated = await api('workspace');
      return [first.map((result) => result.status),stale.status,
        updated.messages.filter((entry) => entry.request === requestId).length];
    },request);
    assert.deepEqual(race,[[200,200],409,1]);
    const stranger = await browser.newContext();
    await stranger.request.get(base+'/api/workspace');
    assert.equal((await stranger.request.get(base+'/api/workspace',{headers:{'X-Express-Conversation':first}})).status(),404);
    await stranger.close();
    await page.reload();
    await page.getByRole('button',{name:'Enregistrer un message vocal'}).click();
    await page.getByText('● Enregistrement',{exact:true}).waitFor();
    await page.waitForFunction(() => document.querySelector('#recording-time').textContent === '0:02');
    await page.getByRole('button',{name:'Arrêter',exact:true}).click();
    await page.locator('#audio-preview audio').waitFor();
    await page.getByRole('button',{name:'Transcrire',exact:true}).click();
    await page.getByRole('status').filter({hasText:'Transcription locale non configurée'}).waitFor();
    // Exercise editable transcription with a fixture. This does not measure recognition.
    await page.route('**/api/transcribe',(route) => route.fulfill({status:200,json:{text:'Bonjor'}}));
    await page.getByRole('button',{name:'Transcrire',exact:true}).click();
    await page.waitForFunction(() => document.querySelector('#message').value === 'Bonjor');
    workspace = await send('Bonjour');
    await send('Résumé');
    assert(workspace.messages.at(-1).seconds >= 2);
    await page.locator('.customer audio').waitFor();

    await page.setViewportSize({width:390,height:844});
    await page.getByRole('button',{name:/Afficher ou masquer le menu/}).click();
    await page.locator('.history-link').filter({hasText:'Vous avez CeraVe'}).click();
    await page.getByText('473 ml.',{exact:true}).waitFor();
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth),390);
    await page.getByRole('button',{name:/Brouillon ·/}).click();
    await page.getByRole('heading',{name:'Brouillon de commande'}).waitFor();
    assert.equal((await getWorkspace()).intentions[0].id,intention);
    await page.keyboard.press('Escape');
    assert(await page.locator('#draft-panel').isHidden());
    await message.focus();
    await message.press('Shift+Enter');
    assert.equal(await message.inputValue(),'\n');
    assert.deepEqual(errors,[]);
    if (process.env.EXPRESS_SCREENSHOT) await page.screenshot({path:process.env.EXPRESS_SCREENSHOT});
    await page.getByRole('button',{name:'Options de la conversation'}).click();
    await page.getByLabel('Nom de la conversation').fill('Réassort pharmacie');
    await page.getByRole('button',{name:'Renommer',exact:true}).click();
    await page.getByRole('heading',{name:'Réassort pharmacie'}).waitFor();
    await page.getByRole('button',{name:'Options de la conversation'}).click();
    await page.getByRole('button',{name:'Archiver',exact:true}).click();
    await page.waitForFunction((id) => sessionStorage.getItem('express-conversation') !== id,first);
    await page.getByRole('button',{name:/Afficher ou masquer le menu/}).click();
    await page.getByRole('button',{name:'Conversations archivées'}).click();
    await page.getByRole('button',{name:'Supprimer',exact:true}).click();
    await page.getByRole('button',{name:'Supprimer définitivement'}).click();
    await page.getByRole('dialog').waitFor({state:'hidden'});
    assert.equal((await getWorkspace()).orders.length,1);
    console.log('Chromium conversation checks passed');
  } finally {
    await browser.close();
  }
}
main().catch((error) => { console.error(error); process.exitCode = 1; });
