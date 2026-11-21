from pathlib import Path

import pytest

from cs2story.models import Match


@pytest.fixture
def match():
    return Match.model_validate_json((Path(__file__).resolve().parent.parent / "examples" / "synthetic-match.json").read_text())


@pytest.fixture(autouse=True)
def isolate_guided_review_storage(monkeypatch, tmp_path):
    # TestClient startup must never mark a user's live local review interrupted.
    monkeypatch.setattr('cs2story.server.REVIEW_STORE', tmp_path / 'test-reviews.sqlite3')
