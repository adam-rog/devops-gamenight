"""GameNight - planer wieczorow z grami (Flask + PostgreSQL)."""

import os
import secrets
import time

from flask import Flask, abort, jsonify, redirect, render_template, request, url_for
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import text

from .models import Game, db

__all__ = ["create_app"]

csrf = CSRFProtect()


def _init_db(app, retries=10, delay=2):
    """Tworzy tabele; czeka na baze, jesli kontener PostgreSQL jeszcze startuje."""
    for attempt in range(1, retries + 1):
        try:
            with app.app_context():
                db.create_all()
            return
        except Exception:  # noqa: BLE001 - baza moze jeszcze nie przyjmowac polaczen
            if attempt == retries:
                raise
            time.sleep(delay)


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL", "sqlite:///gamenight.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        # Wspolny klucz dla wszystkich workerow gunicorna ustawiany w deploy/docker-compose.app.yml
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        APP_ENV=os.environ.get("APP_ENV", "local"),
        APP_VERSION=os.environ.get("APP_VERSION", "dev"),
        SIMULATE_FAILURE=os.environ.get("SIMULATE_FAILURE", "false").lower() == "true",
    )
    if config:
        app.config.update(config)

    db.init_app(app)
    csrf.init_app(app)
    _init_db(app)

    @app.get("/")
    def index():
        games = Game.query.order_by(Game.votes.desc(), Game.name).all()
        return render_template(
            "index.html",
            games=games,
            env=app.config["APP_ENV"],
            version=app.config["APP_VERSION"],
        )

    @app.post("/games")
    def add_game():
        name = (request.form.get("name") or "").strip()
        if not name:
            abort(400, "Podaj nazwe gry")
        if Game.query.filter(db.func.lower(Game.name) == name.lower()).first() is None:
            db.session.add(Game(name=name[:100]))
            db.session.commit()
        return redirect(url_for("index"))

    @app.post("/games/<int:game_id>/vote")
    def vote(game_id):
        game = db.get_or_404(Game, game_id)
        game.votes += 1
        db.session.commit()
        return redirect(url_for("index"))

    @app.get("/api/games")
    def api_games():
        games = Game.query.order_by(Game.votes.desc(), Game.name).all()
        return jsonify([game.to_dict() for game in games])

    @app.get("/health")
    def health():
        """Sprawdza nie tylko, czy aplikacja odpowiada, ale tez polaczenie z baza."""
        info = {"env": app.config["APP_ENV"], "version": app.config["APP_VERSION"]}
        if app.config["SIMULATE_FAILURE"]:
            return jsonify(status="error", reason="symulowana awaria", **info), 500
        try:
            db.session.execute(text("SELECT 1"))
        except Exception as exc:  # noqa: BLE001
            return jsonify(status="error", reason=f"baza niedostepna: {exc}", **info), 503
        return jsonify(status="ok", database="ok", **info)

    return app
