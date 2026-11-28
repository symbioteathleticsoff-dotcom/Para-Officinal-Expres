const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

async function main() {
  const origin = process.env.EXPRESS_URL || 'http://127.0.0.1:8019';
  const browser = await chromium.launch();
  try {
    const employee = await browser.newPage();
    await employee.goto(origin+'/internal/learning');
    assert.equal((await employee.request.get(origin+'/api/learning')).status(),403);
    await employee.getByLabel('Clé de revue').fill(process.env.EXPRESS_LEARNING_REVIEW_TOKEN);
    await employee.getByRole('button',{name:'Ouvrir la revue'}).click();
    await employee.getByText('Revue ouverte.').waitFor();
    await employee.getByText('Proposer une règle globale',{exact:true}).click();
    await employee.getByLabel('Expression sans quantité').fill('sabon nvobkk');
    await employee.getByLabel('SKU',{exact:true}).fill('2102');
    await employee.getByLabel('Source indépendante et vérifiable').fill('Condition synthétique Chromium');
    await employee.getByRole('button',{name:'Proposer',exact:true}).click();
    const proposal = employee.getByText('sabon nvobkk · Alias · En attente',{exact:true});
    await proposal.click();
    await employee.getByLabel('Justification').fill('Contrôle synthétique de l’alias');
    await employee.getByRole('button',{name:'Activer',exact:true}).click();
    const active = employee.getByText('sabon nvobkk · Alias · Active',{exact:true});
    await active.waitFor();

    const customer = await browser.newPage();
    await customer.goto(origin);
    const message = customer.getByLabel('Votre commande');
    await message.fill('3tini 12 sabon nvobkk');
    await message.press('Enter');
    await customer.locator('.intention-status').filter({hasText:'Identifiée'}).waitFor();
    assert.equal(await customer.getByRole('spinbutton',{name:'Quantité pour sabon nvobkk',exact:true}).inputValue(),'12');
    assert.equal(await customer.getByLabel('Référence pour sabon nvobkk').inputValue(),'2102');
    await customer.getByText('0 unités',{exact:true}).waitFor();

    await active.click();
    await employee.getByLabel('Justification').fill('Retour à la recherche d’origine');
    await employee.getByRole('button',{name:'Désactiver',exact:true}).click();
    await employee.getByText('sabon nvobkk · Alias · Désactivée',{exact:true}).waitFor();
    await customer.getByRole('button',{name:'Ajouter les références choisies'}).click();
    await customer.getByText(/La connaissance a changé/).waitFor();
    await customer.locator('#new-conversation').click();
    await customer.getByRole('heading',{name:/Que souhaitez-vous commander/}).waitFor();
    await message.fill('7 sabon nvobkk');
    await message.press('Enter');
    await customer.locator('.intention-status').filter({hasText:'Introuvable'}).waitFor();
    console.log('Knowledge review authorization, review, local reuse and live rollback passed.');
  } finally {
    await browser.close();
  }
}
main().catch((error) => { console.error(error); process.exitCode = 1; });
