// Guide search must show current query state, even when requests overlap or fail.
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync('web/app.js', 'utf8');
const start = source.indexOf('  // ---------------- sidebar search ----------------');
const end = source.indexOf('  // ---------------- language ----------------', start);
assert(start >= 0 && end > start);
const translations = vm.createContext({});
vm.runInContext(source.slice(source.indexOf('  const I18N ='), source.indexOf('  const $ =')) + '\n globalThis.messages = I18N;', translations);
const box = {innerHTML: '<a>Old bleeding result</a>'};
const pending = [];
let scheduled;
const context = vm.createContext({
  $: () => box,
  lang: 'en',
  t: key => translations.messages.en[key] || key,
  esc: value => value,
  api: path => new Promise((resolve, reject) => pending.push({path, resolve, reject})),
  setTimeout: fn => {scheduled = fn; return 1;},
  clearTimeout: () => {},
  encodeURIComponent,
});
vm.runInContext(source.slice(start, end), context);
const tick = () => { const fn = scheduled; scheduled = null; fn(); };
const flush = async () => { await Promise.resolve(); await Promise.resolve(); };
(async () => {
  context.queueSideSearch('shelter');
  assert(!box.innerHTML.includes('bleeding'), 'old results must vanish on input, before debounce');
  assert(box.innerHTML.includes('Searching the guides'), 'loading state must be visible immediately');
  tick();
  assert(pending[0].path.includes('shelter'));
  context.queueSideSearch('water');
  assert(box.innerHTML.includes('Searching the guides'));
  tick();
  pending[0].resolve([{doc_id:'old',anchor:'',section:'Stale shelter result',doc_title:'old'}]);
  await flush();
  assert(!box.innerHTML.includes('Stale shelter result'), 'late response must not replace current results');
  pending[1].reject(new Error('network down'));
  await flush();
  assert(box.innerHTML.includes('Could not search. Try again.'));
  assert(box.innerHTML.includes('Retry search'));
  assert(!box.innerHTML.includes('Stale shelter result'));
  context.queueSideSearch('water');
  tick();
  pending[2].resolve([{doc_id:'water',anchor:'clean',section:'Clean water',doc_title:'Water'}]);
  await flush();
  assert(box.innerHTML.includes('Clean water'));
  context.queueSideSearch('older');
  tick();
  context.queueSideSearch('newer');
  tick();
  pending[4].resolve([{doc_id:'new',anchor:'',section:'Newer result',doc_title:'Guide'}]);
  await flush();
  pending[3].reject(new Error('old request failed'));
  await flush();
  assert(box.innerHTML.includes('Newer result'), 'older failure must not replace current results');
  assert(!box.innerHTML.includes('Could not search'));
  context.queueSideSearch('no-match');
  tick();
  pending[5].resolve([]);
  await flush();
  assert(box.innerHTML.includes('No matching guides. Try a different search.'));
  assert(!box.innerHTML.includes('Nothing found.'));
  assert.equal(translations.messages.pt.noResults, 'Nenhum guia correspondente. Tente outra busca.');
  assert.equal(translations.messages.es.noResults, 'No hay guías que coincidan. Prueba otra búsqueda.');
  context.queueSideSearch('');
  assert.equal(box.innerHTML, '');
  pending[2].resolve([]);
  console.log('guide search loading tests passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
