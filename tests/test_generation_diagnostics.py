"""Failure reports must preserve Unicode and never hide the generation error."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cs2story import writer
from cs2story.server import app


@pytest.fixture
def windows_text_files(monkeypatch, tmp_path):
    monkeypatch.setattr(writer, '__file__', str(tmp_path / 'cs2story' / 'writer.py'))
    original = Path.write_text

    def windows_write(path, data, encoding=None, errors=None, newline=None):
        # Reproduce Windows' legacy default even when CI defaults to UTF-8.
        return original(path, data, encoding=encoding or 'cp1252', errors=errors, newline=newline)

    monkeypatch.setattr(Path, 'write_text', windows_write)


def test_unicode_diagnostics_round_trip_on_windows(windows_text_files):
    diagnostics = {'stage': 'writer', 'player': 'ツ · 玩家 · 🎯',
                   'review': {'reason': 'Unsupported claim', 'candidate': 'ツ throws a flash.'}}
    error = writer.GenerationError('Narrative generation did not pass review; no report was published.', diagnostics)
    assert json.loads(Path(error.diagnostics_path).read_text(encoding='utf-8')) == diagnostics
    assert error.diagnostics == diagnostics
    assert str(error).startswith(error.message)
    assert 'charmap' not in str(error)


@pytest.mark.parametrize('failure', [PermissionError('Read-only directory'),
                                   UnicodeEncodeError('charmap', 'ツ', 0, 1, 'undefined character')])
def test_diagnostic_write_failure_preserves_generation_error(monkeypatch, windows_text_files, failure):
    def fail(*args, **kwargs):
        raise failure
    monkeypatch.setattr(Path, 'write_text', fail)
    diagnostics = {'stage': 'analyst', 'player': 'ツ'}
    error = writer.GenerationError('Performance analysis did not pass review.', diagnostics)
    assert error.message == 'Performance analysis did not pass review.'
    assert str(error).startswith(error.message)
    assert 'Diagnostics could not be saved' in str(error)
    assert error.diagnostics is diagnostics
    assert error.diagnostics_path is None


def test_demo_upload_and_failed_story_keep_unicode_and_useful_error(monkeypatch, match, windows_text_files):
    match.players[0].name = 'ツ · 玩家'
    captured = []

    def reject(report, model):
        error = writer.GenerationError('Narrative generation did not pass review; no report was published.',
                                       {'match_context': report['match_context'], 'reason': 'Simulated review rejection'})
        captured.append(error)
        raise error

    monkeypatch.setattr(writer, 'rewrite_report', reject)
    with TestClient(app) as client:
        response = client.post('/api/matches?filename=unicode.json', content=match.model_dump_json().encode('utf-8'))
        assert response.status_code == 200
        loaded = response.json()
        assert loaded['players'][0]['name'] == 'ツ · 玩家'
        response = client.post('/api/story', json={'match_id': loaded['match_id'], 'player': match.players[0].id,
                                                  'writer': 'openai'})
        assert response.status_code == 400
        assert response.json()['detail'].startswith('Narrative generation did not pass review;')
        saved = json.loads(Path(captured[0].diagnostics_path).read_text(encoding='utf-8'))
        assert saved['match_context']['roster'][0]['name'] == 'ツ · 玩家'
