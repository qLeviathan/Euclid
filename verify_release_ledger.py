"""Check the published fixture without overwriting its expected result."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parent
bridge = root / "bridge"
results = bridge / "results"
paths = [root / "Anthropic", root / "OpenAI/caslo-live-suite/caslo-live-suite/src"]
env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, paths)))
with tempfile.TemporaryDirectory() as folder:
    tmp = Path(folder)
    (tmp / "results").mkdir()
    script = shutil.copy(bridge / "cross_validate.py", tmp)
    subprocess.run([sys.executable, "-B", "-c",
                    "from euclid.corpus import tokenizer as t; "
                    "print('Tokenizer', t.NAME); "
                    "raise SystemExit(0 if t.NAME == 'gpt2' else 'GPT-2 data required')"],
                   env=env, cwd=tmp, check=True)
    subprocess.run([sys.executable, "-B", script, results / "generation_audit.ndjson"],
                   env=env, cwd=tmp, check=True)
    name = "cross_validation.json"
    actual = json.loads((tmp / "results" / name).read_bytes())
    expected = json.loads((results / name).read_bytes())
    if (actual != expected or actual["chain_valid"] is not True
            or actual["records"] != 378 or actual["shells_match"] != "30/30"):
        raise SystemExit("Ledger verification failed")
    print("PASS - complete decoded fixture matches")

