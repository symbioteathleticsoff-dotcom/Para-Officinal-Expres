const assert = require('node:assert/strict');
const fs = require('node:fs');
const { performance } = require('node:perf_hooks');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

async function main() {
  const browser = await chromium.launch();
  const origin = 'http://127.0.0.1:8007';
  try {
    for (const viewport of [{width:1440,height:900},{width:390,height:844}]) {
      const context = await browser.newContext({viewport});
      const page = await context.newPage();
      let interactions = 0;
      const click = async (locator) => { interactions++; await locator.click(); };
      const fill = async (locator,text) => { interactions++; await locator.fill(text); };
      const row = (text) => page.locator('.bulk-line').filter({hasText:text});
      await page.goto(origin);
      await page.getByText('Votre brouillon est vide',{exact:true}).waitFor({state:'attached'});
      const start = performance.now();
      await click(page.getByRole('button',{name:/Commande par liste/}));
      await fill(page.locator('#bulk-text'),
        '2 savon Novobac\nseringue Select 2,5 ml\n2 lotion inconnue xyzzy\n1 minoxidil 5%');
      await click(page.getByRole('button',{name:'Identifier les références',exact:true}));
      for (const name of ['Références identifiées','Références à préciser','Quantités à confirmer','Références introuvables']) {
        await page.getByRole('heading',{name:new RegExp(name)}).waitFor();
      }
      await fill(row('seringue Select').locator('input[type=number]'),'3');
      await click(row('1 minoxidil').getByRole('button',{name:'Mettre de côté',exact:true}));
      await row('1 minoxidil').getByRole('button',{name:'Reprendre',exact:true}).waitFor();
      await click(row('lotion inconnue').getByRole('button',{name:'Chercher une référence',exact:true}));
      await fill(row('lotion inconnue').getByRole('textbox'),'Cystiphane lotion');
      await click(row('lotion inconnue').getByRole('button',{name:'Rechercher',exact:true}));
      await click(row('lotion inconnue').getByRole('button',{name:/· 630$/}));
      await click(page.getByRole('button',{name:'Ajouter les références choisies',exact:true}));
      await page.waitForFunction(() => document.querySelector('#bulk-text').value === '1 minoxidil 5%');
      await click(page.getByRole('button',{name:'Fermer',exact:true}));
      if (viewport.width <= 900 && await page.locator('#draft-panel').isHidden()) {
        await click(page.locator('#mobile-cart'));
      }
      await page.getByText('7 unités',{exact:true}).waitFor();
      const elapsed = Math.round(performance.now()-start);
      const toDraft = interactions;
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth),false);
      if (viewport.width <= 900 && await page.locator('#draft-panel').isVisible()) {
        await page.locator('#mobile-cart').click();
      }
      await page.reload();
      await click(page.getByRole('button',{name:/Commande par liste/}));
      assert.equal(await page.locator('#bulk-text').inputValue(),'1 minoxidil 5%');
      await click(page.getByRole('button',{name:'Identifier les références',exact:true}));
      await row('1 minoxidil').getByRole('button',{name:'Reprendre',exact:true}).waitFor();
      assert.equal(await row('1 minoxidil').locator('select').inputValue(),'');
      await click(row('1 minoxidil').getByRole('button',{name:'Retirer la demande',exact:true}));
      await page.waitForFunction(() => document.querySelector('#bulk-text').value === '');
      await page.goto(origin+'/internal/fixture-review');
      await page.getByText('Demande originale',{exact:true}).waitFor();
      await page.getByRole('option',{name:'Quantité à préciser'}).waitFor({state:'attached'});
      console.log(JSON.stringify({viewport,cart_references:3,cart_units:7,postponed_after_reload:true,
                                  interactions_to_draft:toDraft,elapsed_ms:elapsed,followup_actions:interactions-toDraft}));
      await context.close();
    }
    const context = await browser.newContext();
    const page = await context.newPage();
    const large = fs.readFileSync('output/phase5/order-size-fixtures.jsonl','utf8').trim().split('\n').map(JSON.parse).at(-1);
    await page.goto(origin);
    await page.getByRole('button',{name:/Commande par liste/}).click();
    await page.locator('#bulk-text').fill(large.input);
    await page.getByRole('button',{name:'Identifier les références',exact:true}).click();
    await page.locator('.bulk-line').nth(99).waitFor();
    const quantities = await page.locator('.bulk-line').evaluateAll((rows) => rows.map((entry) =>
      [Number(entry.dataset.sourceIndex),Number(entry.querySelector('input[type=number]').value)]));
    assert.equal(quantities.length,100);
    assert.deepEqual(quantities.sort((a,b)=>a[0]-b[0]).map((item)=>item[1]),
                     large.expected.map((item)=>item.quantity));
    console.log(JSON.stringify({rows:quantities.length,total_units:quantities.reduce((total,item)=>total+item[1],0)}));
    await context.close();
  } finally {
    await browser.close();
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
