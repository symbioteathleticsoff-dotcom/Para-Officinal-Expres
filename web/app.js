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
const names = {home:'Nouvelle commande',catalog:'Catalogue',orders:'Mes commandes',lists:'Mes listes',favorites:'Favoris'};
const products = new Map();
let state, view = 'home', offset = 0, request, timer, feedbackTimer, busy = false;
let currentResults = null, bulkReview = null, recognition = null;

async function api(path, body, signal) {
  const response = await fetch('/api/' + path, body === undefined ? {signal} : {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body), signal
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Service indisponible.');
  return data;
}
function notify(message) {
  const status = $('dialog').open ? $('dialog-status') : $('feedback');
  $('feedback').replaceChildren();
  $('dialog-status').replaceChildren();
  status.textContent = message;
  clearTimeout(feedbackTimer);
  feedbackTimer = setTimeout(() => { status.textContent = ''; }, 6500);
}
async function load() {
  const data = await api('workspace');
  for (const product of Object.values(data.products)) products.set(product.sku, product);
  delete data.products;
  state = data;
  renderCart();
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
    const {orders, ...payload} = next;
    const saved = await api('workspace', payload);
    state = {...next, revision:saved.revision};
    renderCart();
    paintView();
    return true;
  } catch (error) {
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
function renderProduct(product) {
  const row = make('article', undefined, 'result');
  const image = make('span','▧','product-icon');
  image.setAttribute('aria-hidden','true');
  const detail = make('div');
  const name = make('div',product.name,'product-name');
  name.dir = 'auto';
  detail.append(name,make('p','Réf. ' + product.sku,'product-meta'));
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
  $('mobile-cart').textContent = 'Brouillon · ' + count;
  $('cart-status').textContent = 'Brouillon enregistré sur cet appareil';
  $('cart-lines').replaceChildren();
  const list = make('div',undefined,'cart-list');
  for (const [sku,quantity] of Object.entries(state.cart)) {
    const product = productFor(sku);
    const row = make('div',undefined,'cart-line');
    row.append(make('div',product.name,'product-name'),make('p','Réf. '+sku,'product-meta'));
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
  if (!count) {
    const empty = make('div',undefined,'cart-empty');
    empty.append(make('strong','Votre brouillon est vide'),make('p','Ajoutez une référence depuis le catalogue ou une liste.'));
    list.append(empty);
  }
  $('cart-lines').append(list);
  const foot = make('div',undefined,'cart-footer');
  const totals = make('div',undefined,'cart-summary');
  totals.append(make('span',number.format(count)+' référence'+(count===1?'':'s')),
    make('span',number.format(units)+' unité'+(units===1?'':'s')));
  const review = button('Vérifier la commande',reviewOrder,'primary');
  const save = button('Enregistrer comme liste',saveList);
  review.disabled = save.disabled = count === 0 || Object.keys(state.cart).some((sku) => productFor(sku).retired);
  foot.append(totals,review,save);
  $('cart-foot').replaceChildren(foot);
}
function openDialog(title) {
  $('dialog-title').textContent = title;
  $('dialog-status').replaceChildren();
  $('dialog-body').replaceChildren();
  if (!$('dialog').open) $('dialog').showModal();
  return $('dialog-body');
}
function reviewOrder() {
  if (busy) return notify('Patientez pendant l’enregistrement du brouillon.');
  const body = openDialog('Vérifier la commande');
  const revision = state.revision;
  body.append(make('p','Cette confirmation crée une commande simulée dans votre espace de test.'));
  const list = make('ul');
  for (const [sku,qty] of Object.entries(state.cart)) list.append(make('li',qty+' × '+productFor(sku).name+' · '+sku));
  const confirm = button('Confirmer la commande simulée',async () => {
    if (busy) return;
    confirm.disabled = true;
    busy = true;
    try {
      const {id} = await api('confirm',{revision,confirmed:true});
      await load();
      $('dialog').close();
      setView('orders');
      notify('Commande simulée enregistrée · '+id);
    } catch (error) {
      notify(error.message);
      confirm.disabled = false;
    } finally {
      busy = false;
    }
  },'primary');
  body.append(list,confirm);
}
function saveList() {
  const body = openDialog('Enregistrer comme liste');
  const label = make('label','Nom de la liste ');
  const input = make('input',undefined,'field');
  input.maxLength = 80;
  label.append(input);
  const actions = make('div',undefined,'dialog-actions');
  actions.append(button('Enregistrer la liste',async () => {
    const name = input.value.trim();
    if (!name) return notify('Saisissez un nom de liste.');
    if (await update((draft) => { draft.lists.push({name,cart:structuredClone(draft.cart)}); })) {
      $('dialog').close();
      notify('Liste enregistrée.');
    }
  },'primary'));
  body.append(label,actions);
  input.focus();
}
function paintView() {
  const searching = view === 'home' || view === 'catalog';
  const results = $('results');
  results.replaceChildren();
  $('pager').replaceChildren();
  $('search-panel').hidden = !searching;
  $('catalog-count').textContent = '';
  if (!searching) {
    $('results-title').textContent = names[view];
    $('results-caption').textContent = '';
    if (view === 'favorites') {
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
  $('results-caption').textContent = 'Prix et disponibilités non renseignés';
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
  view = next;
  for (const node of document.querySelectorAll('[data-view]')) {
    if (node.dataset.view === view) node.setAttribute('aria-current','page');
    else node.removeAttribute('aria-current');
  }
  $('title').textContent = $('crumb').textContent = names[view];
  $('subtitle').hidden = view !== 'home';
  if (view === 'home' || view === 'catalog') search();
  else {
    request?.abort();
    clearTimeout(timer);
    paintView();
  }
}
function bulkDialog(voice = false) {
  if (!state) return;
  const body = openDialog(voice ? 'Dicter ma commande' : 'Commande par liste');
  const label = make('label','Produits et quantités, une demande par ligne');
  label.htmlFor = 'bulk-text';
  const input = make('textarea');
  input.id = 'bulk-text';
  input.placeholder = '5 Cystiphane lotion\nHuile lavante Uriage 1 L x 3';
  input.value = state.bulk;
  input.maxLength = 24000;
  input.dir = 'auto';
  const actions = make('div',undefined,'dialog-actions');
  const results = make('div');
  const analyze = button('Identifier les références',async () => {
    if (!input.value.trim()) return notify('Saisissez au moins une demande.');
    const text = input.value;
    analyze.disabled = true;
    try {
      if (!(await update((draft) => { draft.bulk = text; }))) return;
      const {lines} = await api('interpret',{text});
      if (input.value !== text || !input.isConnected || !$('dialog').open) return;
      bulkReview = {text,lines};
      renderBulk(lines,results,input);
    } catch (error) {
      notify(error.message);
    } finally {
      analyze.disabled = false;
    }
  },'primary');
  if (voice) {
    const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
    const status = make('p',Speech
      ? 'La reconnaissance vocale de votre navigateur peut envoyer l’audio à son service. Relisez la transcription avant de rechercher.'
      : 'La dictée est indisponible dans ce navigateur. Vous pouvez saisir ou coller une transcription.','notice');
    body.append(status);
    if (Speech) {
      const stop = button('Arrêter',() => recognition?.stop());
      stop.disabled = true;
      const start = button('Commencer à dicter',() => {
        const recording = new Speech();
        recording.lang = 'fr-MA';
        recording.continuous = true;
        recording.onstart = () => {
          status.textContent = 'Microphone actif';
          start.disabled = true;
          stop.disabled = false;
        };
        recording.onresult = (event) => {
          if (recognition !== recording || !$('dialog').open) return;
          for (let i=event.resultIndex;i<event.results.length;i++) {
            if (event.results[i].isFinal) input.value += (input.value ? '\n' : '')+event.results[i][0].transcript.trim();
          }
          input.dispatchEvent(new Event('input'));
        };
        recording.onerror = () => { status.textContent = 'Transcription indisponible. Vous pouvez modifier le texte.'; };
        recording.onend = () => {
          if (recognition === recording) recognition = null;
          if (status.textContent === 'Microphone actif') status.textContent = 'Microphone arrêté';
          start.disabled = false;
          stop.disabled = true;
        };
        recognition = recording;
        try { recording.start(); } catch { status.textContent = 'Impossible d’activer le microphone.'; }
      });
      actions.append(start,stop,button('Annuler la dictée',() => {
        recognition?.abort();
        recognition = null;
        status.textContent = 'Dictée annulée.';
      }));
    }
  }
  actions.append(analyze,button('Enregistrer la saisie',async () => {
    if (await update((draft) => { draft.bulk = input.value; })) notify('Saisie enregistrée.');
  }));
  input.addEventListener('input',() => { results.replaceChildren(); bulkReview = null; });
  body.append(label,input,actions,results);
  if (bulkReview?.text === input.value) renderBulk(bulkReview.lines,results,input);
}
function renderBulk(lines, target, input) {
  target.replaceChildren();
  target.append(make('p','Choisissez chaque référence à ajouter. Les SKU répétés sont cumulés.','notice'));
  const selections = lines.map((line,index) => {
    const row = make('div',undefined,'bulk-line');
    const heading = make('strong',line.original);
    heading.dir = 'auto';
    const select = make('select');
    select.setAttribute('aria-label','Référence pour la ligne '+(index+1));
    select.append(new Option(line.items.length ? 'Choisir une référence' : 'Référence introuvable',''));
    for (const product of line.items) {
      products.set(product.sku,product);
      select.append(new Option(product.name+' · '+product.sku,product.sku));
    }
    const valid = line.quantity !== null && integer(String(line.quantity));
    const qty = quantityInput(valid ? line.quantity : null,'Quantité de la ligne '+(index+1));
    const fields = make('div',undefined,'bulk-fields');
    fields.append(select,qty);
    row.append(heading,fields);
    if (!valid) row.append(make('p','Quantité à préciser','muted warn'));
    if (line.status === 'ambiguous') row.append(make('p','Plusieurs références possibles','muted warn'));
    if (line.total > line.items.length) row.append(make('p','Précisez la demande pour afficher d’autres références.','muted'));
    target.append(row);
    return {select,qty,line};
  });
  const exactLines = selections.filter(({line,qty}) => line.status === 'exact' && integer(qty.value));
  if (exactLines.length > 1) target.prepend(button('Sélectionner les SKU exacts (' + exactLines.length + ')',() => {
    for (const {select,line} of exactLines) select.value = line.items[0].sku;
  }));
  target.append(button('Ajouter les références choisies',async () => {
    const picked = selections.filter(({select}) => select.value);
    if (!picked.length) return notify('Choisissez au moins une référence.');
    if (picked.some(({qty}) => !integer(qty.value))) return notify('Vérifiez la quantité de chaque référence choisie.');
    const unresolved = selections.filter(({select}) => !select.value);
    if (await update((draft) => {
      for (const {select,qty} of picked) addItems(draft.cart,{[select.value]:Number(qty.value)});
      draft.bulk = unresolved.map(({line}) => line.original).join('\n');
    })) {
      input.value = state.bulk;
      bulkReview = {text:input.value,lines:unresolved.map(({line}) => line)};
      if (unresolved.length) renderBulk(bulkReview.lines,target,input);
      else $('dialog').close();
      notify(picked.length+' ligne(s) ajoutée(s) au brouillon.');
    }
  },'primary'));
}
for (const node of document.querySelectorAll('[data-view]')) node.addEventListener('click',() => setView(node.dataset.view));
$('search').addEventListener('input',() => {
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
$('dialog').addEventListener('close',() => { recognition?.abort(); recognition = null; });
$('bulk').addEventListener('click',() => bulkDialog());
$('voice').addEventListener('click',() => bulkDialog(true));
$('help').addEventListener('click',() => {
  const body = openDialog('Aide à la commande');
  body.append(make('p','Recherchez un produit ou un SKU. Appuyez sur / pour accéder à la recherche. Vérifiez le SKU lorsque plusieurs références portent le même nom.'));
  body.append(make('p','Les prix et les stocks ne sont pas inclus dans ce catalogue de test. Les commandes confirmées sont enregistrées localement.'));
});
$('mobile-cart').addEventListener('click',() => {
  $('cart-title').tabIndex = -1;
  $('cart-title').focus();
  $('cart-title').scrollIntoView({block:'start'});
});
load().then(search).catch(() => notify('Espace de test indisponible. Rechargez cette page.'));
