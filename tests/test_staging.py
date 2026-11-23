from importlib import metadata
import hashlib
from scripts.check_staging import check_versions, check_wheel


def test_version_drift_and_missing_packages_are_failures(tmp_path):
    requirements = tmp_path / 'requirements.txt'
    requirements.write_text('# comment\ngood==1\ndrift==2\nmissing==3\n')
    def version(name):
        if name == 'missing':
            raise metadata.PackageNotFoundError(name)
        return '1'
    checks = check_versions(requirements, version)
    assert [c['status'] for c in checks] == ['pass', 'fail', 'fail']


def test_missing_or_changed_parser_fails_checksum(tmp_path):
    folder = tmp_path / 'vendor/demoparser2-fixed8'
    folder.mkdir(parents=True)
    (folder / 'SHA256SUMS').write_text(hashlib.sha256(b'original').hexdigest() + '  parser.whl')
    assert check_wheel(tmp_path)['status'] == 'fail'
    (folder / 'parser.whl').write_bytes(b'original')
    assert check_wheel(tmp_path)['status'] == 'pass'
    (folder / 'parser.whl').write_bytes(b'changed')
    assert check_wheel(tmp_path)['status'] == 'fail'
