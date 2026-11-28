const fs = require('node:fs');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

async function main() {
  const [split, output, ...origins] = process.argv.slice(2);
  if (!['development', 'held_out'].includes(split) || !output || !origins.length) throw Error('Expected split, output and loopback origins');
  if (origins.some((origin) => !/^http:\/\/127\.0\.0\.1:\d+$/.test(origin))) throw Error('Loopback required');
  const cases = fs.readFileSync('tests/fixtures/natural-language.jsonl', 'utf8').trim().split('\n').map(JSON.parse)
    .filter((row) => row.split === split);
  const browser = await chromium.launch();
  fs.writeFileSync(output, '');
  try {
    await Promise.all(origins.map(async (origin, worker) => {
      for (const fixture of cases.filter((_, index) => index % origins.length === worker)) {
        const context = await browser.newContext();
        let observation;
        try {
          const page = await context.newPage();
          await page.goto(origin, {waitUntil:'domcontentloaded'});
          await page.getByText('Votre brouillon est vide',{exact:true}).waitFor({timeout:5000});
          await page.getByRole('button',{name:/Commande par liste/}).click();
          await page.locator('#bulk-text').fill(fixture.input);
          const start = performance.now();
          const exchange = page.waitForResponse((response) => response.request().method() === 'POST' &&
            (response.url().endsWith('/api/interpret') ||
             (response.url().endsWith('/api/workspace') && !response.ok())),{timeout:5000});
          await page.getByRole('button',{name:'Identifier les références',exact:true}).click();
          const response = await exchange;
          const payload = await response.json();
          if (response.ok() && payload.lines.length) {
            await page.locator('.bulk-line').first().waitFor({timeout:5000});
          }
          observation = {status:response.status(),payload,ms:Math.round(performance.now()-start),
            ui:await page.locator('.bulk-line').evaluateAll((rows) => rows.sort((left,right) => Number(left.dataset.sourceIndex || 0)-Number(right.dataset.sourceIndex || 0)).map((row) => {
              const select = row.querySelector('select');
              return {text:row.querySelector('strong').textContent,selected:select.value,
                quantity:row.querySelector('input').value,pending:select.disabled,options:Array.from(select.options).map((option)=>option.value).filter(Boolean)};
            }))};
        } catch (error) {
          observation = {error:String(error)};
        } finally {
          await context.close();
        }
        fs.appendFileSync(output,JSON.stringify({id:fixture.id,...observation})+'\n');
      }
    }));
  } finally {
    await browser.close();
  }
}
main().catch((error) => { console.error(error); process.exitCode = 1; });
