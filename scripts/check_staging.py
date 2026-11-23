"""Offline installation checks. No model calls, game launch or credential output."""
import argparse
import hashlib
from importlib import metadata
import json
import platform
from pathlib import Path
import struct
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent


def check_versions(path, version=metadata.version):
    checks = []
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        name, expected = line.split('==', 1)
        try:
            actual = version(name)
        except metadata.PackageNotFoundError:
            actual = 'not installed'
        checks.append({'name': name, 'status': 'pass' if actual == expected else 'fail',
                       'detail': f'expected {expected}; installed {actual}'})
    return checks


def check_wheel(root):
    folder = root / 'vendor/demoparser2-fixed8'
    expected, filename = (folder / 'SHA256SUMS').read_text().strip().split()
    path = folder / filename
    actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ''
    return {'name': 'bundled parser checksum', 'status': 'pass' if actual == expected else 'fail',
            'detail': 'matches tracked checksum' if actual == expected else 'missing or changed wheel'}


def inspect(require_capture=False):
    # Add repository imports only in the executable check, not on test import.
    sys.path.insert(0, str(ROOT))
    checks = [{'name': 'platform', 'status': 'pass' if sys.platform == 'win32' and
               sys.version_info[:2] == (3, 12) and struct.calcsize('P') == 8 else 'fail',
               'detail': f'{platform.system()}, Python {platform.python_version()}, {struct.calcsize("P")*8}-bit; requires Windows Python 3.12 x64'}]
    checks.extend(check_versions(ROOT / 'deploy/windows-tested.txt'))
    checks.append(check_wheel(ROOT))
    try:
        import demoparser2
        assert callable(demoparser2.DemoParser)
        checks.append({'name': 'native parser import', 'status': 'pass', 'detail': 'extension loaded; replay parsing still needs a real-demo test'})
    except Exception:
        checks.append({'name': 'native parser import', 'status': 'fail', 'detail': 'extension could not load'})
    try:
        folder = ROOT / 'output'
        folder.mkdir(exist_ok=True)
        with tempfile.TemporaryFile(dir=folder) as handle:
            handle.write(b'write-check')
        checks.append({'name': 'output storage', 'status': 'pass', 'detail': 'writable; backups still required'})
    except OSError:
        checks.append({'name': 'output storage', 'status': 'fail', 'detail': 'not writable'})
    try:
        import os
        from cs2story.config import load_environment
        from cs2story.visual_capture import availability
        load_environment()
        configured = bool(os.getenv('OPENAI_API_KEY') or os.getenv('ANTHROPIC_API_KEY'))
        checks.append({'name': 'written coaching credentials', 'status': 'pass' if configured else 'warn',
                       'detail': 'present, not validated' if configured else 'not configured; recorded reviews remain available'})
        capture = availability()['available']
        checks.append({'name': 'replay tools', 'status': 'pass' if capture else 'fail' if require_capture else 'warn',
                       'detail': 'files present; remote capture is NOT proven' if capture else 'CS Demo Manager/FFmpeg files missing'})
    except Exception:
        checks.append({'name': 'app configuration', 'status': 'fail', 'detail': 'could not load app configuration'})
    return {'scope': 'Private Windows staging only', 'public_launch_ready': False,
            'checks': checks, 'passed': not any(c['status'] == 'fail' for c in checks)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--require-capture', action='store_true')
    args = parser.parse_args()
    result = inspect(args.require_capture)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for check in result['checks']:
            print(f"{check['status'].upper():4} {check['name']}: {check['detail']}")
        print('This check does not certify public hosting, accounts, billing or remote replay capture.')
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
