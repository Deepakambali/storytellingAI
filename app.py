"""Flask application and REST API for StoryWeave interactive storytelling."""

from __future__ import annotations

import os
from typing import Any, Dict, List

from flask import Flask, Response, jsonify, render_template, request

from story_engine.agent import StorytellingAgent
from story_engine.builtin_engine import GENRE_PACKS
from story_engine.database import DEFAULT_DB_PATH, StoryDatabase
from story_engine.llm_providers import resolve_effective_provider, test_provider_connection


def _load_dotenv_if_present() -> None:
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.isfile(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, val = stripped.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


INDIAN_PRESETS: List[Dict[str, str]] = [
    {
        "title": "Midnight Local at Dadar",
        "genre": "Indian Noir / Monsoon Mystery",
        "theme": "During a Mumbai cloudburst, a commuter finds an unmarked brass locker key left on the 11:48 PM Dadar fast local—and someone is willing to kill to get it back.",
        "protagonist": "Aarav",
        "tone": "Thrilling & Suspenseful",
        "language": "English",
    },
    {
        "title": "Submerged Secret of Dwarka",
        "genre": "Mythological / Itihasa",
        "theme": "A marine archaeologist diving off Gujarat uncovers an underwater mandapam bearing an unbroken Astra seal that awakens an ancient rivalry.",
        "protagonist": "Devika",
        "tone": "Mystical & Poetic",
        "language": "English",
    },
    {
        "title": "Whispers in Jaipur Darbar",
        "genre": "Historical / Royal Intrigue",
        "theme": "On Diwali eve in 18th-century Jaipur, a coded Sanskrit-Persian letter goes missing from the royal observatory, threatening a fragile peace.",
        "protagonist": "Vikram",
        "tone": "Dramatic & Cinematic",
        "language": "Hinglish",
    },
    {
        "title": "Chandrayaan Outpost 2089",
        "genre": "Desi Sci-Fi / Solarpunk",
        "theme": "Inside ISRO's lunar relay dome, an old modified rickshaw-AI discovers a deleted transmission sent from Neo-Varanasi forty years ago.",
        "protagonist": "Rohan",
        "tone": "Thrilling & Suspenseful",
        "language": "English",
    },
    {
        "title": "Yakshagana of the Mist",
        "genre": "Rural Folklore / Magic Realism",
        "theme": "Every Amavasya in Udupi, a hand-carved Yaksha mask disappears from the temple stage—and whoever wears it speaks the memories of the village.",
        "protagonist": "Kavya",
        "tone": "Mystical & Poetic",
        "language": "English",
    },
    {
        "title": "College Street Bookshop",
        "genre": "Contemporary / Family & Startup Drama",
        "theme": "Two childhood friends reunite in Kolkata to save a 90-year-old family bookstore from a shady buyout, uncovering a 1984 ledger full of hidden debts.",
        "protagonist": "Anirban",
        "tone": "Humorous & Witty",
        "language": "Hinglish",
    },
]


def create_app(db_path: str = DEFAULT_DB_PATH) -> Flask:
    _load_dotenv_if_present()
    app = Flask(__name__)
    db = StoryDatabase(db_path=db_path)
    agent = StorytellingAgent(db=db)

    @app.get("/")
    def index() -> str:
        return render_template("index.html")

    @app.get("/api/health")
    def health() -> Response:
        effective, creds = resolve_effective_provider("auto")
        return jsonify(
            {
                "status": "ok",
                "default_provider": effective,
                "gemini_configured": bool(creds["gemini_api_key"]),
                "openai_configured": bool(creds["openai_api_key"]),
            }
        )

    @app.get("/api/presets")
    def presets() -> Response:
        return jsonify(
            {
                "genres": list(GENRE_PACKS.keys()),
                "languages": ["English", "Hinglish", "Hindi"],
                "tones": [
                    "Dramatic & Cinematic",
                    "Mystical & Poetic",
                    "Thrilling & Suspenseful",
                    "Humorous & Witty",
                ],
                "presets": INDIAN_PRESETS,
            }
        )

    @app.get("/api/stories")
    def list_stories() -> Response:
        return jsonify({"stories": db.list_stories()})

    @app.post("/api/stories")
    def create_story() -> Any:
        data: Dict[str, Any] = request.get_json(silent=True) or {}
        try:
            result = agent.start_new_story(
                theme=data.get("theme", ""),
                genre=data.get("genre", "Indian Noir / Monsoon Mystery"),
                language=data.get("language", "English"),
                tone=data.get("tone", "Dramatic & Cinematic"),
                protagonist_name=data.get("protagonist_name", "Aarav"),
                provider=data.get("provider", "auto"),
                runtime_config=data.get("runtime_config"),
            )
            return jsonify(result), 201
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except Exception as exc:
            return jsonify({"error": f"Failed to start story: {exc}"}), 500

    @app.get("/api/stories/<story_id>")
    def get_story(story_id: str) -> Any:
        story = db.get_story_full(story_id)
        if not story:
            return jsonify({"error": "Story not found."}), 404
        return jsonify({"story": story})

    @app.post("/api/stories/<story_id>/step")
    def advance_story(story_id: str) -> Any:
        data: Dict[str, Any] = request.get_json(silent=True) or {}
        try:
            result = agent.advance_story(
                story_id=story_id,
                decision_text=data.get("decision_text"),
                choice_id=data.get("choice_id"),
                provider=data.get("provider"),
                runtime_config=data.get("runtime_config"),
            )
            return jsonify(result)
        except KeyError as exc:
            return jsonify({"error": str(exc)}), 404
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except Exception as exc:
            return jsonify({"error": f"Failed to advance story: {exc}"}), 500

    @app.delete("/api/stories/<story_id>")
    def delete_story(story_id: str) -> Any:
        deleted = db.delete_story(story_id)
        if not deleted:
            return jsonify({"error": "Story not found."}), 404
        return jsonify({"deleted": True, "id": story_id})

    @app.get("/api/stories/<story_id>/export")
    def export_story(story_id: str) -> Any:
        try:
            markdown_text = agent.export_markdown(story_id)
            return Response(
                markdown_text,
                mimetype="text/markdown; charset=utf-8",
                headers={
                    "Content-Disposition": f'attachment; filename="story-{story_id}.md"'
                },
            )
        except KeyError as exc:
            return jsonify({"error": str(exc)}), 404

    @app.post("/api/config/test")
    def test_config() -> Response:
        data: Dict[str, Any] = request.get_json(silent=True) or {}
        result = test_provider_connection(
            provider=data.get("provider", "builtin"),
            runtime_config=data.get("runtime_config") or {},
        )
        return jsonify(result)

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("DEBUG", "false").lower() == "true"
    app.run(host="127.0.0.1", port=port, debug=debug)
