// Library search limitations should be plain, actionable, and consistent across rows.
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const source = fs.readFileSync('web/app.js', 'utf8');
const translations = vm.createContext({});
vm.runInContext(source.slice(source.indexOf('  const I18N ='), source.indexOf('  const $ =')) + '\nglobalThis.messages = I18N;', translations);

class Element {
  constructor(tag) { this.tag = tag; this.children = []; this.dataset = {}; this.attributes = {}; this._text = ''; }
  set textContent(value) { this._text = String(value); this.children = []; }
  get textContent() { return this._text + this.children.map(child => child.textContent).join(''); }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = [...children]; this._text = ''; }
  setAttribute(key, value) { this.attributes[key] = value; }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  querySelectorAll(selector) {
    const found = [];
    const visit = node => {
      for (const child of node.children) {
        if (selector === child.tag || selector === '.' + child.className) found.push(child);
        visit(child);
      }
    };
    visit(this);
    return found;
  }
}

function render(books, lang = 'en') {
  const nodes = {
    '#useKiwix': {checked:true}, '#chipKiwix': new Element('div'),
    '#libraryOptions': new Element('div'), '#libraryAll': new Element('input'),
    '#libraryState': new Element('p'),
  };
  nodes['#chipKiwix'].append(new Element('span'));
  const context = vm.createContext({
    status: {kiwix:{books}}, librarySelection: null, libraryMenuSignature: null, lang,
    $: selector => nodes[selector], document: {createElement: tag => new Element(tag)},
    t: key => translations.messages[lang][key] ?? translations.messages.en[key] ?? key,
    retrievalLabel: code => code,
  });
  vm.runInContext(source.slice(source.indexOf('  function libraryBooks('), source.indexOf('  function saveLibraries(')), context);
  context.renderLibraries();
  return nodes['#libraryOptions'];
}

function book(state, overrides = {}) {
  return {name:'zimgit-water_en',title:'Water Treatment Library',lang:'eng',
    served_name:'zimgit-water_en_all_2024-08',content_url:'/content/zimgit-water_en_all_2024-08',
    capabilities:{documents:{state}},...overrides};
}

const messages = {
  partially_indexed:'Some PDF pages aren’t searchable.',
  index_needed:'Search isn’t set up for these PDFs yet.',
  unsupported_index:'This installation can’t search PDFs.',
};
for (const [state, expected] of Object.entries(messages)) {
  const options = render([book(state), book('not_applicable', {name:'wikem_en_all', title:'WikEM [ARCHIVED 2020-06; may be outdated]', lang:'eng'})]);
  const row = options.children[0];
  assert.equal(row.className, 'library-entry', `${state} needs the existing library row plus actions`);
  assert.equal(row.children[0].tag, 'label', 'checkbox remains in its own label');
  assert.equal(row.children[0].querySelector('input').checked, true);
  assert(row.textContent.includes(expected), state);
  assert(row.textContent.includes('English · zimgit-water_en'), state);
  const link = row.querySelector('a');
  assert.equal(link.textContent, 'Open library');
  assert.equal(link.href, '/kiwix/content/zimgit-water_en_all_2024-08');
  assert.equal(link.target, '_blank');
  assert.equal(link.rel, 'noopener');
  assert.equal(link.attributes['aria-label'], 'Open library: Water Treatment Library');
  assert.equal(row.children[0].querySelector('a'), null, 'link must not toggle the checkbox');
  assert(options.children[1].textContent.includes('English · wikem_en_all'), 'unaffected row also uses a language name');
  if (state === 'index_needed') {
    assert(row.textContent.includes('How to enable search'));
    assert(row.textContent.includes('./run.sh index-libraries --libraries zimgit-water_en --prepare-tool'));
    assert(row.textContent.includes('.\\run.bat index-libraries --libraries zimgit-water_en --prepare-tool'));
  }
  if (state === 'unsupported_index') assert(row.textContent.includes('How to repair search'));
}

const withoutLink = render([book('index_needed', {served_name:null,content_url:null})]).children[0];
assert.equal(withoutLink.querySelector('a'), null, 'do not show a dead library link');
const slashLink = render([book('index_needed', {content_url:'/content/zimgit-water_en_all_2024-08/'})]).children[0].querySelector('a');
assert.equal(slashLink.href, '/kiwix/content/zimgit-water_en_all_2024-08/');
const invalidIdentity = render([book('index_needed', {identity_error:true})]).children[0];
assert.equal(invalidIdentity.querySelector('a'), null, 'do not link an invalid archive identity');
const unsafeName = render([book('index_needed', {name:'unsafe;command'})]).children[0];
assert.equal(unsafeName.querySelectorAll('code').length, 0, 'do not create a shell command from an unsafe ID');
assert(render([book('not_applicable', {name:'german',lang:'deu'})]).children[0].textContent.includes('German · german'));

for (const [lang, expected] of Object.entries({
  en:['English','Portuguese','Spanish'],
  pt:['Inglês','Português','Espanhol'],
  es:['Inglés','Portugués','Español'],
})) {
  const options = render([
    book('not_applicable', {name:'english',lang:'eng'}),
    book('not_applicable', {name:'portuguese',lang:'por'}),
    book('not_applicable', {name:'spanish',lang:'spa'}),
  ], lang);
  for (let i = 0; i < expected.length; i++) {
    assert(options.children[i].textContent.includes(expected[i] + ' · '), `${lang}: ${expected[i]}`);
  }
}
for (const [lang, expected] of Object.entries({
  pt:'Algumas páginas PDF não podem ser pesquisadas.',
  es:'Algunas páginas PDF no se pueden buscar.',
})) {
  const row = render([book('partially_indexed')], lang).children[0];
  assert(row.textContent.includes(expected));
  assert.equal(row.querySelector('a').textContent, 'Abrir biblioteca');
}

console.log('library limitation UI tests passed');
