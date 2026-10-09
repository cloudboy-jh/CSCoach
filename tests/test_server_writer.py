import pytest
from fastapi.testclient import TestClient

from cs2story.server import app
from cs2story.writer import validate_rewrites


def test_local_selection_and_invalid_upload():
    with TestClient(app) as client:
        sample = client.post("/api/sample")
        assert sample.status_code == 200
        data = sample.json()
        result = client.post("/api/story", json={"match_id": data["match_id"], "team": "A"})
        assert result.status_code == 200
        assert {p["player"] for p in result.json()["stats"]} == {"Vela", "Rook"}
        assert client.post("/api/matches?filename=demo.rar", content=b"x").status_code == 400
        assert client.post("/api/matches?filename=demo.dem", content=b"invalid demo").status_code == 400
        assert client.post("/api/matches?filename=demo.json", content=b"{bad}").status_code == 400
        assert client.post("/api/matches?filename=demo.dem", content=b"", headers={"content-length": str(600*1024*1024)}).status_code == 413
        assert client.post("/api/story", json={"match_id": "expired"}).status_code == 404
        assert client.post("/api/story", json={"match_id": data["match_id"], "writer": "invalid"}).status_code == 400
        config = client.get("/api/writer-config").json()
        assert set(config) == {"openai_available", "model"}


@pytest.mark.parametrize("rows", [
    [{"id": "invented", "text": "At 5.0 seconds, Vela deals 30 damage."}],
    [{"id": "known", "text": "At 5.0 seconds, Vela deals 300 damage."}],
    [],
    [{"id": "known", "text": "At 5.0 seconds, Vela deals 30 damage."}] * 2,
])
def test_optional_writer_rejects_structural_fabrication(rows):
    facts = [{"id": "known", "text": "At 5.0 seconds, Vela deals 30 damage."}]
    with pytest.raises(ValueError):
        validate_rewrites(facts, {"facts": rows})


def test_optional_writer_keeps_original_fact_ids_and_numbers():
    facts = [{"id": "known", "text": "At 5.0 seconds, Vela deals 30 damage."}]
    assert validate_rewrites(facts, {"facts": [{"id": "known", "text": "At 5.0 seconds, 30 damage is credited to Vela."}]})["known"]
