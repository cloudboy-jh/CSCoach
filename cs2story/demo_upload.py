"""Bounded decompression into a fixed temporary filename, never archive paths."""
import bz2
import gzip
from pathlib import Path
import zipfile

SUFFIXES = {'.dem', '.json', '.bz2', '.gz', '.zip'}


def unpack(path, filename, limit):
    suffix = Path(filename).suffix.lower()
    if suffix in {'.dem', '.json'}:
        return path, Path(filename).name
    target = path.parent / 'unpacked.dem'

    def copy(stream):
        size = 0
        with target.open('wb') as output:
            while chunk := stream.read(1024*1024):
                size += len(chunk)
                if size > limit:
                    raise ValueError('The extracted demo exceeds the 512 MB upload limit.')
                output.write(chunk)
        if not size:
            raise ValueError('This archive contains an empty demo.')

    try:
        if suffix == '.zip':
            with zipfile.ZipFile(path) as archive:
                if len(archive.infolist()) > 100:
                    raise ValueError('Choose an archive containing one demo, or extract the demo first.')
                demos = [f for f in archive.infolist() if not f.is_dir() and f.filename.lower().endswith('.dem')]
                if len(demos) != 1:
                    raise ValueError('The ZIP must contain exactly one .dem file. Extract and choose a demo if it contains several.')
                member = demos[0]
                if member.file_size > limit:
                    raise ValueError('The extracted demo exceeds the 512 MB upload limit.')
                with archive.open(member) as stream:
                    copy(stream)
                return target, Path(member.filename.replace('\\', '/')).name
        if suffix in {'.bz2', '.gz'}:
            if not Path(filename).stem.lower().endswith('.dem'):
                raise ValueError('Choose a .dem.bz2 or .dem.gz replay file.')
            with (bz2.open if suffix == '.bz2' else gzip.open)(path, 'rb') as stream:
                copy(stream)
            return target, Path(filename).stem
        raise ValueError('Choose a demo, normalized JSON, or supported demo archive.')
    except (OSError, EOFError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as exc:
        raise ValueError('This archive could not be opened. Download it again or extract the demo first.') from exc
