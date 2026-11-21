import bz2
import gzip
import zipfile
import pytest
from cs2story.demo_upload import unpack


@pytest.mark.parametrize('suffix,compress', [('.bz2', bz2.compress), ('.gz', gzip.compress)])
def test_compressed_demo_and_expansion_limit(tmp_path, suffix, compress):
    path = tmp_path/('input'+suffix)
    path.write_bytes(compress(b'demo-data'*100))
    result, name = unpack(path, 'match.dem'+suffix, 1000)
    assert result.read_bytes() == b'demo-data'*100 and name == 'match.dem'
    with pytest.raises(ValueError, match='exceeds'):
        unpack(path, 'match.dem'+suffix, 10)
    with pytest.raises(ValueError, match='Choose'):
        unpack(path, 'not-a-demo'+suffix, 1000)


def test_zip_uses_fixed_destination_not_member_path(tmp_path):
    path = tmp_path/'input.zip'
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('../../outside.dem', b'safe-destination')
    result, name = unpack(path, 'download.zip', 1000)
    assert result.parent == tmp_path and result.name == 'unpacked.dem'
    assert name == 'outside.dem' and result.read_bytes() == b'safe-destination'


def test_ambiguous_and_corrupt_archives_fail_clearly(tmp_path):
    path = tmp_path/'input.zip'
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('one.dem', b'a')
        archive.writestr('two.dem', b'b')
    with pytest.raises(ValueError, match='exactly one'):
        unpack(path, 'demo.zip', 1000)
    path.write_bytes(b'not a zip')
    with pytest.raises(ValueError, match='could not be opened'):
        unpack(path, 'demo.zip', 1000)
