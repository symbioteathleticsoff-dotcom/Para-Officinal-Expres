'use strict';
const byId = id => document.getElementById(id);
const queue = byId('queue');
const evidence = byId('evidence');
const decision = byId('decision');
const status = byId('review-status');
let associations = [];
const objectUrls = new Set();
let imageController;
let loadId = 0;
let requestId = 0;
let offset = 0;

async function request(path, body, signal) {
  const headers = {'X-Express-Reviewer':byId('review-key').value};
  if (body) headers['Content-Type'] = 'application/json';
  const result = await fetch(path, body ? {method:'POST',headers,body:JSON.stringify(body),signal} : {headers,signal});
  if (!result.ok) throw new Error('Action indisponible ('+result.status+').');
  return result;
}
function line(value) {
  const node = document.createElement('p');
  node.textContent = value;
  evidence.append(node);
}
const photos = byId('comparison');
const attributeNames = {
  volume:'Volume', weight:'Poids', dimension:'Dimensions', concentration:'Concentration',
  spf:'SPF', pack:'Contenu du lot', gauge:'Calibre', variant:'Variante / forme'
};
function node(tag,text) {
  const element = document.createElement(tag);
  element.textContent = text;
  return element;
}
function attributeRows(card, attributes, attributeOptions) {
  const list = document.createElement('dl');
  for (const [key,options] of attributeOptions) {
    const values = attributes[key] || [];
    const term = node('dt',attributeNames[key] || key);
    const detail = node('dd',values.join(', ') || 'Absent du titre');
    if (values.length && options.size > 1) {
      detail.append(' · Valeurs différentes');
      detail.classList.add('comparison-conflict');
    }
    list.append(term,detail);
  }
  card.append(list);
}
function image(card, alt) {
  const img = document.createElement('img');
  img.alt = alt;
  img.width = 240;
  img.height = 200;
  img.className = 'catalogue-photo';
  card.append(img);
  return img;
}
async function showEvidence(card, digest, alt, current, signal) {
  try {
    const blob = await (await request('/api/photo-evidence/'+digest,undefined,signal)).blob();
    if (current !== requestId) return;
    const url = URL.createObjectURL(blob);
    objectUrls.add(url);
    image(card,alt).src = url;
  } catch (error) {
    if (error.name !== 'AbortError' && current === requestId) card.append(node('p','Aperçu indisponible.'));
  }
}
function compare(item,current,signal) {
  const grid = document.createElement('div');
  grid.className = 'photo-comparison';
  const attributeOptions = new Map();
  for (const attributes of [item.attributes,...item.comparisons.map((sibling) => sibling.attributes)]) {
    for (const [key,values] of Object.entries(attributes)) {
      if (!attributeOptions.has(key)) attributeOptions.set(key,new Set());
      attributeOptions.get(key).add(values.join('|'));
    }
  }
  const reference = document.createElement('article');
  reference.append(node('h3','Association à vérifier'),node('p',item.sku+' · '+item.name));
  attributeRows(reference,item.attributes,attributeOptions);
  grid.append(reference);
  const primary = item.photo ? Promise.resolve(image(reference,item.name).src = '/catalogue-photo/'+item.photo+'.jpg') :
    item.previewable === false ?
    Promise.resolve(reference.append(node('p','Illustration conservée en quarantaine.'))) :
    showEvidence(reference,item.hash,'Photo à vérifier pour '+item.name,current,signal);
  for (const sibling of item.comparisons) {
    const card = document.createElement('article');
    card.append(node('h3',sibling.sku === item.sku ? 'Autre photo du même SKU' : sibling.sku+' · '+sibling.name));
    if (sibling.shared) card.append(node('p','Même fichier source que l’association à vérifier.'));
    attributeRows(card,sibling.attributes,attributeOptions);
    if (sibling.photo) {
      const caption = node('p','Photo publiée');
      card.append(caption);
      image(card,'Photo publiée · '+sibling.name).src = '/catalogue-photo/'+sibling.photo+'.jpg';
    } else if (sibling.evidence.length) {
      card.append(node('p','Photo en attente de revue'));
      showEvidence(card,sibling.evidence[0],'Autre photo en attente · '+sibling.name,current,signal);
    } else if (!sibling.shared) {
      card.append(node('p','Aucune photo de comparaison.'));
    }
    grid.append(card);
  }
  photos.append(node('h2',item.family),grid);
  return primary;
}
async function select() {
  const current = ++requestId;
  imageController?.abort();
  imageController = new AbortController();
  const {signal} = imageController;
  evidence.replaceChildren();
  photos.replaceChildren();
  decision.hidden = true;
  for (const url of objectUrls) URL.revokeObjectURL(url);
  objectUrls.clear();
  const item = associations[Number(queue.value)];
  if (!item) return;
  line(item.name+' · '+item.sku);
  line(item.reason+' · '+(item.decision || 'En attente'));
  if (item.related.length) line('Références partageant la photo · '+item.related.join(', '));
  if (item.width) line(item.width+' × '+item.height+' px · '+item.bytes+' octets');
  if (item.visual_proposals) {
    const {packaging_colors,label_region_colors,cap_region_colors,silhouette} = item.visual_proposals;
    const guesses = [packaging_colors,label_region_colors,cap_region_colors].map((region) =>
      (region || []).map((entry) => entry.color).join(', ') || '—');
    line('Propositions locales à vérifier (emballage, étiquette, bouchon) · '+guesses.join(' / '));
    if (silhouette?.possible_types) line('Silhouette proposée · '+silhouette.possible_types.join(', '));
  }
  if (item.ocr_proposals?.length) {
    line('Texte détecté à vérifier · '+item.ocr_proposals.slice(0,40).map((token) => token.text).join(' '));
  }
  await compare(item,current,signal);
  if (current !== requestId) return;
  decision.hidden = false;
  decision.querySelector('[name="approve"]').disabled = item.previewable === false || Boolean(item.photo);
  decision.querySelector('[name="reject"]').disabled = Boolean(item.photo);
  decision.querySelector('[name="attribute"]').disabled = item.previewable === false;
  byId('reason').value = '';
}
async function load() {
  const current = ++loadId;
  const params = new URLSearchParams({offset,status:byId('review-filter').value,
    group:'1',q:byId('photo-search').value,cause:byId('review-cause').value});
  const items = await (await request('/api/photo-review?'+params)).json();
  if (current !== loadId) return;
  associations = items.map((item) => ({
    family:'Associations à vérifier',cause_label:'Revue',attributes:{},comparisons:[],...item
  }));
  const groups = new Map();
  for (const [index,item] of associations.entries()) {
    if (!groups.has(item.family)) {
      const group = document.createElement('optgroup');
      group.label = item.family;
      groups.set(item.family,group);
    }
    groups.get(item.family).append(new Option(item.sku+' · '+item.name+' · '+item.cause_label,index));
  }
  queue.replaceChildren(...groups.values());
  status.textContent = associations.length+' association(s) à examiner ou déjà revues.';
  byId('previous').disabled = offset === 0;
  byId('next').disabled = associations.length < 100;
  await select();
}
function error(err) { status.textContent = err.message; }
byId('load').onclick = () => { offset = 0; load().catch(error); };
byId('queue-search').onsubmit = (event) => { event.preventDefault(); offset = 0; load().catch(error); };
byId('review-filter').onchange = () => { offset = 0; load().catch(error); };
byId('previous').onclick = () => { offset = Math.max(0,offset-100); load().catch(error); };
byId('next').onclick = () => { offset += 100; load().catch(error); };
queue.onchange = () => select().catch(error);
decision.onsubmit = async event => {
  event.preventDefault();
  const item = associations[Number(queue.value)];
  try {
    await request('/api/photo-review',{sku:item.sku, hash:item.hash,
      decision:event.submitter.name, reason:byId('reason').value,
      part:byId('visual-part').value,value:byId('visual-value').value});
    await load();
    status.textContent = 'Décision enregistrée. '+status.textContent;
  } catch (err) { error(err); }
};

function visualValues() {
  const types = {pump:'Pompe',stick:'Stick',bottle:'Flacon',tube:'Tube',jar:'Pot',box:'Boîte',spray:'Spray',pack:'Coffret'};
  const colors = {green:'Vert',blue:'Bleu',red:'Rouge',white:'Blanc',black:'Noir',yellow:'Jaune',pink:'Rose',orange:'Orange'};
  byId('visual-value').replaceChildren(...Object.entries(byId('visual-part').value === 'type' ? types : colors)
    .map(([value,label]) => new Option(label,value)));
}
byId('visual-part').addEventListener('change',visualValues);
visualValues();
