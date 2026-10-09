"""Download one immutable, checksum-verified public parser test fixture."""
import hashlib
import os
import ssl
from pathlib import Path
import urllib.request

import certifi

URL = "https://raw.githubusercontent.com/LaihoE/demoparser/4131a4fc02fda291b22421c20e1ca33f149535a7/src/parser/test_demo.dem"
SHA256 = "84a1a4191302bdd2a3bbb5a727842093744b1fb1a228aeec630369e44b622cb2"
OUT = Path(__file__).resolve().parent.parent / "data" / "public-test.dem"


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        with OUT.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() == SHA256:
                print(f"Verified existing fixture: {OUT}")
                return
    partial = OUT.with_suffix(".part")
    try:
        tls = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or certifi.where())
        with urllib.request.urlopen(URL, timeout=60, context=tls) as response, partial.open("wb") as f:
            while chunk := response.read(1024 * 1024):
                f.write(chunk)
        with partial.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != SHA256:
                raise ValueError("Downloaded demo checksum does not match the pinned fixture")
        partial.replace(OUT)
    finally:
        partial.unlink(missing_ok=True)
    print(f"Downloaded verified fixture: {OUT} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
