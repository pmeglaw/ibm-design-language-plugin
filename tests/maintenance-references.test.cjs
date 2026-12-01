const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { stage } = require('../scripts/prepare_seat_evaluation.cjs');

const repo = path.resolve(__dirname, '..');

function read(file) {
  return fs.readFileSync(path.join(repo, file), 'utf8');
}

function paragraphs(file, heading) {
  const sections = read(file).replaceAll('\r\n', '\n').split(/^## /m);
  const section = sections.find(text => text.startsWith(heading + '\n'));
  assert.ok(section, `Missing ${heading} in ${file}`);
  return section.slice(heading.length).trim().split(/\n\s*\n/);
}

test('current shell recipe names the framework and Carbon versions installed by the fixture', () => {
  const recipe = 'plugins/ibm-design-language/skills/design-ui/references/nextjs-shell.md';
  const [current] = paragraphs(recipe, 'Framework and package contract');
  const { packages } = JSON.parse(read('tests/nextjs-shell/package-lock.json'));
  const names = { 'Next.js': 'next', React: 'react', '@carbon/react': '@carbon/react',
    '@carbon/styles': '@carbon/styles', '@carbon/icons-react': '@carbon/icons-react' };
  const pairs = [...current.matchAll(/(Next\.js|React|@carbon\/[\w-]+)`?\s+(\d+\.\d+\.\d+(?:-[\w.-]+)?)/g)];
  const documented = Object.fromEntries(pairs.map(([, label, version]) => [label, version]));
  const installed = Object.fromEntries(Object.entries(names).map(([label, name]) =>
    [label, packages['node_modules/' + name].version]));
  assert.deepEqual(documented, installed);
});

test('current Seat Planner method lists the skill entry points actually staged', t => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'seat-method-'));
  t.after(() => fs.rmSync(temp, { recursive: true, force: true }));
  const output = path.join(temp, 'stage');
  stage(repo, output);
  const bundle = path.join(output, 'bundle');
  const staged = fs.readdirSync(bundle).filter(name => fs.existsSync(path.join(bundle, name, 'SKILL.md')));
  const method = paragraphs('docs/SEAT-PLANNER-EVALUATION.md', 'Method and limits');
  const inventory = method.find(paragraph => paragraph.includes('`design-ui`'));
  assert.ok(inventory, 'The current method must identify the staged skills');
  const documented = [...inventory.matchAll(/`([\w-]+)`/g)].map(match => match[1]);
  assert.deepEqual(documented.sort(), staged.sort());
});
