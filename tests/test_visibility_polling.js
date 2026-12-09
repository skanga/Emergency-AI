const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

async function testVisibilityPolling() {
  const source = fs.readFileSync('web/app.js', 'utf8');
  const requests = [];
  const timers = new Map();
  let statusRequests = 0;
  function schedule(callback, delay) {
    timers.set(callback, delay);
    return callback;
  }
  const context = vm.createContext({
    document: {hidden: true}, modelRequest: false, modelSwitching: () => false,
    loadModels: () => new Promise(resolve => requests.push(resolve)),
    loadStatus: () => { statusRequests++; },
    setTimeout: schedule, setInterval: schedule,
    clearTimeout: id => timers.delete(id), clearInterval: id => timers.delete(id),
  });
  vm.runInContext(source.slice(source.indexOf('  let modelPollTimer'), source.indexOf('  async function loadStatus')), context);
  context.updatePolling();
  assert.equal(requests.length, 0);
  assert.equal(statusRequests, 0);
  context.document.hidden = false;
  context.updatePolling();
  context.document.hidden = true;
  context.updatePolling();
  assert.equal(timers.size, 0);
  context.document.hidden = false;
  context.updatePolling();
  assert.equal(statusRequests, 2);
  assert.equal(requests.length, 2);
  for (const resolve of requests) resolve();
  await new Promise(setImmediate);
  assert.deepEqual([...timers.values()].sort((a, b) => a - b), [3000, 20000]);
}

testVisibilityPolling().catch(error => { console.error(error); process.exitCode = 1; });
