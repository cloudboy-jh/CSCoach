from fastapi.testclient import TestClient
from cs2story.server import app


def test_website_and_existing_coach_share_server():
    with TestClient(app) as client:
        home = client.get("/")
        assert home.status_code == 200
        assert "Less guesswork." in home.text
        assert 'href="/coach"' in home.text
        for path in ("/coach", "/?view=review", "/?view=story", "/?example=current"):
            response = client.get(path)
            assert response.status_code == 200
            assert 'id="brand-home"' in response.text
            assert '/static/app.js' in response.text
        for page in ("membership", "guide", "faq", "support", "signup", "coach", "hosting-plan"):
            assert client.get(f"/site/{page}.html").status_code == 200
        assert client.get("/site/site.css").status_code == 200
        assert client.get("/site/site.js").status_code == 200
        # Existing Coach APIs remain reachable from the same origin.
        sample = client.post("/api/sample")
        assert sample.status_code == 200
        report = client.post("/api/story", json={"match_id": sample.json()["match_id"], "team": "A"})
        assert report.status_code == 200
        assert report.json()["stats"]
