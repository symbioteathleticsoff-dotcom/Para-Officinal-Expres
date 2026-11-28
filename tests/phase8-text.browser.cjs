const assert = require('node:assert/strict');
const fs = require('node:fs');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

async function main() {
  const browser = await chromium.launch();
  try {
    for (const viewport of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
      const context = await browser.newContext({ viewport });
      const page = await context.newPage();
      page.setDefaultTimeout(12000);
      await page.goto(process.env.EXPRESS_URL || 'http://127.0.0.1:8009');
      await page.waitForFunction(() => sessionStorage.getItem('express-conversation') && !document.querySelector('main').inert);
      const message = page.getByRole('textbox', { name: 'Votre commande' });
      const workspace = () => page.evaluate(() => api('workspace'));
      async function send(text) {
        await message.fill(text);
        await page.getByRole('button', { name: 'Envoyer le message' }).click();
        await page.waitForFunction(() => document.querySelector('#message').value === '');
        return workspace();
      }
      await send('Salam bghit 10 savon Novobac w 5 lotion Cystiphane.');
      await send('La Novobac dir ghi 8.');
      let state = await send('Zid lia jouj Cystiphane.');
      assert.deepEqual(state.intentions.map(({ quantity }) => quantity), [8, 7]);
      state = await send('Ajoute-moi 2');
      assert.deepEqual(state.intentions.map(({ quantity }) => quantity), [8, 7]);
      state = await send('Bghit 3 gel CeraVe li khder.');
      const unresolved = state.intentions[2].id;
      await page.reload();
      await page.getByText('Bghit 3 gel CeraVe li khder.', { exact: true }).waitFor();
      state = await workspace();
      assert.equal(state.intentions[2].id, unresolved);
      assert.deepEqual(state.cart, {});
      assert.equal(state.orders.length, 0);
      if (viewport.width > 1000) {
        await page.getByRole('button', { name: 'Nouvelle commande', exact: true }).click();
        await page.getByRole('heading', { name: 'Que souhaitez-vous commander ?' }).waitFor();
        const formatRequest = await send('Bghit 3 huile lavante Uriage');
        const formatId = formatRequest.intentions[0].id;
        const format = await send('100 cl');
        assert.equal(format.intentions[0].id, formatId);
        assert.deepEqual(format.intentions[0].skus, ['113651']);
        assert.equal(format.intentions[0].quantity, 3);
        await page.getByRole('button', { name: 'Nouvelle commande', exact: true }).click();
        await page.getByRole('heading', { name: 'Que souhaitez-vous commander ?' }).waitFor();
        const list = fs.readFileSync('tests/fixtures/natural-language-oracle-v2.jsonl', 'utf8').trim()
          .split('\n').map(JSON.parse).find(({ id }) => id === 'H098').input
          .split('\n').slice(1, 101).join('\n');
        const large = await send(list);
        assert.equal(large.intentions.length, 100);
        assert.equal(large.intentions.reduce((sum, row) => sum + row.quantity, 0), 690);
        await page.reload();
        await page.waitForFunction(() => !document.querySelector('main').inert);
        assert.equal((await workspace()).intentions.length, 100);
      }
      console.log(JSON.stringify({ viewport, quantities: [8, 7], persistence: true, largeOrder: viewport.width > 1000 }));
      await context.close();
    }
  } finally {
    await browser.close();
  }
}
main().catch((error) => { console.error(error); process.exitCode = 1; });
