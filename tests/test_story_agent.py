"""End-to-end tests for StoryWeave storytelling agent, memory, and Flask API."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from unittest.mock import patch

from app import create_app
from cli import run_cli


class TestStoryWeaveEndToEnd(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_story.db")
        self.app = create_app(db_path=self.db_path)
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_health_and_presets(self) -> None:
        health_resp = self.client.get("/api/health")
        self.assertEqual(health_resp.status_code, 200)
        self.assertEqual(health_resp.get_json()["status"], "ok")

        presets_resp = self.client.get("/api/presets")
        self.assertEqual(presets_resp.status_code, 200)
        pdata = presets_resp.get_json()
        self.assertIn("Mythological / Itihasa", pdata["genres"])
        self.assertIn("Hinglish", pdata["languages"])
        self.assertIn("Hindi", pdata["languages"])
        self.assertGreaterEqual(len(pdata["presets"]), 6)

    def test_end_to_end_story_memory_and_decisions(self) -> None:
        # 1. Start a new story with a custom Varanasi theme
        start_resp = self.client.post(
            "/api/stories",
            json={
                "theme": "A hidden copper map in Varanasi reveals a secret beneath Dashashwamedh Ghat.",
                "genre": "Indian Noir / Monsoon Mystery",
                "language": "English",
                "tone": "Thrilling & Suspenseful",
                "protagonist_name": "Kabir",
                "provider": "builtin",
            },
        )
        self.assertEqual(start_resp.status_code, 201)
        start_data = start_resp.get_json()
        story = start_data["story"]
        story_id = story["id"]

        self.assertEqual(story["chapter_count"], 1)
        self.assertEqual(len(story["segments"]), 1)
        self.assertGreaterEqual(len(story["characters"]), 2)
        self.assertGreaterEqual(len(story["events"]), 1)
        self.assertGreaterEqual(len(story["pending_choices"]), 3)
        self.assertIn("Varanasi", story["world_state"]["location"])

        initial_char = story["characters"][0]
        initial_trust = initial_char["trust_score"]

        # 2. Advance Chapter 2 with a custom Dharma/trust decision referencing the character
        custom_decision = f"Help and trust {initial_char['name']} over hot chai and share the clue honestly."
        step2_resp = self.client.post(
            f"/api/stories/{story_id}/step",
            json={"decision_text": custom_decision, "provider": "builtin"},
        )
        self.assertEqual(step2_resp.status_code, 200)
        story_ch2 = step2_resp.get_json()["story"]

        self.assertEqual(story_ch2["chapter_count"], 2)
        self.assertEqual(len(story_ch2["segments"]), 2)
        seg2 = story_ch2["segments"][1]
        self.assertEqual(seg2["user_decision"], custom_decision)
        self.assertIn(initial_char["name"], seg2["recalled_characters"])
        self.assertTrue(len(seg2["recalled_events"]) >= 1)
        # Verify memory prompt preview injected remembered characters & events
        self.assertIn(initial_char["name"], seg2["prompt_context_preview"])
        self.assertIn("STORY MEMORY", seg2["prompt_context_preview"])

        # Trust score should have increased due to Dharma/trust decision
        updated_char = next(c for c in story_ch2["characters"] if c["name"] == initial_char["name"])
        self.assertGreater(updated_char["trust_score"], initial_trust)

        # 3. Advance Chapter 3 using one of the generated choice_ids
        choice_id = story_ch2["pending_choices"][2]["id"]
        step3_resp = self.client.post(
            f"/api/stories/{story_id}/step",
            json={"choice_id": choice_id, "provider": "builtin"},
        )
        self.assertEqual(step3_resp.status_code, 200)
        story_ch3 = step3_resp.get_json()["story"]
        self.assertEqual(story_ch3["chapter_count"], 3)

        # 4. Verify list, get, export, and delete endpoints
        list_resp = self.client.get("/api/stories")
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(len(list_resp.get_json()["stories"]), 1)

        export_resp = self.client.get(f"/api/stories/{story_id}/export")
        self.assertEqual(export_resp.status_code, 200)
        md_text = export_resp.get_data(as_text=True)
        self.assertIn("Chapter 1:", md_text)
        self.assertIn("Chapter 3:", md_text)
        self.assertIn(initial_char["name"], md_text)

        del_resp = self.client.delete(f"/api/stories/{story_id}")
        self.assertEqual(del_resp.status_code, 200)
        self.assertEqual(self.client.get(f"/api/stories/{story_id}").status_code, 404)

    def test_hinglish_and_hindi_modes(self) -> None:
        for lang in ("Hinglish", "Hindi"):
            resp = self.client.post(
                "/api/stories",
                json={
                    "theme": "Jaipur haveli ka purana raaz",
                    "genre": "Historical / Royal Intrigue",
                    "language": lang,
                    "tone": "Dramatic & Cinematic",
                    "protagonist_name": "Vikram",
                    "provider": "builtin",
                },
            )
            self.assertEqual(resp.status_code, 201)
            story = resp.get_json()["story"]
            self.assertEqual(story["language"], lang)
            self.assertTrue(len(story["segments"][0]["narrative_text"]) > 50)

    def test_validation_and_external_fallback(self) -> None:
        # Empty theme should return 400
        bad_resp = self.client.post("/api/stories", json={"theme": "   "})
        self.assertEqual(bad_resp.status_code, 400)

        # Invalid Gemini key in sandbox/offline should gracefully fall back to builtin with a warning
        fb_resp = self.client.post(
            "/api/stories",
            json={
                "theme": "ISRO lunar base mystery",
                "genre": "Desi Sci-Fi / Solarpunk",
                "provider": "gemini",
                "runtime_config": {"gemini_api_key": "invalid-test-key"},
            },
        )
        self.assertEqual(fb_resp.status_code, 201)
        fb_data = fb_resp.get_json()
        self.assertEqual(fb_data["provider_used"], "builtin (fallback)")
        self.assertIsNotNone(fb_data["warning"])

    def test_terminal_cli_flow(self) -> None:
        inputs = iter(
            [
                "1",  # Start new story
                "1",  # Pick preset #1 (Midnight Local at Dadar)
                "/memory",  # Inspect Memory Vault
                "1",  # Pick choice #1 to advance to Chapter 2
                "/context",  # Inspect prompt memory context
                "/quit",  # Exit
            ]
        )
        stdout_buf = io.StringIO()
        with patch("builtins.input", side_effect=lambda _prompt="": next(inputs)), patch(
            "sys.stdout", new=stdout_buf
        ):
            run_cli(db_path=self.db_path)

        output = stdout_buf.getvalue()
        self.assertIn("StoryWeave", output)
        self.assertIn("Chapter 1:", output)
        self.assertIn("MEMORY VAULT", output)
        self.assertIn("Chapter 2:", output)
        self.assertIn("Memory Recall - Characters", output)


if __name__ == "__main__":
    unittest.main()
