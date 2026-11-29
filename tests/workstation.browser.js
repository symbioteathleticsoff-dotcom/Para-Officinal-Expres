async (page) => {
  const origin = new URL(page.url()).origin;
  const check = async (locator) => locator.waitFor({state:'visible'});
  const clicks = (name) => page.getByRole('button',{name,exact:true});
  await page.setViewportSize({width:1440,height:900});
  await page.goto(origin + '/');
  await clicks('Consultation Produit').click();
  await clicks('Parcourir le catalogue').click();
  await check(page.getByText('16.159 références',{exact:true}));
  if (process.env.EXPRESS_WORKSTATION_DESKTOP) await page.screenshot({path:process.env.EXPRESS_WORKSTATION_DESKTOP});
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
  await check(page.getByText(/1 produit · Qté 4 · Total/));
  await page.reload();
  await check(page.getByText(/1 produit · Qté 4 · Total/));
  if (await clicks('Enregistrer comme liste').count()) throw new Error('Unexpected save-list button');
  await page.locator('#new-conversation').click();
  await page.getByRole('button',{name:/Commande par liste/}).click();
  await page.locator('#bulk-text').fill('3 sabon novobac zid chi 2 vaseline baume a levre nature\n2 x 116696\nproduit introuvable xyzzy');
  await clicks('Identifier les références').click();
  const novobac = page.getByLabel('Référence pour la ligne 1',{exact:true});
  const vaseline = page.getByLabel('Référence pour la ligne 2',{exact:true});
  await check(novobac);
  if (await novobac.inputValue() !== '2102' || await vaseline.inputValue() !== '' ||
      await page.getByLabel('Référence pour la ligne 3',{exact:true}).inputValue() !== '116696') {
    throw new Error('Expected singleton preselection and no ambiguous preselection');
  }
  await page.getByRole('dialog').getByRole('button',{name:'Valider la commande',exact:true}).click();
  await check(page.getByRole('heading',{name:'Commande validée',exact:true}));
  await check(page.getByRole('dialog').getByText(/Commande simulée · SIM-/));
  await check(page.getByRole('dialog').getByText('Les demandes non résolues restent en attente.',{exact:true}));
  await clicks('Fermer').click();
  await check(page.getByText(/Choisissez au moins une référence/));
  await page.setViewportSize({width:390,height:844});
  await page.getByRole('button',{name:/Afficher ou masquer le menu/}).click();
  await page.locator('#new-conversation').click();
  await check(page.getByRole('heading',{name:'Que souhaitez-vous commander ?'}));
  if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)) throw new Error('Page overflow');
  await check(page.getByRole('button',{name:'Brouillon · 0',exact:true}));
  await page.locator('#feedback').filter({hasText:'Commande simulée'}).waitFor({state:'hidden'});
  if (process.env.EXPRESS_WORKSTATION_MOBILE) await page.screenshot({path:process.env.EXPRESS_WORKSTATION_MOBILE});
  const other = await page.context().browser().newContext();
  try {
    const second = await other.newPage();
    await second.goto(origin + '/');
    await second.getByRole('button',{name:'Suivi de commande',exact:true}).click();
    await second.getByText('Aucun élément enregistré.',{exact:true}).waitFor();
    if (await second.getByText(/SIM-.*Commande simulée/).count()) throw new Error('Workspace leak');
  } finally {
    await other.close();
  }
  const large = await page.context().browser().newContext();
  try {
    const batch = await large.newPage();
    await batch.goto(origin + '/');
    await check(batch.getByRole('heading',{name:'Que souhaitez-vous commander ?'}));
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
    await check(batch.getByLabel('Référence pour la ligne 100',{exact:true}));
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
