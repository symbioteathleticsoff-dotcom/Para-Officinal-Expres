'use strict';

let conversationId = sessionStorage.getItem('express-conversation');
let retryMessage, recording, clip, transcription;
let intentionFilter = '';
const playbackUrls = new Map();

async function initializeConversation() {
  try {
    await load();
  } catch (error) {
    if (!conversationId || error.status !== 404) throw error;
    conversationId = null;
    await load();
  }
  if (conversationId) return setView('home');
  const recent = state.conversations.find((item) => !item.archived);
  if (recent) await openConversation(recent.id);
  else await createConversation(true);
}

function resetPlayback() {
  for (const url of playbackUrls.values()) URL.revokeObjectURL(url);
  playbackUrls.clear();
}

async function switchConversation(id) {
  stopAudio();
  resetPlayback();
  const previous = conversationId;
  conversationId = id;
  try {
    await load();
  } catch (error) {
    conversationId = previous;
    throw error;
  }
  sessionStorage.setItem('express-conversation', id);
  $('message').value = '';
  resizeMessage();
  $('compose-status').textContent = '';
  retryMessage = undefined;
  intentionFilter = '';
  bulkReview = null;
  $('feedback').replaceChildren();
  renderIntentions();
  setView('home');
}

async function openConversation(id) {
  if (busy) return;
  busy = true;
  try {
    if (id === conversationId) setView('home');
    else await switchConversation(id);
    hideSidebar();
  } catch (error) {
    notify(error.message);
  } finally {
    busy = false;
  }
}

async function createConversation(resumeLegacy = false) {
  if (!state || busy) return;
  busy = true;
  try {
    const {id} = await api('conversations',{action:'create',resume_legacy:resumeLegacy});
    await switchConversation(id);
    $('message').focus();
  } catch (error) {
    notify(error.message);
  } finally {
    busy = false;
  }
}

async function manageConversation(action, id, extra = {}) {
  if (busy) return;
  busy = true;
  try {
    await api('conversations',{action,id,...extra});
    if (action === 'archive' && id === conversationId) {
      const recent = state.conversations.find((item) => !item.archived && item.id !== id);
      await switchConversation(recent?.id || (await api('conversations',{action:'create'})).id);
    } else {
      await load();
    }
    $('dialog').close();
  } catch (error) {
    notify(error.message);
  } finally {
    busy = false;
  }
}

function renderConversation() {
  $('record').hidden = !state.voice_ordering_enabled;
  $('dictate').hidden = !state.voice_ordering_enabled;
  const active = state.conversations?.find((item) => item.id === conversationId);
  $('conversation-title').textContent = active?.title || 'Nouvelle commande';
  $('history').replaceChildren();
  for (const item of (state.conversations || []).filter((row) => !row.archived)) {
    const link = button(item.title,() => openConversation(item.id),'history-link');
    if (item.id === conversationId) link.setAttribute('aria-current','true');
    $('history').append(link);
  }
  const log = $('messages');
  const entries = state.messages || [];
  const tip = $('ordering-tip');
  if (tip.dataset.conversation !== conversationId) {
    tip.dataset.conversation = conversationId || '';
    tip.open = !entries.length;
  }
  $('welcome').hidden = Boolean(entries.length);
  const atEnd = $('transcript').scrollHeight - $('transcript').scrollTop - $('transcript').clientHeight < 100;
  log.replaceChildren();
  for (const message of entries) {
    const customer = make('article',undefined,'turn customer');
    customer.append(make('h3','Vous','visually-hidden'));
    if (message.seconds) {
      customer.append(make('p','Message vocal · '+duration(message.seconds),'audio-caption'));
      const url = playbackUrls.get(message.request);
      if (url) customer.append(audioPlayer(url));
    }
    const content = make('p',message.customer);
    content.dir = 'auto';
    if (message.customer.length > 600 || message.customer.split('\n').length > 10) {
      const details = make('details');
      details.append(make('summary','Voir le message complet'),content);
      customer.append(details);
    } else customer.append(content);
    const assistant = make('article',undefined,'turn assistant');
    assistant.append(make('h3','Para Officinal Express'),make('p',message.assistant));
    const latest = message === entries.at(-1);
    for (const {before,after,name} of message.event.operations || []) {
      if (!before) continue;
      const product = name || before.query;
      if (!product) continue;
      const detail = !after ? product+' · retiré'
        : before.quantity !== after.quantity
          ? product+' · '+(before.quantity ?? '—')+' → '+(after.quantity ?? '—')
          : before.query !== after.query ? product+' → '+after.query : '';
      if (detail) assistant.append(make('p',detail,'product-meta'));
    }
    if (latest && message.event.action === 'review') assistant.append(button('Voir le brouillon',() => showDraft(true)));
    if (latest && message.event.action === 'orders') assistant.append(button('Mes commandes',() => setView('orders')));
    if (latest && message.event.action === 'clear') assistant.append(button('Vider le brouillon',() => confirmClear()));
    for (const product of message.event.items || []) {
      const card = make('div',undefined,'reference-card');
      const photo = cataloguePhoto(product);
      if (photo) card.append(photo);
      card.append(make('strong',product.name));
      if (product.duplicate) card.append(make('small','Réf. '+product.sku));
      card.append(button('Préparer cette référence',() => {
        $('message').value = '1 x '+product.sku;
        resizeMessage();
        $('message').focus();
      }));
      assistant.append(card);
    }
    const visual = (state.intentions || []).find((row) =>
      row.id === message.event.visual_intention && row.candidate_set === message.event.candidate_set);
    if (visual) {
      for (const product of visual.items) {
        const card = make('div',undefined,'reference-card');
        const photo = cataloguePhoto(product,112);
        if (photo) card.append(photo);
        card.append(make('strong',product.name));
        if (visual.visual_supported_skus?.includes(product.sku)) {
          card.append(make('small','Indice vérifié','product-meta'));
        } else if (visual.visual_proposed_skus?.includes(product.sku)) {
          card.append(make('small','Indice photo proposé · à vérifier','product-meta'));
        } else if (visual.visual_unknown_skus?.includes(product.sku)) {
          card.append(make('small','Indice non vérifié','product-meta'));
        }
        const selected = product.sku === visual.suggested;
        card.append(button(selected ? 'Référence proposée' : 'Choisir cette référence',async () => {
          await changeIntentions('visual_choice',[{id:visual.id,candidate_set:visual.candidate_set,sku:product.sku}]);
        }));
        assistant.append(card);
      }
      const quantity = quantityInput(visual.quantity,'Quantité pour la sélection visuelle');
      const save = button('Enregistrer la quantité',() => {
        if (!integer(quantity.value)) return notify('Saisissez une quantité entière entre 1 et 9 999.');
        changeIntentions('quantity',[{id:visual.id,quantity:Number(quantity.value)}]);
      },'subtle');
      if (visual.total > visual.items.length) {
        assistant.append(make('small','D’autres références existent. Précisez le type ou cherchez par format.'));
      }
      assistant.append(quantity,save,button('Aucun de ces produits',() => searchIntention(visual)));
    }
    log.append(customer,assistant);
  }
  if (atEnd) $('transcript').scrollTop = $('transcript').scrollHeight;
}

function confirmClear() {
  const body = openDialog('Vider le brouillon');
  body.append(make('p','Les références et demandes en attente seront retirées de ce brouillon.'),
    button('Vider ce brouillon',async () => {
      if (await changeIntentions('clear')) $('dialog').close();
    },'primary'));
}

function resizeMessage() {
  const field = $('message');
  field.rows = Math.min(7,Math.max(1,field.value.split('\n').reduce(
    (lines,text) => lines + Math.max(1,Math.ceil(text.length / 70)),0
  )));
  $('send').disabled = field.readOnly || !field.value.trim();
}

async function sendMessage(event) {
  event.preventDefault();
  const field = $('message');
  const text = field.value;
  if (!text.trim() || busy || !conversationId || recording || transcription) return;
  if (text.length > 24000) {
    $('compose-status').textContent = 'Ce message dépasse 24 000 caractères. Envoyez votre liste en plusieurs messages.';
    return;
  }
  busy = true;
  field.readOnly = true;
  $('send').disabled = true;
  $('composer').setAttribute('aria-busy','true');
  $('send-label').textContent = 'Envoi…';
  $('compose-status').textContent = 'Lecture de votre message…';
  const key = retryMessage?.text === text ? retryMessage.key : crypto.randomUUID().replaceAll('-','');
  retryMessage = {text,key};
  const fromAudio = clip?.attached ? clip : null;
  try {
    const data = await api('message',{text,request:key,revision:state.revision,seconds:fromAudio?.seconds});
    if (fromAudio) {
      playbackUrls.set(key,fromAudio.url);
      if (playbackUrls.size > 3) {
        const oldest = playbackUrls.keys().next().value;
        URL.revokeObjectURL(playbackUrls.get(oldest));
        playbackUrls.delete(oldest);
      }
      clip = null;
      renderAudio();
    }
    field.value = '';
    $('ordering-tip').open = false;
    resizeMessage();
    retryMessage = undefined;
    $('compose-status').textContent = '';
    applyWorkspace(data);
    $('transcript').scrollTop = $('transcript').scrollHeight;
  } catch (error) {
    if (error.status === 409) await load().catch(() => {});
    $('compose-status').textContent = error.status === 400
      ? 'Vérifiez la saisie. Vous pouvez envoyer jusqu’à 120 lignes de 240 caractères par message.'
      : error.message + ' Votre texte est toujours disponible.';
  } finally {
    field.readOnly = false;
    $('composer').removeAttribute('aria-busy');
    $('send-label').textContent = 'Envoyer';
    resizeMessage();
    busy = false;
    if (view === 'home') field.focus();
  }
}

function intentionStatus(row) {
  if (!row.items.length) return row.brand_suggestion ? 'À confirmer' : 'Introuvable';
  if (reviewQuantity(row) === null) return 'Quantité à préciser';
  if (row.total !== 1 || row.pending || row.review_required) return 'À confirmer';
  return 'Identifiée';
}

async function changeIntentions(action, choices) {
  if (busy) return false;
  busy = true;
  try {
    const updated = await api('intentions',{action,choices,revision:state.revision});
    if (action === 'select') {
      state.revision = updated.revision;
      for (const {id} of choices) {
        const current = state.intentions.find((row) => row.id === id);
        const saved = updated.intentions.find((row) => row.id === id);
        if (current && saved) {
          current.selected_sku = saved.selected_sku;
          current.suggested = saved.suggested;
        }
      }
      state.undo_available = updated.undo_available;
      const undo = $('undo-draft');
      if (undo) undo.hidden = !state.undo_available;
    } else {
      applyWorkspace(updated);
    }
    return true;
  } catch (error) {
    if (error.status === 409) await load().catch(() => {});
    notify(error.message);
    return false;
  } finally {
    busy = false;
  }
}

function renderIntentions() {
  const panel = $('intentions');
  panel.replaceChildren();
  const rows = state.intentions || [];
  if (!rows.length) return refreshConfirmationSummary();
  const header = make('div',undefined,'intention-header');
  const filter = make('select');
  filter.setAttribute('aria-label','Filtrer les demandes');
  const statuses = new Map();
  for (const row of rows) {
    const status = intentionStatus(row);
    statuses.set(status, (statuses.get(status) || 0) + 1);
  }
  for (const status of ['', 'Identifiée','À confirmer','Introuvable','Quantité à préciser']) {
    const count = statuses.get(status);
    filter.append(new Option(status ? status+' ('+(count || 0)+')' : 'Toutes les demandes',status));
  }
  filter.value = intentionFilter;
  filter.addEventListener('change',() => {
    intentionFilter = filter.value;
    for (const item of list.children) item.hidden = !!intentionFilter && item.dataset.status !== intentionFilter;
  });
  header.append(make('h3','Demandes à traiter ('+rows.length+')'),filter);
  const list = make('div',undefined,'intention-list');
  for (const row of rows) {
    const status = intentionStatus(row);
    const item = make('article',undefined,'intention');
    item.dataset.intentionId = row.id;
    item.dataset.status = status;
    item.hidden = !!intentionFilter && status !== intentionFilter;
    const title = make('strong',row.query);
    title.dir = 'auto';
    if (row.brand_suggestion) title.append(make('small','Marque possible · '+row.brand_suggestion,'product-meta'));
    const productsByName = new Map();
    for (const product of row.items) productsByName.set(product.name,(productsByName.get(product.name) || 0) + 1);
    const select = make('select');
    select.setAttribute('aria-label','Référence pour '+row.query);
    const showOptionPhotos = row.items.length > 0 && CSS.supports('appearance','base-select');
    if (showOptionPhotos) {
      select.classList.add('candidate-photo-select');
      const display = make('button');
      display.type = 'button';
      display.append(make('selectedcontent'));
      select.append(display);
    }
    select.append(new Option('Choisir une référence',''));
    for (const product of row.items) {
      const duplicate = product.duplicate || productsByName.get(product.name) > 1;
      const evidence = row.visual_supported_skus?.includes(product.sku) ? ' · Indice vérifié' :
        row.visual_proposed_skus?.includes(product.sku) ? ' · Indice photo proposé' : '';
      const label = product.name+(duplicate ? ' · '+product.sku : '')+evidence;
      const option = new Option(label,product.sku);
      if (showOptionPhotos) {
        const photo = cataloguePhoto(product,36);
        if (photo) photo.alt = '';
        const placeholder = make('span','—','candidate-photo-placeholder');
        placeholder.setAttribute('aria-hidden','true');
        placeholder.title = 'Photo indisponible';
        option.replaceChildren(photo || placeholder,make('span',label));
      }
      select.append(option);
    }
    // Review-only matches still need confirmation, but a sole reference
    // can be shown in the field while the customer reviews the line.
    const sole = row.total === 1 && row.items.length === 1 ? row.items[0] : null;
    if (sole && !sole.duplicate && [null,'clarification'].includes(row.pending) &&
        (!row.visual || row.visual_supported_skus?.includes(sole.sku))) {
      select.value = sole.sku;
    }
    const suggested = row.items.find((product) => product.sku === row.suggested);
    if (suggested && row.candidate_set) select.value = suggested.sku;
    if (Object.hasOwn(row,'selected_sku')) {
      select.value = row.items.some((product) => product.sku === row.selected_sku) ? row.selected_sku : '';
    }
    if (suggested) item.append(make('p','Référence proposée · '+suggested.name,'product-meta'));
    if (row.replaces) item.append(make('p','Remplace '+productFor(row.replaces).name,'product-meta'));
    const reviewedQuantity = reviewQuantity(row);
    const quantity = quantityInput(reviewedQuantity,'Quantité pour '+row.query);
    const enabled = [null,'invalid_quantity','clarification'].includes(row.pending);
    select.disabled = !enabled || !row.items.length;
    select.addEventListener('change',async () => {
      const fields = [...panel.querySelectorAll('[data-intention-id] select:enabled')];
      for (const field of fields) field.disabled = true;
      try {
        if (!(await changeIntentions('select',[{id:row.id,sku:select.value || null}]))) renderIntentions();
      } finally {
        for (const field of fields) field.disabled = false;
        refreshConfirmationSummary();
      }
    });
    quantity.addEventListener('change',() => {
      if (!integer(quantity.value)) {
        quantity.value = reviewedQuantity ?? '';
        notify('Saisissez une quantité entière entre 1 et 9 999.');
      }
      refreshConfirmationSummary();
    });
    quantity.addEventListener('input',refreshConfirmationSummary);
    const actions = make('div',undefined,'intention-actions');
    const saveQuantity = button('OK',() => {
      if (!integer(quantity.value)) return notify('Saisissez une quantité entière entre 1 et 9 999.');
      changeIntentions('quantity',[{id:row.id,quantity:Number(quantity.value)}]);
    },'subtle');
    saveQuantity.setAttribute('aria-label','Enregistrer la quantité pour '+row.query);
    actions.append(quantity,saveQuantity,button('Retirer',() => changeIntentions('remove',[{id:row.id}]),'subtle'));
    if (enabled) {
      actions.append(button(row.items.length > 1 ? 'Aucun de ces produits' : 'Chercher',
        () => searchIntention(row),'subtle'),
        button('Réidentifier',() => changeIntentions('reidentify',[{id:row.id}]),'subtle'));
    }
    item.append(title,make('small',status,'intention-status'));
    if (row.items.length === 1 && !showOptionPhotos) {
      item.append(select);
      const photo = cataloguePhoto(row.items[0],80);
      if (photo) item.append(photo);
    } else if (row.items.length > 1 && !showOptionPhotos) {
      const field = make('div',undefined,'candidate-selection');
      const preview = make('span');
      const updatePreview = () => {
        const product = row.items.find(({sku}) => sku === select.value);
        const photo = product && cataloguePhoto(product,36);
        preview.replaceChildren(...(photo ? [photo] : []));
        preview.hidden = !photo;
      };
      select.addEventListener('change',updatePreview);
      updatePreview();
      field.append(preview,select);
      item.append(field);
    } else {
      item.append(select);
    }
    const stockPrice = make('p',undefined,'product-meta');
    const updateStockPrice = () => {
      stockPrice.textContent = catalogueStockPrice(row.items.find(({sku}) => sku === select.value));
      stockPrice.hidden = !stockPrice.textContent;
    };
    const stockNotice = make('p',undefined,'product-meta warn');
    stockNotice.setAttribute('role','status');
    const updateStockNotice = () => {
      const product = row.items.find(({sku}) => sku === select.value);
      const current = state.cart[select.value] || 0;
      const requested = Number(quantity.value) + (row.replaces ? 0 : current);
      stockNotice.textContent = '';
      if (product?.stock === 0) {
        stockNotice.textContent = 'Stock indisponible pour « ' + product.name + ' ».';
      } else if (Number.isInteger(product?.stock) && requested > product.stock) {
        stockNotice.textContent = 'Le stock disponible pour « ' + product.name + ' » est de ' + product.stock + '.';
      }
      stockNotice.hidden = !stockNotice.textContent;
    };
    select.addEventListener('change',updateStockPrice);
    select.addEventListener('change',updateStockNotice);
    quantity.addEventListener('input',updateStockNotice);
    updateStockPrice();
    updateStockNotice();
    item.append(stockPrice,stockNotice,actions);
    list.append(item);
  }
  panel.append(header,list);
  refreshConfirmationSummary();
}

function selectedIntentions() {
  return Array.from($('intentions').querySelectorAll('[data-intention-id]')).flatMap((item) => {
    const select = item.querySelector('select');
    const quantity = item.querySelector('input[type="number"]');
    return !select.disabled && select.value && integer(quantity.value)
      ? [{id:item.dataset.intentionId,sku:select.value,quantity:Number(quantity.value)}] : [];
  });
}

function searchIntention(row) {
  const body = openDialog('Chercher une référence');
  const label = make('label','Nom ou format');
  const input = make('input',undefined,'field');
  input.value = row.query;
  input.maxLength = 240;
  label.append(input);
  body.append(label,button('Rechercher',async () => {
    if (await changeIntentions('search',[{id:row.id,query:input.value}])) $('dialog').close();
  }));
  input.focus();
}

function showDraft(open = !$('draft-panel').classList.contains('draft-open')) {
  const mobile = matchMedia('(max-width: 900px)').matches;
  const expanded = mobile && open;
  $('draft-panel').classList.toggle('draft-open',expanded);
  $('mobile-cart').setAttribute('aria-expanded',String(expanded));
  $('conversation').inert = expanded;
  $('content').inert = expanded;
  if (expanded || !mobile) {
    $('cart-title').tabIndex = -1;
    $('cart-title').focus({preventScroll:true});
  } else $('mobile-cart').focus({preventScroll:true});
}

function hideSidebar() {
  if (matchMedia('(max-width: 900px)').matches) {
    $('sidebar').classList.remove('sidebar-open');
    $('toggle-sidebar').setAttribute('aria-expanded','false');
  }
}

function duration(seconds) {
  return Math.floor(seconds / 60)+':'+String(seconds % 60).padStart(2,'0');
}

function audioPlayer(url) {
  const player = make('audio');
  player.src = url;
  player.controls = true;
  player.preload = 'metadata';
  player.setAttribute('aria-label','Écouter le message vocal');
  return player;
}

function stopAudio() {
  if (recording) {
    const active = recording;
    recording = null;
    clearInterval(active.timer);
    if (active.recorder?.state === 'recording') active.recorder.stop();
    active.stream?.getTracks().forEach((track) => track.stop());
  }
  transcription?.abort();
  if (clip) URL.revokeObjectURL(clip.url);
  clip = null;
  renderAudio();
}

async function startAudio() {
  if (!state?.voice_ordering_enabled || busy || recording || clip || transcription) return;
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    $('compose-status').textContent = 'Microphone indisponible dans ce navigateur. Vous pouvez écrire votre commande.';
    return;
  }
  const active = {chunks:[]};
  recording = active;
  renderAudio();
  try {
    const stream = await navigator.mediaDevices.getUserMedia({audio:true});
    if (recording !== active || document.hidden) {
      stream.getTracks().forEach((track) => track.stop());
      if (recording === active) stopAudio();
      return;
    }
    active.stream = stream;
    const recorder = new MediaRecorder(stream,{audioBitsPerSecond:64000});
    active.recorder = recorder;
    recorder.ondataavailable = (event) => { if (event.data.size) active.chunks.push(event.data); };
    recorder.onerror = () => {
      if (recording === active) stopAudio();
      $('compose-status').textContent = 'Enregistrement interrompu. Réessayez ou écrivez votre commande.';
    };
    recorder.onstop = () => {
      clearInterval(active.timer);
      stream.getTracks().forEach((track) => track.stop());
      if (recording !== active) return;
      recording = null;
      const blob = new Blob(active.chunks,{type:recorder.mimeType});
      if (blob.size) clip = {blob,url:URL.createObjectURL(blob),seconds:active.seconds};
      renderAudio();
    };
    active.started = performance.now();
    active.seconds = 1;
    recorder.start();
    renderAudio();
    active.timer = setInterval(() => {
      active.seconds = Math.min(300,Math.max(1,Math.floor((performance.now()-active.started)/1000)));
      $('recording-time').textContent = duration(active.seconds);
      if (active.seconds === 300) finishAudio();
    },250);
  } catch (error) {
    if (recording !== active) return;
    stopAudio();
    $('compose-status').textContent = 'Microphone inaccessible. Vérifiez la permission ou écrivez votre commande.';
  }
}

function finishAudio() {
  if (recording?.recorder?.state !== 'recording') return;
  clearInterval(recording.timer);
  recording.recorder.stop();
  recording.stream.getTracks().forEach((track) => track.stop());
}

async function transcribeClip() {
  const active = clip;
  if (!active || transcription) return;
  const controller = new AbortController();
  transcription = controller;
  renderAudio();
  $('compose-status').textContent = 'Transcription locale en cours…';
  try {
    const response = await fetch('/api/transcribe',{
      method:'POST', headers:{'Content-Type':active.blob.type,'X-Express-Conversation':conversationId},
      body:active.blob, signal:controller.signal
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    if (clip !== active) return;
    const field = $('message');
    field.value = [field.value,data.text].filter(Boolean).join('\n');
    active.attached = true;
    resizeMessage();
    $('compose-status').textContent = 'Relisez et corrigez la transcription, puis envoyez votre message.';
    field.focus();
  } catch (error) {
    if (error.name !== 'AbortError') {
      $('compose-status').textContent = error.message + ' Vous pouvez saisir la transcription ici.';
    }
  } finally {
    if (transcription === controller) transcription = null;
    renderAudio();
  }
}

function renderAudio() {
  const target = $('audio-preview');
  if (!target) return;
  target.replaceChildren();
  target.hidden = !recording && !clip;
  $('record').disabled = Boolean(recording || clip);
  if (recording) {
    const status = make('span',recording.recorder ? '● Enregistrement' : 'Autorisation du microphone…');
    status.setAttribute('role','status');
    const time = make('span',duration(recording.seconds || 0));
    time.id = 'recording-time';
    target.append(status,time);
    if (recording.recorder) target.append(button('Arrêter',finishAudio));
    target.append(button('Annuler',stopAudio,'subtle'));
  } else if (clip) {
    target.append(audioPlayer(clip.url),make('span',duration(clip.seconds)));
    if (!state?.transcription_ready && !clip.attached) {
      target.append(make('small','Transcription locale non configurée. Vous pouvez saisir le texte.'));
    }
    if (!clip.attached) {
      const transcribe = button('Transcrire',transcribeClip);
      transcribe.disabled = Boolean(transcription);
      target.append(transcribe,button('Saisir le texte',() => {
        clip.attached = true;
        renderAudio();
        $('message').focus();
      },'subtle'));
    }
    target.append(button('Retirer l’audio',stopAudio,'subtle'));
  }
}

document.addEventListener('DOMContentLoaded',() => {
  $('composer').addEventListener('submit',sendMessage);
  $('insert-ordering-example').addEventListener('click',() => {
    const field = $('message');
    if (field.readOnly) return;
    const separator = field.value && !field.value.endsWith('\n') ? '\n' : '';
    field.setRangeText(separator + $('ordering-example').textContent,field.value.length,field.value.length,'end');
    $('ordering-tip').open = false;
    resizeMessage();
    field.focus();
  });
  $('message').addEventListener('input',resizeMessage);
  $('message').addEventListener('keydown',(event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && !matchMedia('(pointer: coarse)').matches) {
      event.preventDefault();
      $('composer').requestSubmit();
    }
  });
  $('record').addEventListener('click',startAudio);
  $('dictate').addEventListener('click',startAudio);
  $('toggle-sidebar').addEventListener('click',() => {
    const mobile = matchMedia('(max-width: 900px)').matches;
    const expanded = mobile ? $('sidebar').classList.toggle('sidebar-open') :
      !$('sidebar').closest('.layout').classList.toggle('sidebar-collapsed');
    $('toggle-sidebar').setAttribute('aria-expanded',String(expanded));
    if (expanded) $('new-conversation').focus();
  });
  $('conversation-options').addEventListener('click',() => {
    if (!conversationId) return;
    const body = openDialog('Options de la conversation');
    const label = make('label','Nom de la conversation');
    const input = make('input',undefined,'field');
    input.value = $('conversation-title').textContent;
    input.maxLength = 80;
    label.append(input);
    body.append(label,button('Renommer',() => manageConversation('rename',conversationId,{title:input.value})),
      button('Archiver',() => manageConversation('archive',conversationId)));
    input.focus();
  });
  $('account').addEventListener('click',() => {
    hideSidebar();
    const body = openDialog('Profil');
    body.append(button('Mes listes',() => { $('dialog').close(); setView('lists'); }),
      button('Favoris',() => { $('dialog').close(); setView('favorites'); }));
    body.append(make('p','Les conversations sont enregistrées dans cette session locale de test.'));
    if (state?.voice_ordering_enabled) {
      body.append(make('p',state.transcription_ready ? 'Transcription locale configurée.' : 'Transcription locale non configurée.'));
    }
    if (state?.usage_dashboard) {
      const link = make('a','Consulter le suivi des appels IA');
      link.href = '/internal/ai-usage';
      body.append(link);
    }
  });
  $('archives').addEventListener('click',() => {
    const body = openDialog('Conversations archivées');
    const archived = state?.conversations.filter((item) => item.archived) || [];
    if (!archived.length) body.append(make('p','Aucune conversation archivée.'));
    for (const item of archived) {
      const row = make('article',undefined,'reference-card');
      row.append(make('strong',item.title),button('Restaurer',() => manageConversation('restore',item.id)),
        button('Supprimer',() => {
          const confirmation = openDialog('Supprimer cette conversation ?');
          confirmation.append(make('p',item.title),make('p','Le brouillon et les messages seront supprimés.'),
            button('Supprimer définitivement',() => manageConversation('delete',item.id,{confirmed:true})));
        }));
      body.append(row);
    }
    hideSidebar();
  });
  document.addEventListener('visibilitychange',() => {
    if (document.hidden && recording) stopAudio();
  });
  window.addEventListener('pagehide',() => {
    stopAudio();
    resetPlayback();
  });
  document.addEventListener('keydown',(event) => {
    if (event.key !== 'Escape' || $('dialog').open) return;
    if ($('sidebar').classList.contains('sidebar-open')) {
      hideSidebar();
      $('toggle-sidebar').focus();
    } else if ($('draft-panel').classList.contains('draft-open')) showDraft();
  });
});
