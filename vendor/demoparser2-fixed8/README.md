# CS2 fixed8 reader compatibility build

Upstream: https://github.com/LaihoE/demoparser
Pinned revision: `aafa6079f5c53efa036189b5e6fe0aa350523d87` (0.42.1).
Local distribution: `0.42.1+cs2fixed8`, CPython 3.12, Windows x86-64.

Recent CS2 replays declare `fixed8` for byte-sized properties, including
competitive rank type, team, movement type and arrays of bytes. Upstream
decoded these as variable-length integers and lost bitstream alignment.
The patch consumes exactly eight bits, preserving signed int8 sign extension
and unsigned U32 values, including the element decoders of collections.
No replay bytes or match statistics are modified or fabricated.

The wheel contains the compiled extension, the upstream initializer and MIT
license. Its checksum is in SHA256SUMS. Install without compiling:

```powershell
.\.venv\Scripts\python.exe -m pip install --no-deps --no-index --find-links vendor/demoparser2-fixed8 demoparser2==0.42.1+cs2fixed8
```

For a fresh project install, pass `--find-links vendor/demoparser2-fixed8` to
pip. This bundled wheel is for Windows Python 3.12 only; other platforms need
their own build with the same patch. Do not silently fall back to 0.42.0.

## Build provenance and limits

Apply fixed8.patch to the pinned upstream revision. The included build-script
change uses the committed protobuf.rs instead of fetching mutable schemas.
The Cargo.lock change is retained in the patch.

Built using Rust 1.99.1 x86_64-pc-windows-gnu and llvm-mingw 20261104,
with `RUSTFLAGS=-C linker=rust-lld.exe -C linker-flavor=ld.lld`, `CC=clang.exe`,
`AR=llvm-ar.exe`, and `PYO3_PYTHON` pointing at the project's Python 3.12.
Cargo command: `cargo build --release --jobs 1 --manifest-path src/python/Cargo.toml`.
Profile overrides: OPT_LEVEL=0, DEBUG=0, CODEGEN_UNITS=16, LTO=false,
INCREMENTAL=false under CARGO_PROFILE_RELEASE_. This prioritizes safe build
resource use over peak parsing speed.

The build ran inside a Windows Job Object with a 3072 MB process-tree memory
limit, 20% CPU cap, below-normal priority and a 6 GB free-memory stop threshold.
The supervisor is retained as bounded_run.py. Never launch an unrestricted
build on the user's PC. The app's parser worker separately enforces a 3072 MB
memory limit, 20% CPU cap and two native parsing threads.
