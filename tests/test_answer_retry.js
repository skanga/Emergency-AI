// Failed answers retain one question and retry the same request without duplication.
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync('web/app.js', 'utf8');
const labels = vm.createContext({});
vm.runInContext(source.slice(source.indexOf('  const I18N ='), source.indexOf('  const $ =')) + '\nglobalThis.messages = I18N;', labels);
const block = source.slice(source.indexOf('  function updateChat('), source.indexOf('  // ---------------- sidebar search'));
function element() {
  return {children: [], textContent: '', classList: {remove() {}},
    appendChild(child) { this.children.push(child); }, append(...children) { this.children.push(...children); },
    addEventListener(name, handler) { this[name] = handler; }, setAttribute() {}, remove() {}};
}
async function check(firstFailure) {
  let calls = [], userMessages = 0, resolveRetry;
  const out = element();
  const bubble = {innerHTML: '', children: [], querySelector: () => out,
    appendChild(child) {this.children.push(child);}};
  const message = {querySelector: () => bubble};
  const controls = { '#send': {disabled: false}, '#useKiwix': {checked: true},
    '#answerAnnouncement': {textContent: ''} };
  const context = vm.createContext({
    busy: false, lang: 'en', chatHistory: [{role:'user',content:'Previous question'}],
    librarySelection: ['medical'],
    $: selector => selector === '#welcome' ? null : (controls[selector] ||= {}),
    addMsg: role => {if (role === 'user') userMessages++; return message;},
    modelSwitching: () => false, renderModels: () => {}, renderSources: () => {}, renderRetrieval: () => {},
    esc: text => text, t: key => labels.messages.en[key] || key, md: text => text,
    document: {createElement: element}, TextDecoder, Date, TypeError,
    requestAnimationFrame: () => 1, cancelAnimationFrame: () => {},
    setInterval: () => 1, clearInterval: () => {},
    fetch: async (_url, options) => {
      calls.push(JSON.parse(options.body));
      if (calls.length === 1) {
        if (firstFailure === 'network') throw new TypeError('Failed to fetch');
        return {ok:false,status:503};
      }
      return new Promise(resolve => {resolveRetry = resolve;});
    },
  });
  vm.runInContext(block, context);
  await context.ask('What should I pack?');
  const panel = out.children[0];
  assert.equal(panel.children[0].textContent, firstFailure === 'network'
    ? 'Connection to Emergency AI was lost.' : 'Could not get an answer right now.');
  const retry = panel.children.find(child => child.textContent === 'Try again');
  assert(retry && typeof retry.click === 'function');
  const technical = panel.children.at(-1);
  assert.equal(technical.children[1].textContent, firstFailure === 'network' ? 'Failed to fetch' : 'HTTP 503');
  retry.click();
  retry.click();
  assert.equal(calls.length, 2, 'double click must send one retry');
  assert(bubble.children.at(-1).children[0].textContent.includes('Trying again…'));
  assert.equal(userMessages, 1, 'retry must reuse the existing question bubble');
  assert.deepEqual(calls[0], calls[1], 'retry must use the original request');
  let reads = 0;
  const stream = 'event: token\ndata: "Recovered"\n\nevent: done\ndata: {"mode":"llm","seconds":1,"sources_supplied":false}\n\n';
  resolveRetry({ok:true,body:{getReader:() => ({read:async () => reads++
    ? {done:true} : {done:false,value:Buffer.from(stream)}})}});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(context.chatHistory.length, 3);
  assert.equal(context.chatHistory[2].content, 'Recovered');
}
(async () => {await check('server'); await check('network'); console.log('answer retry tests passed');})()
  .catch(error => {console.error(error);process.exitCode=1;});
