import bz2
import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location('unpack_demo', Path(__file__).resolve().parents[1] / 'steam-bot/unpack_demo.py')
unpack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(unpack)


def test_demo_decompression_round_trip(tmp_path):
    source, target = tmp_path / 'demo.bz2', tmp_path / 'demo.dem'
    source.write_bytes(bz2.compress(b'CS2 replay fixture'))
    unpack.unpack(source, target)
    assert target.read_bytes() == b'CS2 replay fixture'


def test_oversized_or_corrupt_download_leaves_no_demo(tmp_path):
    source, target = tmp_path / 'demo.bz2', tmp_path / 'demo.dem'
    source.write_bytes(bz2.compress(b'x' * 1024))
    with pytest.raises(ValueError):
        unpack.unpack(source, target, limit=100)
    assert not target.exists()
    source.write_bytes(b'not bzip')
    with pytest.raises(OSError):
        unpack.unpack(source, target)
    assert not target.exists()
