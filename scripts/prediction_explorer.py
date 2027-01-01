import json
from pathlib import Path


HTML_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>Quad-class prediction explorer</title>
<style>
:root { color-scheme: light; font-family: system-ui, sans-serif; color: #17283b; background: #f1f5f9; }
* { box-sizing: border-box; }
body { margin: 0; }
main { max-width: 1600px; margin: auto; padding: 24px; }
h1 { margin: 0 0 8px; font-size: 1.8rem; }
h2 { margin: 0 0 12px; font-size: 1.1rem; }
p { line-height: 1.5; }
.panel { background: white; border: 1px solid #dce4ed; border-radius: 12px; padding: 20px; margin-bottom: 18px; }
.muted { color: #52657a; font-size: .9rem; }
.legend { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.quad { padding: 12px; border-radius: 8px; border-left: 5px solid; }
.q1 { background: #e5f3ff; border-color: #287bb5; }
.q2 { background: #e6f5ed; border-color: #24835a; }
.q3 { background: #fff2d9; border-color: #bd781a; }
.q4 { background: #ffe7e7; border-color: #b83838; }
.stats { display: flex; flex-wrap: wrap; gap: 20px; margin-top: 14px; }
.stats strong { font-size: 1.2rem; }
.filters { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
label { font-weight: 600; font-size: .9rem; }
select, input { display: block; width: 100%; margin-top: 6px; border: 1px solid #aab9c9; border-radius: 6px; padding: 9px; font: inherit; background: white; color: inherit; }
button { border: 1px solid #aab9c9; border-radius: 6px; padding: 8px 12px; font: inherit; color: inherit; background: white; cursor: pointer; }
button:disabled { cursor: default; opacity: .45; }
button:hover:not(:disabled) { background: #e5eef9; }
:focus-visible { outline: 3px solid #458bc9; outline-offset: 2px; }
.toolbar, .pager { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; margin-top: 16px; }
.pager-controls { display: flex; align-items: center; gap: 8px; }
.pager label { display: flex; align-items: center; gap: 8px; }
.pager input { width: 80px; margin: 0; }
.pager select { width: 90px; margin: 0; }
.table-panel { padding: 0; overflow: hidden; }
.table-scroll { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; table-layout: fixed; min-width: 1050px; }
thead { background: #e8eff7; }
th { font-size: .83rem; text-align: left; padding: 12px 8px; overflow-wrap: anywhere; }
td { vertical-align: top; padding: 14px 8px; border-top: 1px solid #dce4ed; font-size: .88rem; }
tbody tr:nth-child(even) { background: #f8fafc; }
.sentence { white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.55; }
.prediction { text-align: center; font-weight: 700; }
.correct { color: #176e47; }
.incorrect { color: #aa3333; }
.ref-label { border-radius: 5px; display: inline-block; padding: 3px 9px; font-weight: 700; }
.empty { text-align: center; padding: 35px; }
#error { color: #a62121; background: #fff0f0; padding: 12px; border-radius: 6px; }
#error:empty { display: none; }
a { color: #1b66a5; }
@media (max-width: 800px) {
 main { padding: 12px; }
 .legend, .filters { grid-template-columns: repeat(2, minmax(0, 1fr)); }
 table { min-width: 0; table-layout: auto; }
 colgroup, thead { display: none; }
 tbody tr { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); border-top: 2px solid #aab9c9; }
 td { display: block; min-width: 0; border-top: 0; }
 td::before { content: attr(data-label); display: block; color: #52657a; font-size: .75rem; font-weight: 600; margin-bottom: 5px; }
 td.sentence, td.empty { grid-column: 1 / -1; }
 .prediction { text-align: left; }
}
@media (max-width: 450px) { .filters { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<main>
<header class="panel">
 <h1>Quad-class prediction explorer</h1>
 <p class="muted">All test rows, aligned by original test-row position. This self-contained file works offline; no data is sent to external services.</p>
 <h2>Phoenix quad-class meanings</h2>
 <div class="legend">
  <div class="quad q1"><strong>1</strong> &mdash; Verbal cooperation</div>
  <div class="quad q2"><strong>2</strong> &mdash; Material cooperation</div>
  <div class="quad q3"><strong>3</strong> &mdash; Verbal conflict</div>
  <div class="quad q4"><strong>4</strong> &mdash; Material conflict</div>
 </div>
 <p class="muted">Source: Cline Center Historical Phoenix Event Data, Variable Descriptions v1.3.0, PDF page 9 (printed page 7).
 <a href="../Phoenix%20Event%20Data/source/Cline%20Center%20Historical%20Phoenix%20Event%20Data%20-%20Variable%20Descriptions%20-%20v1.3.0.pdf#page=9" target="_blank" rel="noopener noreferrer">Local documentation</a>
 &middot; <a href="https://doi.org/10.13012/B2IDB-0647142_V3" target="_blank" rel="noopener noreferrer">Dataset DOI</a>.
 Class 0 means Neutral and was excluded upstream. <code>max_quad_class</code> is the weak reference label; these IDs are categories, not numeric severity scores.</p>
 <div class="stats">
  <span><strong id="total">Loading</strong> total rows</span>
  <span><strong id="agree-count">Loading</strong> unanimous</span>
  <span><strong id="disagree-count">Loading</strong> disagreements</span>
 </div>
</header>
<section class="panel" aria-labelledby="filter-title">
 <h2 id="filter-title">Filter comparisons</h2>
 <form id="filters">
  <div class="filters">
   <label>Overall model agreement
    <select id="agreement">
     <option value="all">All comparisons</option>
     <option value="agree">All four models agree</option>
     <option value="disagree">Any disagreement</option>
     <option value="2">Exactly 2 distinct predictions</option>
     <option value="3">Exactly 3 distinct predictions</option>
     <option value="4">Exactly 4 distinct predictions</option>
     <option value="shared-error">Unanimous, but incorrect</option>
    </select>
   </label>
   <label>max_quad_class
    <select id="quad">
     <option value="all">All reference classes</option>
     <option value="1">1 - Verbal cooperation</option>
     <option value="2">2 - Material cooperation</option>
     <option value="3">3 - Verbal conflict</option>
     <option value="4">4 - Material conflict</option>
    </select>
   </label>
   <label>Sentence contains<input id="search" type="search" placeholder="Search the full sentence text"></label>
   <label>Pairwise comparison
    <select id="pair-mode"><option value="all">No pairwise filter</option><option value="agree">Selected models agree</option><option value="disagree">Selected models disagree</option></select>
   </label>
   <label>Model A<select id="model-a"></select></label>
   <label>Model B<select id="model-b"></select></label>
  </div>
  <div class="toolbar">
   <span class="muted">Green predictions match the reference; red predictions differ. Sentence text is never shortened.</span>
   <button type="reset">Reset filters</button>
  </div>
 </form>
 <p id="error" role="alert"></p>
 <div class="pager">
  <output id="status" aria-live="polite">Loading comparisons...</output>
  <label>Rows per page<select id="page-size"><option>25</option><option>50</option><option>100</option><option>200</option></select></label>
  <div class="pager-controls">
   <button id="previous" type="button">Previous</button>
   <label>Page<input id="page" type="number" min="1" value="1" aria-label="Page number"></label>
   <span id="page-total"></span>
   <button id="next" type="button">Next</button>
  </div>
 </div>
</section>
<section class="panel table-panel" aria-label="Side-by-side model predictions">
 <div class="table-scroll">
  <table>
   <colgroup><col style="width:5%"><col style="width:47%"><col style="width:8%"><col style="width:8%"><col style="width:8%"><col style="width:8%"><col style="width:8%"><col style="width:4%"><col style="width:4%"></colgroup>
   <thead><tr><th>Test row ID</th><th>Full sentence text</th><th>max_quad_class</th><th>TF-IDF + LinearSVC</th><th>Doc2Vec + Logistic regression</th><th>ConfliBERT</th><th>ModernBERT</th><th>Distinct labels</th><th>Correct models</th></tr></thead>
   <tbody id="comparisons"></tbody>
  </table>
 </div>
</section>
<noscript><p class="panel">Enable JavaScript in your browser to filter and explore the embedded comparisons.</p></noscript>
</main>
<script id="dataset" type="application/json">__COMPARISON_DATA__</script>
<script>
'use strict';
const errorBox = document.getElementById('error');
window.addEventListener('error', event => { errorBox.textContent = `Explorer error: ${event.message}`; });
const rows = JSON.parse(document.getElementById('dataset').textContent);
const modelKeys = ['tfidf_svc', 'doc2vec_logreg', 'confliBERT', 'modernBERT'];
const modelLabels = ['TF-IDF + LinearSVC', 'Doc2Vec + Logistic regression', 'ConfliBERT', 'ModernBERT'];
const meanings = {'1': 'Verbal cooperation', '2': 'Material cooperation', '3': 'Verbal conflict', '4': 'Material conflict'};
const get = id => document.getElementById(id);
for (const id of ['model-a', 'model-b']) {
 modelKeys.forEach((key, index) => {
  const option = document.createElement('option');
  option.value = key; option.textContent = modelLabels[index];
  option.defaultSelected = index === (id === 'model-a' ? 0 : 1);
  get(id).appendChild(option);
 });
}
const searchTexts = rows.map(row => row.sentence_text.toLocaleLowerCase());
let matches = rows;
let currentPage = 1;
let searchTimer;
get('total').textContent = rows.length.toLocaleString();
const unanimous = rows.filter(row => row.n_distinct_predictions === 1).length;
get('agree-count').textContent = unanimous.toLocaleString();
get('disagree-count').textContent = (rows.length - unanimous).toLocaleString();

function render() {
 const size = Number(get('page-size').value);
 const pages = Math.max(1, Math.ceil(matches.length / size));
 currentPage = Math.min(pages, Math.max(1, currentPage));
 const start = (currentPage - 1) * size;
 const visible = matches.slice(start, start + size);
 const fragment = document.createDocumentFragment();
 for (const row of visible) {
  const tr = document.createElement('tr');
  tr.dataset.rowId = row.test_row_id;
  const values = [row.test_row_id, row.sentence_text, row.max_quad_class, ...modelKeys.map(key => row[key]), row.n_distinct_predictions, row.n_correct_models];
  const headings = ['Test row ID', 'Full sentence text', 'max_quad_class', ...modelLabels, 'Distinct labels', 'Correct models'];
  values.forEach((value, index) => {
   const td = document.createElement('td');
   td.dataset.label = headings[index];
   if (index === 1) td.className = 'sentence';
   if (index === 2) {
    const badge = document.createElement('span');
    badge.className = `ref-label q${value}`;
    badge.textContent = value; badge.title = meanings[value];
    td.appendChild(badge);
   } else {
    td.textContent = String(value);
   }
   if (index >= 3 && index <= 6) {
    td.className = `prediction ${value === row.max_quad_class ? 'correct' : 'incorrect'}`;
    td.title = `${meanings[value]}: ${value === row.max_quad_class ? 'matches' : 'differs from'} the reference label`;
   }
   tr.appendChild(td);
  });
  fragment.appendChild(tr);
 }
 if (visible.length === 0) {
  const tr = document.createElement('tr'), td = document.createElement('td');
  td.colSpan = 9; td.className = 'empty'; td.textContent = errorBox.textContent ? 'Resolve the filter error above.' : 'No comparisons match these filters.';
  tr.appendChild(td); fragment.appendChild(tr);
 }
 get('comparisons').replaceChildren(fragment);
 get('status').textContent = matches.length ? `Showing ${(start + 1).toLocaleString()}-${(start + visible.length).toLocaleString()} of ${matches.length.toLocaleString()} matching rows (${rows.length.toLocaleString()} total)` : `0 matching rows (${rows.length.toLocaleString()} total)`;
 get('page').value = currentPage; get('page').max = pages; get('page').disabled = matches.length === 0;
 get('page-total').textContent = `of ${pages.toLocaleString()}`;
 get('previous').disabled = currentPage === 1 || matches.length === 0;
 get('next').disabled = currentPage === pages || matches.length === 0;
}

function filterRows() {
 clearTimeout(searchTimer);
 const agreement = get('agreement').value, quad = get('quad').value;
 const query = get('search').value.trim().toLocaleLowerCase();
 const pairMode = get('pair-mode').value, left = get('model-a').value, right = get('model-b').value;
 errorBox.textContent = '';
 if (pairMode !== 'all' && left === right) {
  errorBox.textContent = 'Choose two different models for a pairwise comparison.';
  matches = [];
 } else {
  matches = rows.filter((row, index) => {
   if (quad !== 'all' && row.max_quad_class !== quad) return false;
   if (query && !searchTexts[index].includes(query)) return false;
   if (agreement === 'agree' && row.n_distinct_predictions !== 1) return false;
   if (agreement === 'disagree' && row.n_distinct_predictions === 1) return false;
   if (['2', '3', '4'].includes(agreement) && row.n_distinct_predictions !== Number(agreement)) return false;
   if (agreement === 'shared-error' && (row.n_distinct_predictions !== 1 || row.n_correct_models !== 0)) return false;
   if (pairMode === 'agree' && row[left] !== row[right]) return false;
   if (pairMode === 'disagree' && row[left] === row[right]) return false;
   return true;
  });
 }
 currentPage = 1; render();
}
for (const id of ['agreement', 'quad', 'pair-mode', 'model-a', 'model-b']) get(id).addEventListener('change', filterRows);
get('search').addEventListener('input', () => { clearTimeout(searchTimer); searchTimer = setTimeout(filterRows, 200); });
get('page-size').addEventListener('change', () => { currentPage = 1; render(); });
get('previous').addEventListener('click', () => { currentPage--; render(); });
get('next').addEventListener('click', () => { currentPage++; render(); });
get('page').addEventListener('change', () => {
 const value = Number(get('page').value);
 if (!Number.isInteger(value) || value < 1 || value > Number(get('page').max)) {
  errorBox.textContent = `Enter a page number from 1 to ${get('page').max}.`;
  get('page').value = currentPage;
  return;
 }
 errorBox.textContent = ''; currentPage = value; render();
});
// Let the browser apply the form's default values before filtering.
get('filters').addEventListener('reset', () => { setTimeout(() => { get('page-size').value = '25'; filterRows(); }, 0); });
get('filters').addEventListener('submit', event => { event.preventDefault(); filterRows(); });
render();
</script>
</body>
</html>
"""


def export_prediction_explorer(comparison, output_path):
    columns = [
        'test_row_id', 'sentence_text', 'max_quad_class',
        'tfidf_svc', 'doc2vec_logreg', 'confliBERT', 'modernBERT',
        'n_distinct_predictions', 'n_correct_models',
    ]
    records = comparison.select(columns).to_dicts()
    if not records:
        raise ValueError('Cannot export an empty comparison dataframe.')
    for index, row in enumerate(records):
        if row['test_row_id'] != index:
            raise ValueError('Comparison rows must preserve complete, zero-based test-row order.')
        if not isinstance(row['sentence_text'], str):
            raise ValueError(f'Test row {index} requires a string sentence.')
        predictions = [row[key] for key in columns[3:7]]
        if any(label not in ['1', '2', '3', '4'] for label in [row['max_quad_class'], *predictions]):
            raise ValueError(f'Test row {index} contains an invalid quad class.')
        if row['n_distinct_predictions'] != len(set(predictions)) or row['n_correct_models'] != sum(label == row['max_quad_class'] for label in predictions):
            raise ValueError(f'Test row {index} has inconsistent agreement or correctness counts.')
    payload = json.dumps(records, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    payload = payload.replace('&', r'\u0026').replace('<', r'\u003c').replace('>', r'\u003e')
    html = HTML_TEMPLATE.replace('__COMPARISON_DATA__', payload)
    output_path = Path(output_path)
    output_path.write_text(html, encoding='utf-8')
    if output_path.read_text(encoding='utf-8') != html:
        raise RuntimeError('Saved HTML explorer does not match the complete generated output.')
    print(f'Saved and verified {output_path}: {len(records):,} complete comparisons; {output_path.stat().st_size:,} bytes.')
    return output_path
