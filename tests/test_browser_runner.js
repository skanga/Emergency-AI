const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const { discover, runTests } = require('./run_browser_tests.js');

function withoutExpectedFailureOutput(run) {
  const stdout = process.stdout.write;
  const stderr = process.stderr.write;
  process.stdout.write = () => true;
  process.stderr.write = () => true;
  try {
    return run();
  } finally {
    process.stdout.write = stdout;
    process.stderr.write = stderr;
  }
}

const current = discover(__dirname);
for (const name of ['test_model_display.js', 'test_chat_rendering.js', 'test_retrieval_ui.js']) {
  assert(current.includes(name), `${name} was omitted`);
}

const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'emergency-browser-tests-'));
try {
  fs.writeFileSync(path.join(directory, 'test_b.js'), 'process.exit(0);\n');
  fs.writeFileSync(path.join(directory, 'test_a.js'), 'process.exit(0);\n');
  assert.deepEqual(discover(directory), ['test_a.js', 'test_b.js']);
  assert.equal(withoutExpectedFailureOutput(() => runTests(directory)), 0);

  fs.writeFileSync(path.join(directory, 'test_b.js'), 'process.exit(7);\n');
  assert.notEqual(withoutExpectedFailureOutput(() => runTests(directory)), 0);

  fs.rmSync(path.join(directory, 'test_a.js'));
  fs.rmSync(path.join(directory, 'test_b.js'));
  assert.notEqual(withoutExpectedFailureOutput(() => runTests(directory)), 0);
} finally {
  fs.rmSync(directory, { recursive: true, force: true });
}
