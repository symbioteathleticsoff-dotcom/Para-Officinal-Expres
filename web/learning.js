'use strict';

const get = (id) => document.getElementById(id);
const create = (tag,text) => {
  const node = document.createElement(tag);
  node.textContent = text || '';
  return node;
};
const labels = {
  pending:'En attente', active:'Active', rejected:'Rejetée', disabled:'Désactivée',
  ambiguous:'Ambiguë', alias:'Alias', description:'Description', operation:'Opération',
  global:'Globale', customer:'Privée'
};
const actions = {approve:'Activer', reject:'Rejeter', disable:'Désactiver', ambiguous:'Marquer ambiguë'};
let token = '';

async function request(body) {
  const response = await fetch('/api/learning',{
    method:body ? 'POST' : 'GET',
    headers:{'X-Express-Reviewer':token,'Content-Type':'application/json'},
    body:body ? JSON.stringify(body) : undefined
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Revue indisponible.');
  return data;
}

function render(data) {
  get('learning-content').hidden = false;
  const counts = get('learning-metrics');
  const metrics = {
    learned_match:'Requêtes avec une règle utilisée',
    learned_edit:'Corrections appliquées',
    provider_route_bypassed:'Routages vers un fournisseur évités'
  };
  counts.replaceChildren(
    create('li',data.provider_attempts+' tentatives fournisseur enregistrées'),
    create('li','Économies API en USD non mesurées')
  );
  for (const row of data.counts) counts.append(create('li',
    [labels[row.scope],labels[row.kind],labels[row.status],row.count,row.current ? '' : 'Version antérieure']
      .filter((value) => value !== '').join(' · ')));
  for (const row of data.metrics) counts.append(create('li',
    ({list:'Liste',search:'Recherche',conversation:'Conversation'}[row.entrypoint])+' · '+metrics[row.metric]+' · '+row.count));

  const records = get('learning-records');
  records.replaceChildren();
  if (!data.records.length) records.append(create('p','Aucune règle proposée.'));
  for (const record of data.records) {
    const card = create('details');
    card.className = 'cart-line';
    card.append(create('summary',record.expression+' · '+labels[record.kind]+' · '+labels[record.status]));
    card.append(create('p',(record.product ? record.product.name+' · ' : '')+record.target),
      create('p',labels[record.scope]+' · '+record.observations+' observation(s) · '+record.conflicts+' conflit(s)'));
    if (!record.current) card.append(create('p','Version antérieure du catalogue ou de l’interpréteur.'));
    for (const item of record.evidence) card.append(create('p',
      item.source.startsWith('customer_') ? 'Sélection ou changement client à vérifier' : item.source+' · '+item.reference));
    for (const event of record.history) card.append(create('p',
      [actions[event.action],event.reviewer,event.created_at,event.reason].join(' · ')));
    const form = create('form');
    const label = create('label','Justification');
    const reason = create('input');
    reason.required = true;
    reason.maxLength = 300;
    reason.className = 'field';
    label.append(reason);
    form.append(label);
    const decisions = record.status === 'active' ? ['disable','ambiguous'] :
      record.status === 'pending' ? ['approve','reject','ambiguous'] :
        record.status === 'disabled' ? ['approve','ambiguous'] :
          record.status === 'ambiguous' ? ['disable'] : [];
    for (const action of decisions) {
      const button = create('button',actions[action]);
      button.value = action;
      button.className = 'secondary';
      button.disabled = action === 'approve' && !record.current;
      form.append(button);
    }
    form.addEventListener('submit',(event) => {
      event.preventDefault();
      if (event.submitter) execute({action:event.submitter.value,id:record.id,reason:reason.value});
    });
    if (decisions.length) card.append(form);
    records.append(card);
  }
}

async function execute(body) {
  try {
    render(await request(body));
    get('learning-status').textContent = body ? 'Décision enregistrée.' : 'Revue ouverte.';
  } catch (error) {
    get('learning-status').textContent = error.message;
  }
}

get('review-login').addEventListener('submit',(event) => {
  event.preventDefault();
  token = new FormData(event.target).get('token');
  event.target.reset();
  get('learning-content').hidden = true;
  execute();
});
for (const [id,action] of [['rule-proposal','propose'],['fixture-import','import_fixture']]) {
  get(id).addEventListener('submit',(event) => {
    event.preventDefault();
    execute({action,...Object.fromEntries(new FormData(event.target))});
  });
}
get('rule-proposal').elements.kind.addEventListener('change',(event) => {
  const field = get('target-label');
  field.firstChild.textContent = event.target.value === 'operation' ? 'set, increment ou decrement ' : 'SKU ';
});
