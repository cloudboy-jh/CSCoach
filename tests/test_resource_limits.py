import os
import subprocess
import sys

import pytest


@pytest.mark.skipif(os.name != 'nt', reason='Windows Job Object limits')
def test_worker_rejects_allocation_above_memory_cap():
    # A real child exercises the OS cap without imposing it on pytest itself.
    script = '''
from cs2story.resource_limits import limit_parser_worker
limit_parser_worker(memory_mb=64)
try:
    allocation = bytearray(256*1024*1024)
except MemoryError:
    raise SystemExit(23)
raise SystemExit(1)
'''
    result = subprocess.run([sys.executable,'-c',script],capture_output=True,timeout=20)
    assert result.returncode == 23, result.stderr.decode(errors='replace')
