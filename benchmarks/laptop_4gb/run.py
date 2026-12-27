"""Run the benchmark sequence, one model per subprocess (GPU memory is released when each exits).
Failures are logged to results/failures.json and the run continues with independent steps.

Usage: python run.py [step-prefix ...]      e.g. python run.py asr embeddings
       SILMA_PYTHON=<path to silma venv python> enables the SILMA step.
"""
import os, subprocess, sys
from pathlib import Path
from common import HERE, log_failure

PY = sys.executable
STEPS = [('diagnostics', 'startup', [PY, 'diagnostics/startup.py'])]
STEPS += [('vision', k, [PY, 'vision/experiment.py', k]) for k in ('dino', 'mobile', 'eff')]
STEPS += [('classification', k, [PY, 'classification/experiment.py', k]) for k in ('dino', 'mobile', 'eff')]
STEPS += [('tts', k, [PY, 'tts/experiment.py', k]) for k in ('ar', 'en')]
STEPS += [('asr', k, [PY, 'asr/experiment.py', k]) for k in ('base', 'small', 'qasr')]
if os.environ.get('SILMA_PYTHON'):
    STEPS += [('tts', 'silma', [os.environ['SILMA_PYTHON'], 'tts/silma_experiment.py'])]
STEPS += [('embeddings', k, [PY, 'embeddings/experiment.py', k]) for k in ('e5', 'mini', 'qembed')]
STEPS += [('reports', 'charts', [PY, 'reports/make_report.py'])]

only = sys.argv[1:]
for group, key, cmd in STEPS:
    if only and not any(group.startswith(o) for o in only):
        continue
    print(f'=== {group} {key}', flush=True)
    p = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, encoding='utf8', errors='replace')
    print(p.stdout[-3000:], flush=True)
    if p.returncode:
        print(p.stderr[-3000:], flush=True)
        log_failure(group, key, p.stderr[-2000:])
