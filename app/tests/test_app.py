import pytest

from gamenight import create_app


@pytest.fixture
def app():
    return create_app({"SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "APP_ENV": "test"})


@pytest.fixture
def client(app):
    return app.test_client()


def test_health_reports_database(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["env"] == "test"


def test_health_fails_when_failure_simulated():
    app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "SIMULATE_FAILURE": True})
    response = app.test_client().get("/health")
    assert response.status_code == 500
    assert response.get_json()["status"] == "error"


def test_index_shows_empty_list(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Brak gier" in response.get_data(as_text=True)


def test_add_game_and_vote(client):
    client.post("/games", data={"name": "Dota 2"})
    client.post("/games", data={"name": "Counter-Strike 2"})
    games = client.get("/api/games").get_json()
    cs2 = next(game for game in games if game["name"] == "Counter-Strike 2")

    client.post(f"/games/{cs2['id']}/vote")
    games = client.get("/api/games").get_json()

    assert games[0]["name"] == "Counter-Strike 2"
    assert games[0]["votes"] == 1


def test_duplicate_game_is_ignored(client):
    client.post("/games", data={"name": "Dota 2"})
    client.post("/games", data={"name": "dota 2"})
    assert len(client.get("/api/games").get_json()) == 1


def test_empty_name_is_rejected(client):
    assert client.post("/games", data={"name": "   "}).status_code == 400


def test_vote_for_missing_game_returns_404(client):
    assert client.post("/games/999/vote").status_code == 404
