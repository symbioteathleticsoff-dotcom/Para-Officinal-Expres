async (page) => {
  const origin = new URL(page.url()).origin;
  const check = async (locator) => locator.waitFor({state:'visible'});
  const clicks = (name) => page.getByRole('button',{name,exact:true});
  await page.setViewportSize({width:1440,height:900});
  await page.goto(origin + '/');
  await check(page.getByText('16.159 références',{exact:true}));
  await page.screenshot({path:'output/playwright/desktop.png'});
  await page.keyboard.press('/');
  const search = page.getByRole('searchbox');
  if (!(await search.evaluate((el) => el === document.activeElement))) throw new Error('Search shortcut');
  await search.fill('630');
  await check(clicks('Ajouter la référence 630'));
  await search.press('ArrowDown');
  const quantity = page.getByRole('spinbutton',{name:'Quantité pour 630',exact:true});
  if (!(await quantity.evaluate((el) => el === document.activeElement))) throw new Error('Quantity shortcut');
  await quantity.fill('4');
  await clicks('Ajouter la référence 630').click();
  await check(page.getByText('4 unités',{exact:true}));
  await page.reload();
  await check(page.getByText('4 unités',{exact:true}));
  await clicks('Enregistrer comme liste').click();
  await page.getByLabel('Nom de la liste').fill('Test navigateur');
  await clicks('Enregistrer la liste').click();
  await clicks('Mes listes').click();
  await check(page.getByRole('heading',{name:'Test navigateur'}));
  await clicks('Nouvelle commande').click();
  await page.getByRole('button',{name:/Commande par liste/}).click();
  await page.getByLabel('Produits et quantités, une demande par ligne').fill('3 x 108012\n2 x 116696\nproduit introuvable xyzzy');
  await clicks('Identifier les références').click();
  await clicks('Sélectionner les SKU exacts (2)').click();
  await clicks('Ajouter les références choisies').click();
  await check(page.getByRole('dialog').getByText('produit introuvable xyzzy',{exact:true}));
  await clicks('Fermer').click();
  await check(page.getByText('9 unités',{exact:true}));
  await clicks('Vérifier la commande').click();
  await clicks('Confirmer la commande simulée').click();
  await check(page.getByText(/SIM-.*Commande simulée/));
  await check(page.getByText('Votre brouillon est vide',{exact:true}));
  await page.setViewportSize({width:390,height:844});
  await clicks('Nouvelle commande').click();
  await check(page.getByText('16.159 références',{exact:true}));
  if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)) throw new Error('Page overflow');
  await check(page.getByRole('button',{name:'Brouillon · 0',exact:true}));
  await page.locator('#feedback').filter({hasText:'Commande simulée'}).waitFor({state:'hidden'});
  await page.screenshot({path:'output/playwright/mobile.png'});
  const other = await page.context().browser().newContext();
  try {
    const second = await other.newPage();
    await second.goto(origin + '/');
    await second.getByRole('button',{name:'Mes commandes',exact:true}).click();
    await second.getByText('Aucun élément enregistré.',{exact:true}).waitFor();
    if (await second.getByText(/SIM-.*Commande simulée/).count()) throw new Error('Workspace leak');
  } finally {
    await other.close();
  }
  const large = await page.context().browser().newContext();
  try {
    const batch = await large.newPage();
    await batch.goto(origin + '/');
    await check(batch.getByText('16.159 références',{exact:true}));
    const skus = await batch.evaluate(async () => {
      const pages = await Promise.all([0,25,50,75].map(async (offset) => {
        const res = await fetch('/api/search?offset='+offset);
        return (await res.json()).items;
      }));
      return pages.flat().map((product) => product.sku);
    });
    await batch.getByRole('button',{name:/Commande par liste/}).click();
    await batch.locator('#bulk-text').fill(skus.map((sku) => '2 x '+sku).join('\n'));
    await batch.getByRole('button',{name:'Identifier les références',exact:true}).click();
    await batch.getByRole('button',{name:'Sélectionner les SKU exacts (100)',exact:true}).click();
    await batch.getByRole('button',{name:'Ajouter les références choisies',exact:true}).click();
    await check(batch.getByText('100 références',{exact:true}));
    await check(batch.getByText('200 unités',{exact:true}));
    await batch.getByRole('button',{name:'Vérifier la commande',exact:true}).click();
    await batch.getByRole('button',{name:'Confirmer la commande simulée',exact:true}).click();
    await check(batch.getByText(/SIM-.*100 références/));
    const snapshot = await batch.evaluate(async () => (await (await fetch('/api/workspace')).json()).orders[0].lines);
    if (snapshot.length !== 100 || snapshot.some((line) => line.quantity !== 2) ||
        skus.some((sku) => !snapshot.some((line) => line.sku === sku))) throw new Error('Bulk snapshot mismatch');
  } finally {
    await large.close();
  }
  console.log('Desktop, keyboard, persistence, list, bulk, simulated confirmation, mobile and isolated browser context passed.');
}
