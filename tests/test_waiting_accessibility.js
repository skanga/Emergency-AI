// Check waiting stages, completion announcements, visible labels, and mobile menu focus.
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const source = fs.readFileSync('web/app.js', 'utf8');
const html = fs.readFileSync('web/index.html', 'utf8');
const translations = vm.createContext({});
vm.runInContext(source.slice(source.indexOf('  const I18N ='), source.indexOf('  const $ =')) + '\nglobalThis.messages = I18N;', translations);

function element() {
  return {
    children: [], textContent: '', className: '', attributes: {}, removed: false,
    classList: {remove() {}},
    appendChild(child) { this.children.push(child); },
    append(...children) { this.children.push(...children); },
    setAttribute(name, value) { this.attributes[name] = value; },
    remove() { this.removed = true; },
    addEventListener(name, listener) { this[name] = listener; },
  };
}

async function checkWaiting(completed) {
  let now = 0, tick, stopped = false, finishRead;
  const out = element();
  const bubble = element();
  bubble.querySelector = () => out;
  const message = {querySelector: () => bubble};
  const announcement = element();
  const nodes = {
    '#send': {disabled: false}, '#useKiwix': {checked: true},
    '#chat': {scrollHeight: 100, clientHeight: 100, scrollTop: 0},
    '#answerAnnouncement': announcement,
  };
  const first = 'event: retrieval\ndata: {}\n\nevent: sources\ndata: []\n\n';
  const last = 'event: token\ndata: "An answer"\n\n' + (completed
    ? 'event: done\ndata: {"mode":"llm","seconds":35,"sources_supplied":false}\n\n' : '');
  let reads = 0;
  const context = vm.createContext({
    busy: false, lang: 'en', chatHistory: [], librarySelection: null,
    $: selector => selector === '#welcome' ? null : nodes[selector],
    addMsg: () => message, modelSwitching: () => false,
    renderModels() {}, renderSources() {}, renderRetrieval() {},
    esc: value => value, t: key => translations.messages.en[key] || key, md: value => value,
    document: {createElement: element}, TextDecoder,
    Date: {now: () => now},
    setInterval: callback => {tick = callback; return 42;},
    clearInterval: id => {assert.equal(id, 42); stopped = true;},
    requestAnimationFrame: () => 1, cancelAnimationFrame() {},
    fetch: async () => ({ok:true,body:{getReader: () => ({read: async () => {
      if (reads++ === 0) return {done:false,value:Buffer.from(first)};
      if (reads === 2) return new Promise(resolve => {finishRead = resolve;});
      return {done:true};
    }})}}),
  });
  vm.runInContext(source.slice(source.indexOf('  function updateChat('), source.indexOf('  // ---------------- sidebar search')), context);
  const answer = context.ask('Question');
  const progress = bubble.children.find(child => child.className === 'answer-progress');
  const visibleProgress = () => progress.children.map(child => child.textContent).join('');
  assert(progress, 'waiting message should be visible');
  assert.equal(progress.children[0].attributes.role, 'status');
  assert.equal(progress.children[1].attributes['aria-hidden'], 'true');
  assert.match(visibleProgress(), /Searching offline references… · 0s/);
  await new Promise(resolve => setImmediate(resolve));
  assert.match(visibleProgress(), /Writing your answer…/);
  now = 4000; tick();
  assert.match(visibleProgress(), /4s/);
  now = 35000; tick();
  assert.match(visibleProgress(), /This is taking longer than usual\./);
  finishRead({done:false,value:Buffer.from(last)});
  await answer;
  assert.equal(progress.removed, true, 'waiting message should end');
  assert.equal(stopped, true, 'elapsed timer should stop');
  assert.equal(announcement.textContent, completed ? 'Answer complete.' : '');
}

function checkMenu() {
  const nodes = {};
  function control() {
    const classes = new Set();
    return {attributes: {}, focusCount: 0, classList: {
      add: name => classes.add(name), remove: name => classes.delete(name),
      contains: name => classes.has(name),
    }, setAttribute(name, value) {this.attributes[name] = value;},
      focus() {this.focusCount++;}};
  }
  for (const selector of ['#side','#scrim','#menuBtn','#askBtn']) nodes[selector] = control();
  let onKeydown;
  const context = vm.createContext({$: selector => nodes[selector], document: {
    addEventListener: (name, listener) => {if (name === 'keydown') onKeydown = listener;},
  }});
  vm.runInContext(source.slice(source.indexOf('  function openSide('), source.indexOf('  // ---------------- events')), context);
  context.openSide();
  assert.equal(nodes['#menuBtn'].attributes['aria-expanded'], 'true');
  assert.equal(nodes['#askBtn'].focusCount, 1);
  onKeydown({key:'Escape'});
  assert.equal(nodes['#side'].classList.contains('open'), false);
  assert.equal(nodes['#menuBtn'].attributes['aria-expanded'], 'false');
  assert.equal(nodes['#menuBtn'].focusCount, 1);
}

assert.match(html, /<label[^>]*for="filter"[^>]*>Search the guides<\/label>/);
assert.match(html, /<label[^>]*for="q"[^>]*>Your question<\/label>/);
assert.match(html, /id="menuBtn"[^>]*aria-controls="side"[^>]*aria-expanded="false"/);
assert.match(html, /id="answerAnnouncement"[^>]*aria-live="polite"/);
for (const lang of ['en','pt','es']) {
  for (const key of ['searchingSources','writingAnswer','takingLonger','answerComplete','filterLabel','questionLabel']) {
    assert(translations.messages[lang][key], `${lang} needs ${key}`);
  }
}
(async () => {
  await checkWaiting(true);
  await checkWaiting(false);
  checkMenu();
  console.log('waiting and accessibility tests passed');
})().catch(error => {console.error(error);process.exitCode = 1;});
