import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const python = process.env.PYTHON || 'python3';
for (const suite of ['unit', 'integration', 'security']) {
  console.log(`Git Graph: ${suite}`);
  const result = spawnSync(python, ['-B', '-m', 'unittest', 'discover', '-s', `tests/git-graph/${suite}`, '-v'], {
    cwd: root, stdio: 'inherit', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, timeout: 180000,
  });
  if (result.error) throw result.error;
  if (result.status !== 0) process.exit(result.status || 1);
}
console.log('Git Graph: all package, functional, protocol and security checks passed.');
