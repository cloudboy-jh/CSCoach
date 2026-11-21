"""Bound decompression to the local app's demo upload limit."""
import bz2
import sys
from pathlib import Path


def unpack(source, target, limit=512 * 1024 * 1024):
    size = 0
    try:
        with bz2.open(source, 'rb') as src, open(target, 'wb') as dst:
            while chunk := src.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise ValueError('Demo exceeds 512 MB limit')
                dst.write(chunk)
        if not size:
            raise ValueError('Empty demo')
    except Exception:
        Path(target).unlink(missing_ok=True)
        raise

if __name__ == '__main__':
    try:
        unpack(sys.argv[1], sys.argv[2])
    except Exception:
        print('Demo could not be decompressed within the size limit.', file=sys.stderr)
        sys.exit(1)
