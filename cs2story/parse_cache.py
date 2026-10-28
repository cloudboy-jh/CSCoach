"""Versioned local parse reuse. Never reuse results after parser/code changes."""
import hashlib
from importlib.metadata import version
from pathlib import Path
import os
import uuid

from .models import Match


def cached_parse(path, parser, store):
    source = Path(path)
    digest = hashlib.sha256()
    with source.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    # Parsing depends on more than parser.py; invalidate on any Python change.
    revision = hashlib.sha256(version('demoparser2').encode())
    for module in sorted(Path(__file__).parent.glob('*.py')):
        revision.update(module.name.encode())
        revision.update(module.read_bytes())
    store = Path(store)
    target = store / (digest.hexdigest() + '-' + revision.hexdigest()[:16] + '.json')
    try:
        return Match.model_validate_json(target.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        pass
    match = parser(str(source))
    # Cache failures must never turn a valid parse into a failed upload.
    temporary = target.with_suffix('.' + uuid.uuid4().hex + '.tmp')
    try:
        store.mkdir(parents=True, exist_ok=True)
        temporary.write_text(match.model_dump_json(), encoding='utf-8')
        os.replace(temporary, target)
    except OSError:
        pass
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
    return match
