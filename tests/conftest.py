from pathlib import Path

import pytest

from cs2story.models import Match


@pytest.fixture
def match():
    return Match.model_validate_json((Path(__file__).resolve().parent.parent / "examples" / "synthetic-match.json").read_text())
