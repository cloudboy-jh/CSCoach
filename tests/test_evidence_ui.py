"""Offline JavaScript checks; never contact the generation API."""
import shutil
import subprocess
from pathlib import Path

import pytest


def test_reader_evidence_contract():
    node = shutil.which('node')
    if node is None:
        pytest.skip('Node.js is required for the offline evidence-reader checks')
    root = Path(__file__).resolve().parent.parent
    result = subprocess.run([node, '--test', 'tests/evidence.test.cjs', 'tests/coaching.test.cjs', 'tests/utility.test.cjs', 'tests/moments.test.cjs'], cwd=root,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
