"""Validación reproducible del corpus documental F3.9.1; no invoca MCP ni red."""

from pathlib import Path
import importlib.util
import json
import re
import subprocess

import argparse
import analyze_evidence

parser = argparse.ArgumentParser(description='Comprobaciones documentales offline de F3.9.1')
parser.add_argument('directory', type=Path, help='Carpeta local privada de exportaciones')
args = parser.parse_args()
root = Path(__file__).resolve().parents[2]
analysis = analyze_evidence.analyze(args.directory)
files = [root / p for p in ['README.md', 'docs/PLAN.md', 'docs/ARCHITECTURE.md',
                           'docs/DECISIONS.md', 'experiments/README.md', 'CHANGELOG.md']]
files += list((root / 'docs/experiments').glob('*.md'))
links = 0
for path in files:
    text = path.read_text()
    assert text.count('```') % 2 == 0, path
    text = re.sub(r'```.*?```', '', text, flags=re.S)
    for target in re.findall(r'(?<!!)\[[^\]]*\]\(([^)]+)\)', text):
        if re.match(r'[a-z]+:', target):
            continue
        target = target.split('#')[0]
        if target:
            assert (path.parent / target).exists(), (path, target)
            links += 1
print('Enlaces internos existentes:', links, '; Markdown comprobado:', len(files), 'ficheros.')

report = (root / 'docs/experiments/F3_MCP_EVALUATION.md').read_text()
manifest = (root / 'docs/experiments/F3_EVIDENCE_MANIFEST.md').read_text()
requests = (root / 'docs/experiments/F3_MCP_REQUESTS.md').read_text()
findings = (root / 'docs/experiments/F3_FINDINGS.md').read_text()
reqs = (root / 'docs/experiments/F3_BACKEND_REQUIREMENTS.md').read_text()
counts = analysis['counts']
expected = {'files': 17, 'sessions': 3, 'raw_operations': 321, 'unique_operations': 67,
            'raw_tool_calls': 152, 'unique_tool_calls': 32, 'functional_error_calls': 11,
            'mcp_error_calls': 0, 'communication_error_calls': 0, 'truncated_calls': 1}
assert all(counts[k] == v for k, v in expected.items())
assert all(c['equivalent_channels'] == 2 and c['isError'] == c['result_isError'] is False
           for c in analysis['calls'])
for f in analysis['files']:
    line = next(line for line in manifest.splitlines() if f['name'] in line and f['sha256'] in line)
    assert str(f['bytes']) in line and f['saved_at_utc'] in line
    assert f['official_commit'] in manifest and f['explorer_version'] in manifest
for name, metrics in analysis['metrics_by_tool'].items():
    row = next(line for line in report.splitlines() if line.startswith('| ' + name + ' |'))
    assert '| ' + str(metrics['n']) + ' |' in row
    for field in ['min_seconds', 'median_seconds', 'max_seconds', 'sum_seconds']:
        assert f"{metrics[field]:.6f}".replace('.', ',') in row, (name, field)

labels = {sid: f'S{i+1}' for i, sid in enumerate(analysis['session_metadata'])}
for call in analysis['calls']:
    anchor = labels[call['session_id']] + '-op' + str(call['operation_index'])
    body = requests.split('### ' + anchor + '\n', 1)[1].split('### ', 1)[0]
    command = re.search(r'\ncall (\S+) (.+)\n', body)
    assert command[1] == call['tool']
    assert json.loads(command[2]) == call['arguments']['arguments']
assert len(re.findall(r'^### S\d-op\d+$', requests, re.M)) == 32
ids = re.findall(r'\| (F3F-\d+) \|', findings)
assert len(ids) == len(set(ids)) == 36
req_ids = set(re.findall(r'\| (R-\d+|REC-\d+|O-\d+) \|', reqs))
assert len(req_ids) == 25
for identifier in re.findall(r'\b(?:R|O)-\d+\b', findings):
    assert identifier in req_ids, identifier

def call(label, index):
    return next(c for c in analysis['calls'] if labels[c['session_id']] == label and c['operation_index'] == index)

temporal = call('S1', 13)['tables'][0]
assert temporal['reported_total_observations'] == 1
assert temporal['series_count'] == 1 and temporal['temporal_observations'] == 13
dates = [d['Fecha'][:10] for d in temporal['series'][0]['Data']]
assert dates == sorted(set(dates), reverse=True)
for point in temporal['series'][0]['Data']:
    assert f"{int(point['Valor']):,}".replace(',', '.') in report
assert call('S2',15)['tables'][0]['series'][0]['Data'][0]['Valor'] == 7230432
totals = call('S2', 11)['tables'][0]['series']
sexes = call('S2', 13)['tables'][0]['series']
for total in totals:
    territory = next(m['Id'] for m in total['MetaData'] if m['Variable']['Id'] == 70)
    matches = [s for s in sexes if any(m['Id'] == territory and m['Variable']['Id'] == 70 for m in s['MetaData'])]
    assert len(matches) == 2
    assert sum(s['Data'][0]['Valor'] for s in matches) == total['Data'][0]['Valor']
exp8 = [call('S2', i) for i in [25,27,29,31,33]]
assert f"{sum(c['duration_seconds'] for c in exp8):.6f}".replace('.', ',') in report
assert call('S2', 33)['tables'][1]['series'][0]['Data'][0]['Valor'] == 9.11
assert not subprocess.run(['git','ls-files','exportaciones','TEMP','*.json'], cwd=root,
                          capture_output=True, text=True, check=True).stdout.strip()
print('Inventario, 32 peticiones, 36 hallazgos, 25 requisitos/recomendaciones/optimizaciones y métricas: coherentes.')

# Comprobaciones de los mecanismos nuevos de análisis, sin invocar MCP.
spec = importlib.util.spec_from_file_location('f3_analysis', root / 'docs/experiments/analyze_evidence.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
payload, n = module.payload_of({'structuredContent': {'result':'{"a":1}'},
                              'content':[{'type':'text','text':'{"a":1}'}]})
assert payload == {'a':1} and n == 2
try:
    module.payload_of({'structuredContent': {'result':'{"a":1}'},
                       'content':[{'type':'text','text':'{"a":2}'}]})
except ValueError:
    pass
else:
    raise AssertionError('No detectó canales divergentes')
print('Analizador: canales equivalentes deserializados y divergencias rechazadas; sin dependencias o red.')
