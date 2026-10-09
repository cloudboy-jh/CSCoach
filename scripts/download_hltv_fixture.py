"""Fetch Awpy's publicly archived HLTV pro demo with a pinned checksum."""
import hashlib
import os
import ssl
import urllib.request
from pathlib import Path

import certifi

URL = 'https://api.figshare.com/v2/file/download/52429013'
SHA256 = '679efc6ae7d750e98124149ce5462956d7694b1c0936a655621475c7ed864136'
OUT = Path(__file__).resolve().parent.parent / 'data/vitality-vs-spirit-m2-nuke.dem'


def digest(path):
    with path.open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists() and digest(OUT) == SHA256:
        print(f'Verified {OUT}')
        return
    partial = OUT.with_suffix('.part')
    try:
        with urllib.request.urlopen(URL, timeout=60, context=ssl.create_default_context(
                cafile=os.environ.get('SSL_CERT_FILE') or certifi.where())) as response, partial.open('wb') as f:
            while chunk := response.read(1024*1024): f.write(chunk)
        if digest(partial) != SHA256: raise ValueError('Professional demo checksum mismatch')
        partial.replace(OUT)
    finally:
        partial.unlink(missing_ok=True)
    print(f'Downloaded and verified {OUT} ({OUT.stat().st_size:,} bytes)')


if __name__ == '__main__': main()
