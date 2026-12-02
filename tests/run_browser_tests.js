const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

function discover(directory) {
  return fs.readdirSync(directory)
    .filter((name) => /^test_.*\.js$/.test(name))
    .sort();
}

function runTests(directory) {
  const names = discover(directory);
  if (names.length === 0) {
    process.stderr.write('No browser tests found.\n');
    return 1;
  }
  let failed = false;
  for (const name of names) {
    process.stdout.write(`Running ${name}\n`);
    const result = spawnSync(process.execPath, [path.join(directory, name)], { stdio: 'inherit' });
    if (result.error || result.status !== 0) {
      process.stderr.write(`${name} failed${result.error ? ': '+result.error.message : ''}.\n`);
      failed = true;
    }
  }
  return failed ? 1 : 0;
}

module.exports = { discover, runTests };

if (require.main === module) {
  process.exitCode = runTests(__dirname);
}
