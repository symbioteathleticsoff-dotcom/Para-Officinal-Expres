'use strict';
const $ = (id) => document.getElementById(id);
const make = (tag, label, className) => {
  const node = document.createElement(tag);
  if (label !== undefined) node.textContent = label;
  if (className) node.className = className;
  return node;
};
const button = (label, action, css = 'secondary') => {
  const node = make('button', label, css);
  node.type = 'button';
  node.addEventListener('click', action);
  return node;
};
const integer = (value) => /^[0-9]+$/.test(value) && Number(value) >= 1 && Number(value) <= 9999;
const number = new Intl.NumberFormat('fr-MA');
const names = {home:'Nouvelle commande',catalog:'Consultation Produit',orders:'Suivi de commande',promotions:'Promotions',lists:'Mes listes',favorites:'Favoris'};
const products = new Map();
let state, view = 'home', offset = 0, request, timer, feedbackTimer, busy = false;
let currentResults = null, bulkReview = null;
let browseCatalogue = false;

async function api(path, body, signal) {
  const headers = {};
  if (conversationId) headers['X-Express-Conversation'] = conversationId;
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const response = await fetch('/api/' + path, body === undefined ? {signal,headers} : {
    method:'POST', headers, body:JSON.stringify(body), signal
  });
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data.error || 'Service indisponible.');
    error.status = response.status;
    throw error;
  }
  return data;
}
function unavailableStockMessage(detail) {
  const warning = make('span', undefined, 'stock-unavailable');
  warning.append(make('strong', 'Stock indisponible'), detail);
  return warning;
}

function notify(message) {
  const status = $('dialog').open ? $('dialog-status') : $('feedback');
  $('feedback').replaceChildren();
  $('dialog-status').replaceChildren();
  for (const part of message.split(/(Stock indisponible pour « [^»]* »\.)/)) {
    const prefix = 'Stock indisponible';
    status.append(part.startsWith(prefix) ? unavailableStockMessage(part.slice(prefix.length)) : part);
  }
  clearTimeout(feedbackTimer);
  feedbackTimer = setTimeout(() => { status.textContent = ''; }, 6500);
}
async function load() {
  applyWorkspace(await api('workspace'));
}
function applyWorkspace(data) {
  for (const product of Object.values(data.products)) products.set(product.sku, product);
  for (const row of data.intentions || []) {
    for (const product of row.items) products.set(product.sku, product);
  }
  delete data.products;
  state = data;
  renderCart();
  renderConversation();
}
async function update(change) {
  if (!state || busy) {
    notify('Une opération est déjà en cours.');
    return false;
  }
  busy = true;
  $('cart-status').textContent = 'Enregistrement…';
  const next = structuredClone(state);
  try {
    change(next);
    const {orders, messages, intentions, conversations, ...payload} = next;
    const saved = await api('workspace', payload);
    applyWorkspace(saved.products ? saved : {...next, revision:saved.revision, products:{}});
    paintView();
    return true;
  } catch (error) {
    if (error.status === 409) await load().catch(() => {});
    notify(error.message);
    renderCart();
    return false;
  } finally {
    busy = false;
  }
}
function productFor(sku) {
  return products.get(sku) || {sku, name:sku, retired:true};
}
function reviewQuantity(line) {
  return line.quantity ?? (!line.pending && !line.quantity_invalid && !line.quantity_span ? 1 : null);
}

function quantityInput(quantity, label) {
  const input = make('input', undefined, 'qty');
  input.type = 'number';
  input.min = '1';
  input.max = '9999';
  input.step = '1';
  input.inputMode = 'numeric';
  input.value = quantity ?? '';
  input.setAttribute('aria-label', label);
  return input;
}
function addItems(cart, incoming) {
  for (const [sku, quantity] of Object.entries(incoming)) {
    const combined = (Object.hasOwn(cart, sku) ? cart[sku] : 0) + quantity;
    if (combined > 9999) throw new Error('La quantité cumulée dépasse 9 999 unités.');
    Object.defineProperty(cart, sku, {value:combined, enumerable:true, writable:true, configurable:true});
  }
}
const madPrice = new Intl.NumberFormat('fr-MA', {style:'currency', currency:'MAD', currencyDisplay:'code'});
function catalogueStockPrice(product) {
  if (product?.regular_price_centimes === undefined || product.stock === undefined) return '';
  return 'Stock : ' + product.stock + ' · Prix régulier : ' + madPrice.format(product.regular_price_centimes / 100);
}

function renderProduct(product) {
  const row = make('article', undefined, 'result');
  const image = cataloguePhoto(product,52) || make('span','Photo indisponible','product-meta');
  const detail = make('div');
  const name = make('div',product.name,'product-name');
  name.dir = 'auto';
  detail.append(name,make('p','Réf. ' + product.sku,'product-meta'));
  const stockPrice = catalogueStockPrice(product);
  if (stockPrice) detail.append(make('p',stockPrice,'product-meta'));
  if (product.duplicate) detail.append(make('p','Nom identique pour plusieurs références. Vérifiez le SKU.','product-meta warn'));
  if (product.retired) detail.append(make('p','Référence absente du catalogue actif.','product-meta warn'));
  const controls = make('div',undefined,'controls');
  const input = quantityInput(1,'Quantité pour ' + product.sku);
  const toggle = button('☆',async () => {
    if (await update((draft) => {
      draft.favorites = draft.favorites.includes(product.sku)
        ? draft.favorites.filter((sku) => sku !== product.sku) : [...draft.favorites,product.sku];
    })) notify('Favoris enregistrés.');
  },'icon favorite');
  toggle.setAttribute('aria-label','Favori ' + product.sku);
  const favorite = state?.favorites.includes(product.sku) ?? false;
  toggle.setAttribute('aria-pressed',String(favorite));
  toggle.textContent = favorite ? '★' : '☆';
  const add = button('Ajouter',async () => {
    if (!integer(input.value)) return notify('Saisissez une quantité entière entre 1 et 9 999.');
    if (await update((draft) => addItems(draft.cart,{[product.sku]:Number(input.value)}))) {
      notify(product.sku + ' ajouté au brouillon.');
      if (view === 'home' || view === 'catalog') $('search').focus();
    }
  },'primary');
  add.setAttribute('aria-label','Ajouter la référence ' + product.sku);
  add.disabled = input.disabled = toggle.disabled = !!product.retired;
  controls.append(toggle,input,add);
  row.append(image,detail,controls);
  return row;
}
function summary(cart) {
  const amounts = Object.values(cart);
  return [amounts.length, amounts.reduce((total,qty) => total + qty,0)];
}
function renderCart() {
  if (!state) return;
  const [count,units] = summary(state.cart);
  $('mobile-cart').hidden = false;
  const waiting = state.intentions?.length || 0;
  $('draft-panel').classList.toggle('has-draft', count + waiting > 0);
  $('mobile-cart').textContent = 'Brouillon · ' + (count + waiting);
  $('cart-status').textContent = 'Brouillon enregistré sur cet appareil';
  $('cart-lines').replaceChildren();
  const list = make('div',undefined,'cart-list');
  for (const [sku,quantity] of Object.entries(state.cart)) {
    const product = productFor(sku);
    const row = make('div',undefined,'cart-line');
    const photo = cataloguePhoto(product,48);
    if (photo) row.append(photo);
    row.append(make('div',product.name,'product-name'));
    const stockPrice = catalogueStockPrice(product);
    if (stockPrice) row.append(make('p',stockPrice,'product-meta'));
    if (product.duplicate) row.append(make('p','Réf. '+sku,'product-meta'));
    if (product.retired) row.append(make('p','Référence inactive. Retirez-la avant de confirmer.','muted warn'));
    const input = quantityInput(quantity,'Quantité dans le brouillon pour ' + sku);
    input.addEventListener('change',async () => {
      if (!integer(input.value)) {
        input.value = quantity;
        return notify('Saisissez une quantité entière entre 1 et 9 999.');
      }
      if (!(await update((draft) => { draft.cart[sku] = Number(input.value); }))) input.value = quantity;
    });
    const controls = make('div',undefined,'controls');
    controls.append(input,button('Retirer',async () => {
      if (await update((draft) => { delete draft.cart[sku]; })) {
        notify('Référence retirée.');
        $('feedback').append(' ', button('Annuler le retrait',async () => {
          if (await update((draft) => addItems(draft.cart,{[sku]:quantity}))) notify('Référence rétablie.');
        }));
      }
    }));
    row.append(controls);
    list.append(row);
  }
  if (!count && !waiting) {
    const empty = make('div',undefined,'cart-empty');
    empty.append(make('strong','Votre brouillon est vide'),make('p','Vos références validées apparaîtront ici.'));
    list.append(empty);
  }
  $('cart-lines').append(list);
  if (state.bulk || state.bulk_notes?.length) {
    const bulk = button('Reprendre la liste en cours',() => bulkDialog(),'subtle');
    $('cart-lines').append(bulk);
  }
  const foot = make('div',undefined,'cart-footer');
  const totals = make('div',undefined,'cart-summary');
  totals.id = 'confirmation-summary';
  totals.setAttribute('aria-live','polite');
  totals.append(make('span',number.format(count)+' référence'+(count===1?'':'s')),
    make('span',number.format(units)+' unité'+(units===1?'':'s')));
  const review = button('Valider la commande',reviewOrder,'primary');
  review.id = 'validate-order';
  review.setAttribute('aria-describedby','confirmation-summary');
  const hasRetired = Object.keys(state.cart).some((sku) => productFor(sku).retired);
  review.disabled = hasRetired || (!count && !state.intentions?.some((row) => row.items.length));
  foot.append(totals,review);
  $('cart-foot').replaceChildren(foot);
  renderIntentions();
}
function openDialog(title) {
  $('dialog-title').textContent = title;
  $('dialog-status').replaceChildren();
  $('dialog-body').replaceChildren();
  if (!$('dialog').open) $('dialog').showModal();
  return $('dialog-body');
}
function reviewOrder() {
  return validateOrder(selectedIntentions());
}

function showConfirmationSummary(button, description, cart, pending, blocked = false) {
  const [references, units] = summary(cart);
  const count = (value, noun) => number.format(value)+' '+noun+(value === 1 ? '' : 's');
  let total = 0;
  let missingPrice = false;
  for (const [sku, quantity] of Object.entries(cart)) {
    const price = productFor(sku).regular_price_centimes;
    if (Number.isSafeInteger(price)) total += price * quantity;
    else missingPrice = true;
  }
  const price = missingPrice ? 'non disponible' : madPrice.format(total / 100);
  const order = references
    ? count(references,'produit')+' · Qté '+number.format(units)+' · Total '+price
    : 'Choisissez au moins une référence.';
  description.textContent = order + (pending ? ' · '+count(pending,'demande')+' en attente' : '');
  button.disabled = blocked || !references || references > 300 ||
    Object.entries(cart).some(([sku, quantity]) => productFor(sku).retired || !integer(String(quantity)));
}

function refreshConfirmationSummary() {
  const button = $('validate-order');
  if (!button) return;
  const choices = selectedIntentions();
  const selections = new Map(choices.map((choice) => [choice.id,choice]));
  const rows = state.intentions || [];
  const cart = {...state.cart};
  for (const row of rows) {
    if (row.replaces && selections.has(row.id)) delete cart[row.replaces];
  }
  for (const {sku,quantity} of choices) cart[sku] = (cart[sku] || 0) + quantity;
  const pending = rows.filter((row) => !selections.has(row.id));
  const blocked = pending.some((row) => row.replaces);
  showConfirmationSummary(button, $('confirmation-summary'), cart,
    pending.length + (state.bulk_notes?.length || Number(!!state.bulk)), blocked);
  if (blocked) $('confirmation-summary').append(' · Résolvez le remplacement en attente.');
}

async function validateOrder(choices, bulkReview = null) {
  if (busy) return;
  if (!choices.length && !bulkReview && !Object.keys(state.cart).length) {
    return notify('Choisissez une référence et indiquez sa quantité.');
  }
  const selected = new Set(choices.map(({id}) => id));
  const pending = (state.intentions || []).filter((row) => !selected.has(row.id));
  if (pending.some((row) => row.replaces)) {
    return notify('Résolvez ou retirez les remplacements avant de valider.');
  }
  busy = true;
  try {
    const {id} = await api('confirm',{
      revision:state.revision,confirmed:true,choices,pending_choice:'keep',bulk_review:bulkReview
    });
    const body = openDialog('Commande validée');
    body.append(make('p','Commande simulée · '+id));
    if (pending.length || (bulkReview ? bulkReview.notes.length : state.bulk || state.bulk_notes?.length)) {
      body.append(make('p','Les demandes non résolues restent en attente.'));
    }
    await load().catch(() => notify('Commande enregistrée. Rechargez le brouillon pour le mettre à jour.'));
  } catch (error) {
    if (error.status === 409) await load().catch(() => {});
    notify(error.message);
  } finally {
    busy = false;
  }
}
function paintView() {
  if (view === 'home') return;
  const searching = view === 'catalog';
  const results = $('results');
  results.replaceChildren();
  $('pager').replaceChildren();
  $('search-panel').hidden = !searching;
  $('catalog-count').textContent = '';
  const starting = searching && !$('search').value.trim() && !browseCatalogue;
  $('catalog-start').hidden = !starting;
  $('results-head').hidden = starting;
  results.hidden = starting;
  if (starting) return;
  if (!searching) {
    $('results-title').textContent = names[view];
    $('results-caption').textContent = '';
    if (view === 'promotions') {
      results.append(make('p','Aucune promotion disponible.','notice'));
    } else if (view === 'favorites') {
      for (const sku of state?.favorites || []) results.append(renderProduct(productFor(sku)));
    } else if (view === 'lists') {
      for (const item of state?.lists || []) {
        const row = make('div',undefined,'cart-line');
        row.append(make('h3',item.name),make('p',summary(item.cart)[0]+' références','muted'));
        row.append(button('Ajouter la liste',async () => {
          if (await update((draft) => addItems(draft.cart,item.cart))) notify('Liste ajoutée au brouillon.');
        }));
        results.append(row);
      }
    } else {
      for (const order of state?.orders || []) {
        const row = make('div',undefined,'cart-line');
        const detail = make('details');
        detail.append(make('summary',order.id+' · Commande simulée · '+order.lines.length+' références'));
        const lines = make('ul');
        for (const line of order.lines) lines.append(make('li',line.quantity+' × '+line.name+' · '+line.sku));
        detail.append(lines,button('Commander à nouveau',async () => {
          const incoming = Object.fromEntries(order.lines.map((line) => [line.sku,line.quantity]));
          if (await update((draft) => addItems(draft.cart,incoming))) notify('Références ajoutées au brouillon.');
        }));
        row.append(detail);
        results.append(row);
      }
    }
    if (!results.childElementCount) results.append(make('p','Aucun élément enregistré.','notice'));
    return;
  }
  const data = currentResults;
  $('results-title').textContent = $('search').value.trim() ? 'Résultats de recherche' : 'Catalogue';
  $('results-caption').textContent = '';
  if (!data) return results.append(make('p','Recherche en cours…','notice'));
  $('catalog-count').textContent = number.format(data.total)+' référence'+(data.total===1?'':'s');
  if (data.status === 'ambiguous') results.append(make('p','Plusieurs références possibles. Vérifiez le format et le SKU avant d’ajouter.','notice warn'));
  for (const product of data.items) results.append(renderProduct(product));
  if (!data.items.length) results.append(make('p','Aucune référence trouvée. Essayez un SKU, une autre orthographe ou moins de termes.','notice'));
  const page = (direction) => {
    offset += direction * 25;
    search();
    $('results-title').scrollIntoView({block:'nearest'});
  };
  if (offset) $('pager').append(button('Précédent',() => page(-1)));
  if (offset+25 < data.total) $('pager').append(button('Suivant',() => page(1)));
}
async function search() {
  request?.abort();
  if (!$('search').value.trim() && !browseCatalogue) return paintView();
  const controller = new AbortController();
  request = controller;
  currentResults = null;
  paintView();
  try {
    const params = new URLSearchParams({q:$('search').value,offset});
    const data = await api('search?'+params,undefined,controller.signal);
    if (controller !== request) return;
    currentResults = data;
    for (const product of data.items) products.set(product.sku,product);
    paintView();
  } catch (error) {
    if (controller !== request || error.name === 'AbortError') return;
    $('results').replaceChildren(make('p','Recherche indisponible. Modifiez la requête pour réessayer.','notice'));
  }
}
function setView(next) {
  if (view === 'home' && next !== 'home') stopAudio();
  if ($('draft-panel').classList.contains('draft-open')) showDraft();
  view = next;
  $('main').classList.toggle('is-conversation',view === 'home');
  $('main').classList.toggle('is-catalog',view === 'catalog');
  document.body.classList.toggle('catalog-view',view === 'catalog');
  $('conversation').hidden = view !== 'home';
  $('content').hidden = view === 'home';
  for (const node of document.querySelectorAll('.sidebar [data-view]')) {
    if (node.dataset.view === view) node.setAttribute('aria-current','page');
    else node.removeAttribute('aria-current');
  }
  $('title').textContent = $('crumb').textContent = names[view];
  $('subtitle').hidden = view !== 'home';
  if (view === 'catalog') search();
  else {
    request?.abort();
    clearTimeout(timer);
    paintView();
  }
}
function cataloguePhoto(product, size = 96) {
  if (!product.photo) return null;
  const image = make('img',undefined,'catalogue-photo');
  image.src = product.photo;
  image.alt = product.name;
  image.width = image.height = size;
  image.loading = 'lazy';
  return image;
}

function bulkDialog() {
  if (!state || !conversationId || busy) return;
  const body = openDialog('Liste en cours');
  const label = make('label','Produits et quantités en français ou en darija');
  label.htmlFor = 'bulk-text';
  const input = make('textarea');
  input.id = 'bulk-text';
  input.placeholder = 'Salam, bghit 5 lotions Cystiphane, w zid lia 3 huiles lavantes Uriage 1 litre';
  input.value = state.bulk;
  input.maxLength = 24000;
  input.dir = 'auto';
  const actions = make('div',undefined,'dialog-actions');
  const results = make('div');
  const analyze = button('Identifier les références',async () => {
    if (!input.value.trim()) return notify('Saisissez au moins une demande.');
    const text = input.value;
    const scope = conversationId;
    analyze.disabled = true;
    try {
      if (!(await update((draft) => {
        if (draft.bulk !== text) draft.bulk_notes = [];
        draft.bulk = text;
      }))) return;
      const {lines,review_receipt,fallback} = await api('interpret',{text});
      if (scope !== conversationId || input.value !== text || !input.isConnected || !$('dialog').open) return;
      if (fallback) notify('Analyse locale utilisée. Vérifiez les références proposées.');
      const notes = [...(state.bulk_notes || [])];
      for (const line of lines) {
        const index = notes.findIndex((note) => note.source === line.original);
        if (index >= 0) {
          const [note] = notes.splice(index,1);
          line.paused = note.paused;
          line.quantity = note.quantity;
        }
      }
      bulkReview = {text,lines,scope,receipt:review_receipt};
      renderBulk(lines,results,input,analyze);
    } catch (error) {
      notify(error.message);
    } finally {
      analyze.disabled = false;
    }
  },'primary');
  actions.append(analyze,button('Enregistrer la saisie',async () => {
    if (await update((draft) => {
      if (draft.bulk !== input.value) draft.bulk_notes = [];
      draft.bulk = input.value;
      if (bulkReview && bulkReview.scope === conversationId && bulkReview.text === input.value) draft.bulk_notes = bulkNotes(bulkReview.lines);
    })) notify('Saisie enregistrée.');
  }));
  input.addEventListener('input',() => { results.replaceChildren(); bulkReview = null; });
  body.append(label,input,actions,results);
  if (bulkReview && bulkReview.scope === conversationId && bulkReview.text === input.value) renderBulk(bulkReview.lines,results,input,analyze);
}
function bulkNotes(lines) {
  return lines.map((line) => ({
    source:line.original, quantity:integer(String(line.quantity)) ? line.quantity : null,
    paused:Boolean(line.paused)
  }));
}
function bulkSource(lines) {
  return lines.flatMap((line) => [line.original,...(line.edits || []).map((edit) => edit.source)]).join('\n');
}
function manualBulkSearch(container, label, onChoose) {
  const query = make('input',undefined,'field');
  query.setAttribute('aria-label',label);
  query.placeholder = 'Nom, format ou SKU';
  query.maxLength = 240;
  const results = make('div',undefined,'bulk-manual-results');
  const run = async () => {
    const text = query.value.trim();
    if (!text) return;
    results.textContent = 'Recherche…';
    try {
      const matches = await api('search?bulk_manual=1&q='+encodeURIComponent(text));
      if (query.value.trim() !== text || !container.isConnected) {
        results.replaceChildren();
        return;
      }
      results.replaceChildren();
      for (const product of matches.items) {
        const choice = button(product.name+' · '+product.sku,() => {
          onChoose(product);
          const photo = cataloguePhoto(product,64);
          results.replaceChildren(make('p','Référence choisie. Vérifiez la quantité avant ajout.'));
          if (photo) results.prepend(photo);
        });
        const photo = cataloguePhoto(product,64);
        if (photo) {
          photo.alt = '';
          choice.prepend(photo);
        }
        results.append(choice);
      }
      if (!matches.items.length) results.textContent = 'Aucune référence trouvée.';
    } catch (error) { results.textContent = error.message; }
  };
  query.addEventListener('keydown',(event) => {
    if (event.key === 'Enter') { event.preventDefault(); run(); }
  });
  container.append(query,button('Rechercher',run),results);
  query.focus();
}
function renderBulk(lines, target, input, analyze) {
  const scope = conversationId;
  target.replaceChildren();
  const groups = new Map();
  const selections = [];
  const sync = async (remaining, change) => {
    if (scope !== conversationId) {
      notify('La conversation a changé. Rouvrez la liste.');
      return false;
    }
    if (!(await update((draft) => {
      if (change) change(draft);
      draft.bulk = bulkSource(remaining);
      draft.bulk_notes = bulkNotes(remaining);
    }))) return false;
    input.value = state.bulk;
    bulkReview = null;
    target.replaceChildren();
    if (remaining.length) analyze.click();
    return true;
  };
  lines.forEach((line,index) => {
    const reviewedQuantity = reviewQuantity(line);
    const valid = integer(String(reviewedQuantity));
    const unique = !line.pending && !line.paused && !line.review_required &&
      line.total === 1 && line.items.length === 1;
    const group = !line.items.length && !line.pending && !line.brand_suggestion ? 'Références introuvables'
      : !valid && line.items.length && !line.pending && !line.paused ? 'Quantités à confirmer'
      : !unique ? 'Références à préciser' : 'Références identifiées';
    if (!groups.has(group)) {
      const section = make('section',undefined,'bulk-group');
      const title = make('h3');
      section.append(title);
      groups.set(group,{section,title,count:0});
      target.append(section);
    }
    const section = groups.get(group);
    section.title.textContent = group+' ('+(++section.count)+')';
    const row = make('div',undefined,'bulk-line');
    row.dataset.sourceIndex = String(index);
    const heading = make('strong',line.original);
    heading.dir = 'auto';
    const select = make('select');
    select.setAttribute('aria-label','Référence pour la ligne '+(index+1));
    select.append(new Option(line.paused ? 'Mise de côté' :
      line.pending ? 'À préciser avant ajout' : 'Choisir une référence',''));
    select.disabled = Boolean(line.pending || line.paused);
    for (const product of line.items) {
      products.set(product.sku,product);
      select.append(new Option(product.name+' · '+product.sku,product.sku));
    }
    if (unique) select.value = line.items[0].sku;
    if (line.manualSku && !select.disabled) select.value = line.manualSku;
    const qty = quantityInput(valid ? reviewedQuantity : null,'Quantité de la ligne '+(index+1));
    qty.disabled = ['cancelled','rejected','information','exclusion'].includes(line.pending);
    qty.addEventListener('input',() => { line.quantity = integer(qty.value) ? Number(qty.value) : null; });
    const fields = make('div',undefined,'bulk-fields');
    fields.append(select,qty);
    row.append(heading);
    if (line.brand_suggestion) row.append(make('p','Marque possible · '+line.brand_suggestion,'product-meta'));
    row.append(fields);
    if (line.items.length > 1 || line.items.some(product => product.photo)) {
      const candidates = make('ul',undefined,'bulk-candidates');
      const displayed = line.items.slice(0,8);
      const vocabulary = displayed.map((product) => new Set(product.name.toLowerCase().split(/\s+/)));
      for (const product of displayed) {
        const item = make('li');
        const photo = cataloguePhoto(product,80);
        if (photo) item.append(photo);
        for (const token of product.name.split(/(\s+)/)) {
          if (token.trim() && !vocabulary.every((set)=>set.has(token.toLowerCase()))) {
            item.append(make('mark',token));
          } else item.append(token);
        }
        item.append(' · '+product.sku);
        if (product.visual_match) item.append(make('small','Indice vérifié','product-meta'));
        else if (product.visual_compatibility === 'proposed') item.append(make('small','Indice photo proposé · à vérifier','product-meta'));
        else if (product.visual_compatibility === 'unknown') item.append(make('small','Indice non vérifié','product-meta'));
        if (!select.disabled) item.append(button('Choisir cette référence',() => {
          select.value = product.sku;
          select.dispatchEvent(new Event('change'));
        },'subtle'));
        candidates.append(item);
      }
      row.append(candidates);
    }
    if (!qty.disabled) {
      const actions = make('div',undefined,'bulk-row-actions');
      if (!line.pending && !line.paused) {
        const manual = make('div',undefined,'bulk-manual');
        actions.append(button(unique ? 'Remplacer la référence' : 'Chercher une référence',() => {
          manual.replaceChildren();
          manualBulkSearch(manual,'Rechercher pour la ligne '+(index+1),(product) => {
            products.set(product.sku,product);
            if (!Array.from(select.options).some((option) => option.value === product.sku)) {
              select.append(new Option(product.name+' · '+product.sku,product.sku));
            }
            line.items = [...line.items.filter((item)=>item.sku!==product.sku),product];
            line.manualSku = select.value = product.sku;
            line.manualProof = product.manual_proof;
            select.dispatchEvent(new Event('change',{bubbles:true}));
          });
        }));
        row.append(manual);
      }
      actions.append(button(line.paused ? 'Reprendre' : 'Mettre de côté',async () => {
        const previous = line.paused;
        line.paused = !line.paused;
        if (!(await sync(lines))) line.paused = previous;
      }));
      actions.append(button('Retirer la demande',async () => {
        if (await sync(lines.filter((entry)=>entry!==line))) notify('Demande retirée de la liste.');
      }));
      row.append(actions);
    }
    section.section.append(row);
    selections.push({select,qty,line});
  });
  const bulkSelected = () => selections.filter(({select,qty}) => !select.disabled && select.value && integer(qty.value));
  const validate = button('Valider la commande',async () => {
    if (scope !== conversationId) return notify('La conversation a changé. Rouvrez la liste.');
    const picked = bulkSelected();
    if (!picked.length) return notify('Choisissez une référence et indiquez sa quantité.');
    const remaining = selections.filter((entry)=>!picked.includes(entry)).map(({line})=>line);
    await validateOrder([],{
      receipt:bulkReview.receipt,notes:bulkNotes(remaining),
      choices:picked.map((entry) => ({
        line:selections.indexOf(entry),sku:entry.select.value,quantity:Number(entry.qty.value),
        manual_proof:entry.line.manualSku === entry.select.value ? entry.line.manualProof : undefined
      }))
    });
  },'primary');
  if (lines.length) {
    const description = make('p',undefined,'product-meta');
    description.id = 'bulk-confirmation-summary';
    description.setAttribute('aria-live','polite');
    validate.setAttribute('aria-describedby',description.id);
    const refresh = () => {
      const picked = bulkSelected();
      const cart = {...state.cart};
      for (const {select,qty} of picked) cart[select.value] = (cart[select.value] || 0) + Number(qty.value);
      showConfirmationSummary(validate, description, cart, selections.length - picked.length + (state.intentions?.length || 0));
      validate.disabled ||= !picked.length;
    };
    for (const {select,qty} of selections) {
      select.addEventListener('change',refresh);
      qty.addEventListener('input',refresh);
    }
    refresh();
    target.append(description,validate);
  }
}
for (const node of document.querySelectorAll('[data-view]')) {
  node.addEventListener('click',() => {
    hideSidebar();
    if (node.id === 'new-conversation') createConversation();
    else setView(node.dataset.view);
  });
}
$('account-shortcut').addEventListener('click',() => $('account').click());
$('order-entry').addEventListener('click',() => {
  hideSidebar();
  setView('home');
  $('message').focus();
});
$('theme-switch').addEventListener('click',(event) => {
  const enabled = document.body.classList.toggle('dark-dashboard');
  event.currentTarget.setAttribute('aria-checked',String(enabled));
});
$('browse-catalog').addEventListener('click',() => {
  browseCatalogue = true;
  offset = 0;
  search();
});
$('search').addEventListener('input',() => {
  browseCatalogue = false;
  request?.abort();
  request = null;
  currentResults = null;
  paintView();
  clearTimeout(timer);
  offset = 0;
  timer = setTimeout(search,160);
});
$('search').addEventListener('keydown',(event) => {
  if (event.key === 'ArrowDown') {
    const first = $('results').querySelector('.qty');
    if (first) { event.preventDefault(); first.focus(); }
  }
  if (event.key === 'Enter') {
    clearTimeout(timer);
    search();
  }
});
document.addEventListener('keydown',(event) => {
  if (event.key === '/' && !event.altKey && !event.ctrlKey && !event.metaKey &&
      !$('dialog').open && !event.target.closest('input,textarea,select,[contenteditable]') &&
      !$('search-panel').hidden) {
    event.preventDefault();
    $('search').focus();
  }
});
$('close-dialog').addEventListener('click',() => $('dialog').close());
$('voice').addEventListener('click',() => { setView('home'); startAudio(); });
$('help').addEventListener('click',() => {
  const body = openDialog('Aide à la commande');
  body.append(make('p','Recherchez un produit ou un SKU. Appuyez sur / pour accéder à la recherche. Vérifiez le SKU lorsque plusieurs références portent le même nom.'));
  body.append(make('p','Les stocks et les prix affichés proviennent du dernier export disponible. Les commandes sont simulées.'));
});
$('mobile-cart').addEventListener('click',() => showDraft());
initializeConversation().then(() => {
  $('main').inert = false;
}).catch(() => notify('Espace de test indisponible. Rechargez cette page.'));
