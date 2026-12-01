"""Offline integrity and synthetic checks. Never invokes a model or installer."""
from pathlib import Path
import ast
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CURRENT = '1.1.68'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def anchor_slugs(text):
    """GitHub-style heading anchors for a Markdown document, including duplicates."""
    slugs, seen = set(), {}
    fence = False
    for line in text.splitlines():
        if line.lstrip().startswith('```'):
            fence = not fence
            continue
        match = None if fence else re.match(r'^#{1,6}\s+(.*?)\s*#*\s*$', line)
        if not match:
            continue
        title = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', match.group(1)).lower()
        slug = re.sub(r'[^\w\- ]', '', re.sub(r'[`*]', '', title)).replace(' ', '-')
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        slugs.add(slug if count == 0 else f'{slug}-{count}')
    return slugs


def main():
    report = ROOT / '.verification'
    report.mkdir(exist_ok=True)
    manifests = {}
    versions = ('1.1.4', '1.1.5', '1.1.6', '1.1.7', '1.1.8', '1.1.9', '1.1.10', '1.1.11', '1.1.12', '1.1.13', '1.1.14', '1.1.15', '1.1.16', '1.1.17', '1.1.18', '1.1.19', '1.1.20', '1.1.21', '1.1.22', '1.1.23', '1.1.24', '1.1.25', '1.1.26', '1.1.27', '1.1.28', '1.1.29', '1.1.30', '1.1.31', '1.1.32', '1.1.33', '1.1.34', '1.1.35', '1.1.36', '1.1.37', '1.1.38', '1.1.39', '1.1.40', '1.1.41', '1.1.42', '1.1.43', '1.1.44', '1.1.45', '1.1.46', '1.1.47', '1.1.48', '1.1.49', '1.1.50', '1.1.51', '1.1.52', '1.1.53', '1.1.54', '1.1.55', '1.1.56', '1.1.57', '1.1.58', '1.1.59', '1.1.60', '1.1.61', '1.1.62', '1.1.63', '1.1.64', '1.1.65', '1.1.66', '1.1.67', CURRENT)
    unlisted = sorted({p.name for p in (ROOT / 'releases').iterdir() if p.is_dir()} - set(versions))
    require(not unlisted, f'Frozen releases not verified: {", ".join(unlisted)}')
    for version in versions:
        release = ROOT / 'releases' / version
        expected = json.loads((release / 'files.json').read_text(encoding='utf-8'))
        archive = release / 'plugin.zip'
        checksum, name = (release / 'SHA256SUMS').read_text().split()
        require(name == 'plugin.zip' and digest(archive.read_bytes()) == checksum,
                f'{version}: archive checksum mismatch')
        with zipfile.ZipFile(archive) as z:
            require(len(z.namelist()) == len(set(z.namelist())), 'Duplicate ZIP entries')
            require(all(not Path(n).is_absolute() and '..' not in Path(n).parts
                        and '\\' not in n and ':' not in n for n in z.namelist()),
                    'Unsafe ZIP path')
            actual = {n: digest(z.read(n)) for n in z.namelist()}
            require(actual == expected and z.testzip() is None, f'{version}: ZIP file mismatch')
        manifests[version] = expected

    plugin = ROOT / 'plugins/ibm-design-language'
    require(not any(p.is_symlink() for p in plugin.rglob('*')), 'Plugin symlink found')
    actual = {p.relative_to(plugin).as_posix(): digest(p.read_bytes())
              for p in plugin.rglob('*') if p.is_file()}
    require(actual == manifests[CURRENT], 'Plugin differs from frozen release')
    manifest = json.loads((plugin / 'plugin.json').read_text())
    require(manifest['version'] == CURRENT, 'Wrong plugin version')
    definitions = plugin / 'skills/design-ui/references/release-gate-definitions'
    for source in ('release-fixture/src/checks.ts', 'release-fixture/tests/release.spec.ts',
                   'behavior-fixture/src/sequence.ts', 'behavior-fixture/src/driver.ts',
                   'behavior-fixture/src/dom.ts', 'behavior-fixture/tests/behavior.spec.ts'):
        require((definitions / source).read_bytes() == (ROOT / 'tests' / source).read_bytes(),
                f'Packaged gate definition differs from canonical fixture: {source}')
    market = json.loads((ROOT / '.agents/plugins/marketplace.json').read_text())
    require(market['name'] == 'jp-personal' and len(market['plugins']) == 1, 'Marketplace mismatch')
    entry = market['plugins'][0]
    require(entry['name'] == manifest['name'] and entry['source'] == {
        'source': 'local', 'path': './plugins/ibm-design-language'}, 'Marketplace source mismatch')
    claude = json.loads((ROOT / '.claude-plugin/marketplace.json').read_text(encoding='utf-8'))
    require(claude['name'] == 'jp-personal' and len(claude['plugins']) == 1,
            'Claude Code marketplace mismatch')
    entry = claude['plugins'][0]
    require(entry['name'] == manifest['name'] and entry['source'] == './plugins/ibm-design-language'
            and entry['version'] == manifest['version']
            and entry['description'] == manifest['description'],
            'Claude Code marketplace entry differs from plugin.json')
    links = anchors = 0
    for p in plugin.rglob('*.md'):
        for target in re.findall(r'\]\(([^)]+)\)', p.read_text(encoding='utf-8')):
            if '://' in target:
                continue
            path, _, anchor = target.partition('#')
            resolved = (p.parent / path).resolve() if path else p
            if path:
                require(resolved.exists(), f'Broken link: {p}: {target}')
                links += 1
            if anchor and resolved.suffix == '.md':
                require(anchor in anchor_slugs(resolved.read_text(encoding='utf-8')),
                        f'Broken anchor: {p}: {target}')
                anchors += 1
    for p in plugin.rglob('*.json'):
        json.loads(p.read_text(encoding='utf-8'))
    for p in plugin.rglob('*.py'):
        ast.parse(p.read_text(encoding='utf-8-sig'))
    suite = json.loads((plugin / 'skills/design-ui/evals.json').read_text())
    require(len(suite['evals']) == 21 and sum(len(c['assertions']) for c in suite['evals']) == 121,
            'Bundled regression suite changed')
    skill = plugin / 'skills/design-ui'
    spec = importlib.util.spec_from_file_location('ibm_evaluator', skill / 'scripts/evaluate.py')
    evaluator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(evaluator)
    evaluator.validate_suite(suite)
    intake = json.loads((skill / 'evals-intake.json').read_text(encoding='utf-8'))
    evaluator.validate_suite(intake)
    require([c['id'] for c in intake['evals']] == [22, 23, 24]
            and sum(len(c['assertions']) for c in intake['evals']) == 15,
            'Intake guidance suite changed unexpectedly')
    shell_suite = json.loads((skill / 'evals-pattern-shell.json').read_text(encoding='utf-8'))
    evaluator.validate_suite(shell_suite)
    require([c['id'] for c in shell_suite['evals']] == [25, 26, 27, 28]
            and sum(len(c['assertions']) for c in shell_suite['evals']) == 19,
            'Pattern/shell guidance suite changed unexpectedly')
    target_suite = json.loads((skill / 'evals-target-size.json').read_text(encoding='utf-8'))
    evaluator.validate_suite(target_suite)
    require([case['id'] for case in target_suite['evals']] == [29]
            and len(target_suite['evals'][0]['assertions']) == 4,
            'Pointer target size guidance suite changed unexpectedly')
    move_suite = json.loads((skill / 'evals-spatial-move.json').read_text(encoding='utf-8'))
    evaluator.validate_suite(move_suite)
    require([case['id'] for case in move_suite['evals']] == [30],
            'Spatial move review case changed unexpectedly')
    env = dict(os.environ, IBM_EVAL_TEST_TMP=str(report / 'synthetic-temp'))
    tests = subprocess.run([sys.executable, '-B', '-X', 'utf8',
                            str(plugin / 'skills/design-ui/scripts/test_evaluate.py')],
                           cwd=ROOT, env=env, capture_output=True, timeout=120)
    (report / 'synthetic-tests.txt').write_bytes(tests.stdout + tests.stderr)
    require(tests.returncode == 0, 'Synthetic tests failed; see .verification/synthetic-tests.txt')
    result = {'status': 'pass', 'version': CURRENT, 'plugin_files': len(actual),
              'verified_releases': list(manifests), 'local_links': links, 'local_anchors': anchors,
              'synthetic_tests': 'pass', 'model_calls': 0, 'installation_changes': 0}
    (report / 'validation.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
