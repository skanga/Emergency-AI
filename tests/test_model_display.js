// Model names in the UI come from the catalog; file names remain available in tooltips.
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const source = fs.readFileSync('web/app.js', 'utf8');
const translations = vm.createContext({});
vm.runInContext(source.slice(source.indexOf('  const I18N ='), source.indexOf('  const $ =')) + '\nglobalThis.messages = I18N;', translations);

function element() {
  return {
    children: [], textContent: '', className: '', dataset: {}, attributes: {}, disabled: false,
    classList: {toggle() {}},
    replaceChildren(...children) { this.children = children; },
    append(...children) { this.children.push(...children); },
    appendChild(child) { this.children.push(child); },
    setAttribute(name, value) { this.attributes[name] = value; },
    querySelector() { return this.children[0]; },
  };
}

const nodes = {
  '#chipLlm': element(), '#modelOptions': element(), '#modelState': element(),
  '#modelProgress': element(), '#send': element(),
};
nodes['#chipLlm'].append(element());
const filename = 'Qwen_Qwen3.5-9B-Q4_K_M.gguf';
const model = {file: filename, name: 'Qwen3.5 9B (Q4_K_M)', size_bytes: 6000000000};
const context = vm.createContext({
  modelState: {models: [model], active: filename, enabled: true, phase: 'idle'},
  modelRequest: false, modelMenuSignature: '', modelUnavailable: false,
  modelActionError: null, busy: false, status: {llm: {model: filename}}, lang: 'en',
  $: selector => nodes[selector], document: {createElement: element},
  t: key => translations.messages.en[key] || key,
});
vm.runInContext(source.slice(source.indexOf('  const modelSwitching ='), source.indexOf('  async function loadModels()')), context);
context.renderModels();
assert.equal(nodes['#modelState'].textContent, 'Selected: Qwen3.5 9B (Q4_K_M)');
assert.equal(nodes['#chipLlm'].children[0].textContent, 'AI: Qwen3.5 9B (Q4_K_M)');
assert.equal(nodes['#modelOptions'].children[0].title, filename);
console.log('model display tests passed');
