'use strict';
const cases = document.getElementById('cases');
const form = document.getElementById('review');
const status = document.getElementById('review-status');
const evidence = document.getElementById('evidence');
const history = document.getElementById('history');
function paragraph(parent,title,value) {
  const node = document.createElement('p');
  const label = document.createElement('strong');
  label.textContent = title+' ';
  node.append(label,String(value));
  parent.append(node);
}
async function json(url,options) {
  const response = await fetch(url,options);
  if (!response.ok) throw Error((await response.json()).error || 'Impossible de charger le cas.');
  return response.json();
}
function render({case:row,events,observed_lines}) {
  evidence.replaceChildren();
  history.replaceChildren();
  paragraph(evidence,'Demande originale',row.input);
  paragraph(evidence,'Attendus',row.items.map((item) =>
    (item.catalogue_name || item.sku)+' · '+(item.quantity ?? '?')).join(' / ') || 'Voir les consignes');
  if (row.directives.length) paragraph(evidence,'Consignes',row.directives.map((item)=>item.source).join(' / '));
  const actual = observed_lines || row.catalogue_candidates;
  paragraph(evidence,'Interprétation et candidats',actual.map((line) =>
    line.query+' · quantité '+(line.quantity ?? '?')+
    (line.pending ? ' · '+line.pending : '')+' → '+
    (line.items.map((item)=>item.name+' · '+item.sku).join(', ') || 'aucun candidat')).join(' / ') ||
    'Aucune observation disponible');
  paragraph(evidence,'Point à vérifier',row.proposed_resolution);
  for (const event of events) {
    if (event.assessment.aliases?.length) {
      paragraph(history,'Noms vérifiés',event.assessment.aliases.join(' / '));
      paragraph(history,'Caractéristiques',event.assessment.identifying_attributes);
    }
    paragraph(history,event.reviewer+' · '+event.decision+' · '+event.created_at,
      event.assessment.meaning+' — '+event.assessment.notes);
  }
}
async function loadCase() {
  if (!cases.value) return;
  form.reset();
  render(await json('/api/fixture-review?case='+encodeURIComponent(cases.value)));
}
function showError(error) { status.textContent = error.message; }
cases.addEventListener('change',() => loadCase().catch(showError));
form.addEventListener('submit',async (event) => {
  event.preventDefault();
  const values = Object.fromEntries(new FormData(form));
  const active = cases.value;
  const token = values.token;
  delete values.token;
  try {
    const data = await json('/api/fixture-review',{method:'POST',headers:{'Content-Type':'application/json','X-Express-Reviewer':token},
      body:JSON.stringify({...values,case:active,quantity:values.quantity ? Number(values.quantity) : null,
        aliases:values.aliases.split(/\r?\n/).map((value)=>value.trim()).filter(Boolean),
        clarification_required:values.clarification_required ? values.clarification_required === 'true' : null,
        candidates:values.candidates.split(',').map((value)=>value.trim()).filter(Boolean)})});
    if (cases.value === active) render(data);
    status.textContent = 'Décision enregistrée.';
  } catch (error) { showError(error); }
});
(async () => {
  await json('/api/workspace');
  const data = await json('/api/fixture-review');
  for (const row of data.cases) cases.append(new Option(row.id+(row.reviewed ? ' · revu' : ''),row.id));
  form.hidden = !data.cases.length;
  if (!data.cases.length) status.textContent = 'Aucun cas chargé.';
  await loadCase();
})().catch(showError);
