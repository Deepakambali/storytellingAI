"""SQLite persistence layer for StoryWeave story memory and state."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional


DEFAULT_DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "story_memory.db",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False)


def _json_loads(raw: Optional[str], default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return default


class StoryDatabase:
    """Manages SQLite persistence for stories, segments, characters, and events."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH) -> None:
        self.db_path = db_path
        self.init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS stories (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    theme TEXT NOT NULL,
                    genre TEXT NOT NULL,
                    language TEXT NOT NULL DEFAULT 'English',
                    tone TEXT NOT NULL DEFAULT 'Dramatic & Cinematic',
                    protagonist_name TEXT NOT NULL DEFAULT 'Aarav',
                    provider TEXT NOT NULL DEFAULT 'builtin',
                    chapter_count INTEGER NOT NULL DEFAULT 0,
                    world_state_json TEXT NOT NULL,
                    pending_choices_json TEXT NOT NULL,
                    memory_summary TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS segments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    story_id TEXT NOT NULL,
                    chapter_num INTEGER NOT NULL,
                    user_decision TEXT NOT NULL DEFAULT '',
                    scene_title TEXT NOT NULL,
                    location TEXT NOT NULL,
                    narrative_text TEXT NOT NULL,
                    recalled_characters_json TEXT NOT NULL DEFAULT '[]',
                    recalled_events_json TEXT NOT NULL DEFAULT '[]',
                    memory_updates_json TEXT NOT NULL DEFAULT '{}',
                    prompt_context_preview TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS characters (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    story_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    name_lower TEXT NOT NULL,
                    role TEXT NOT NULL,
                    archetype TEXT NOT NULL DEFAULT 'Companion',
                    relationship TEXT NOT NULL DEFAULT 'Neutral',
                    trust_score INTEGER NOT NULL DEFAULT 50,
                    status TEXT NOT NULL DEFAULT 'Active',
                    traits_json TEXT NOT NULL DEFAULT '[]',
                    last_seen_location TEXT NOT NULL DEFAULT '',
                    first_chapter INTEGER NOT NULL DEFAULT 1,
                    last_chapter INTEGER NOT NULL DEFAULT 1,
                    notes TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
                    UNIQUE (story_id, name_lower)
                );

                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    story_id TEXT NOT NULL,
                    chapter_num INTEGER NOT NULL,
                    event_type TEXT NOT NULL DEFAULT 'plot',
                    summary TEXT NOT NULL,
                    involved_characters_json TEXT NOT NULL DEFAULT '[]',
                    is_resolved INTEGER NOT NULL DEFAULT 0,
                    importance INTEGER NOT NULL DEFAULT 3,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
                );
                """
            )

    def create_story(
        self,
        *,
        title: str,
        theme: str,
        genre: str,
        language: str,
        tone: str,
        protagonist_name: str,
        provider: str,
        world_state: Dict[str, Any],
        pending_choices: List[Dict[str, Any]],
        memory_summary: str,
    ) -> str:
        story_id = uuid.uuid4().hex[:12]
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO stories (
                    id, title, theme, genre, language, tone, protagonist_name,
                    provider, chapter_count, world_state_json, pending_choices_json,
                    memory_summary, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?)
                """,
                (
                    story_id,
                    title,
                    theme,
                    genre,
                    language,
                    tone,
                    protagonist_name,
                    provider,
                    _json_dumps(world_state),
                    _json_dumps(pending_choices),
                    memory_summary,
                    now,
                    now,
                ),
            )
        return story_id

    def list_stories(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT s.id, s.title, s.theme, s.genre, s.language, s.tone,
                       s.protagonist_name, s.provider, s.chapter_count,
                       s.world_state_json, s.created_at, s.updated_at,
                       (SELECT COUNT(*) FROM characters c WHERE c.story_id = s.id) AS character_count,
                       (SELECT COUNT(*) FROM events e WHERE e.story_id = s.id) AS event_count
                FROM stories s
                ORDER BY s.updated_at DESC
                """
            ).fetchall()
        results: List[Dict[str, Any]] = []
        for r in rows:
            ws = _json_loads(r["world_state_json"], {})
            results.append(
                {
                    "id": r["id"],
                    "title": r["title"],
                    "theme": r["theme"],
                    "genre": r["genre"],
                    "language": r["language"],
                    "tone": r["tone"],
                    "protagonist_name": r["protagonist_name"],
                    "provider": r["provider"],
                    "chapter_count": r["chapter_count"],
                    "current_location": ws.get("location", "Unknown"),
                    "character_count": r["character_count"],
                    "event_count": r["event_count"],
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                }
            )
        return results

    def get_story_full(self, story_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            story_row = conn.execute(
                "SELECT * FROM stories WHERE id = ?", (story_id,)
            ).fetchone()
            if not story_row:
                return None

            seg_rows = conn.execute(
                "SELECT * FROM segments WHERE story_id = ? ORDER BY chapter_num ASC, id ASC",
                (story_id,),
            ).fetchall()

            char_rows = conn.execute(
                """
                SELECT * FROM characters
                WHERE story_id = ?
                ORDER BY last_chapter DESC, trust_score DESC, id ASC
                """,
                (story_id,),
            ).fetchall()

            event_rows = conn.execute(
                """
                SELECT * FROM events
                WHERE story_id = ?
                ORDER BY chapter_num ASC, id ASC
                """,
                (story_id,),
            ).fetchall()

        segments = [
            {
                "id": r["id"],
                "chapter_num": r["chapter_num"],
                "user_decision": r["user_decision"],
                "scene_title": r["scene_title"],
                "location": r["location"],
                "narrative_text": r["narrative_text"],
                "recalled_characters": _json_loads(r["recalled_characters_json"], []),
                "recalled_events": _json_loads(r["recalled_events_json"], []),
                "memory_updates": _json_loads(r["memory_updates_json"], {}),
                "prompt_context_preview": r["prompt_context_preview"],
                "created_at": r["created_at"],
            }
            for r in seg_rows
        ]

        characters = [
            {
                "id": r["id"],
                "name": r["name"],
                "role": r["role"],
                "archetype": r["archetype"],
                "relationship": r["relationship"],
                "trust_score": r["trust_score"],
                "status": r["status"],
                "traits": _json_loads(r["traits_json"], []),
                "last_seen_location": r["last_seen_location"],
                "first_chapter": r["first_chapter"],
                "last_chapter": r["last_chapter"],
                "notes": r["notes"],
            }
            for r in char_rows
        ]

        events = [
            {
                "id": r["id"],
                "chapter_num": r["chapter_num"],
                "event_type": r["event_type"],
                "summary": r["summary"],
                "involved_characters": _json_loads(r["involved_characters_json"], []),
                "is_resolved": bool(r["is_resolved"]),
                "importance": r["importance"],
                "created_at": r["created_at"],
            }
            for r in event_rows
        ]

        return {
            "id": story_row["id"],
            "title": story_row["title"],
            "theme": story_row["theme"],
            "genre": story_row["genre"],
            "language": story_row["language"],
            "tone": story_row["tone"],
            "protagonist_name": story_row["protagonist_name"],
            "provider": story_row["provider"],
            "chapter_count": story_row["chapter_count"],
            "world_state": _json_loads(story_row["world_state_json"], {}),
            "pending_choices": _json_loads(story_row["pending_choices_json"], []),
            "memory_summary": story_row["memory_summary"],
            "created_at": story_row["created_at"],
            "updated_at": story_row["updated_at"],
            "segments": segments,
            "characters": characters,
            "events": events,
        }

    def save_chapter_turn(
        self,
        *,
        story_id: str,
        chapter_num: int,
        title: Optional[str] = None,
        provider: Optional[str] = None,
        user_decision: str,
        scene_title: str,
        location: str,
        narrative_text: str,
        recalled_characters: List[str],
        recalled_events: List[str],
        memory_updates: Dict[str, Any],
        prompt_context_preview: str,
        world_state: Dict[str, Any],
        pending_choices: List[Dict[str, Any]],
        memory_summary: str,
        character_upserts: List[Dict[str, Any]],
        new_events: List[Dict[str, Any]],
        resolved_event_ids: List[int],
    ) -> None:
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO segments (
                    story_id, chapter_num, user_decision, scene_title, location,
                    narrative_text, recalled_characters_json, recalled_events_json,
                    memory_updates_json, prompt_context_preview, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    story_id,
                    chapter_num,
                    user_decision,
                    scene_title,
                    location,
                    narrative_text,
                    _json_dumps(recalled_characters),
                    _json_dumps(recalled_events),
                    _json_dumps(memory_updates),
                    prompt_context_preview,
                    now,
                ),
            )

            for ch in character_upserts:
                name = str(ch["name"]).strip()
                if not name:
                    continue
                name_lower = name.lower()
                existing = conn.execute(
                    "SELECT * FROM characters WHERE story_id = ? AND name_lower = ?",
                    (story_id, name_lower),
                ).fetchone()

                if existing:
                    old_traits = _json_loads(existing["traits_json"], [])
                    merged_traits = list(
                        dict.fromkeys(old_traits + [str(t) for t in ch.get("traits", []) if t])
                    )[:8]
                    trust_delta = int(ch.get("trust_delta", 0))
                    new_trust = max(0, min(100, int(existing["trust_score"]) + trust_delta))
                    if "trust_score" in ch and ch["trust_score"] is not None and trust_delta == 0:
                        new_trust = max(0, min(100, int(ch["trust_score"])))

                    old_notes = existing["notes"] or ""
                    new_note = str(ch.get("notes", "")).strip()
                    if new_note and new_note not in old_notes:
                        combined_notes = (
                            f"{old_notes} | Ch.{chapter_num}: {new_note}".strip(" |")
                            if old_notes
                            else f"Ch.{chapter_num}: {new_note}"
                        )
                    else:
                        combined_notes = old_notes

                    conn.execute(
                        """
                        UPDATE characters
                        SET role = ?, archetype = ?, relationship = ?, trust_score = ?,
                            status = ?, traits_json = ?, last_seen_location = ?,
                            last_chapter = ?, notes = ?
                        WHERE id = ?
                        """,
                        (
                            ch.get("role") or existing["role"],
                            ch.get("archetype") or existing["archetype"],
                            ch.get("relationship") or existing["relationship"],
                            new_trust,
                            ch.get("status") or existing["status"],
                            _json_dumps(merged_traits),
                            ch.get("last_seen_location") or location or existing["last_seen_location"],
                            chapter_num,
                            combined_notes[-600:],
                            existing["id"],
                        ),
                    )
                else:
                    base_trust = int(ch.get("trust_score", 50))
                    base_trust = max(0, min(100, base_trust + int(ch.get("trust_delta", 0))))
                    note = str(ch.get("notes", "")).strip()
                    formatted_note = f"Ch.{chapter_num}: {note}" if note else ""
                    conn.execute(
                        """
                        INSERT INTO characters (
                            story_id, name, name_lower, role, archetype, relationship,
                            trust_score, status, traits_json, last_seen_location,
                            first_chapter, last_chapter, notes
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            story_id,
                            name,
                            name_lower,
                            ch.get("role", "Key Character"),
                            ch.get("archetype", "Companion"),
                            ch.get("relationship", "Acquaintance"),
                            base_trust,
                            ch.get("status", "Active"),
                            _json_dumps([str(t) for t in ch.get("traits", []) if t][:8]),
                            ch.get("last_seen_location") or location,
                            chapter_num,
                            chapter_num,
                            formatted_note[-600:],
                        ),
                    )

            for ev_id in resolved_event_ids:
                conn.execute(
                    "UPDATE events SET is_resolved = 1 WHERE id = ? AND story_id = ?",
                    (ev_id, story_id),
                )

            for ev in new_events:
                summary = str(ev.get("summary", "")).strip()
                if not summary:
                    continue
                conn.execute(
                    """
                    INSERT INTO events (
                        story_id, chapter_num, event_type, summary,
                        involved_characters_json, is_resolved, importance, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        story_id,
                        chapter_num,
                        ev.get("event_type", "plot"),
                        summary,
                        _json_dumps(ev.get("involved_characters", [])),
                        1 if ev.get("is_resolved") else 0,
                        int(ev.get("importance", 3)),
                        now,
                    ),
                )

            update_fields = [
                "chapter_count = ?",
                "world_state_json = ?",
                "pending_choices_json = ?",
                "memory_summary = ?",
                "updated_at = ?",
            ]
            params: List[Any] = [
                chapter_num,
                _json_dumps(world_state),
                _json_dumps(pending_choices),
                memory_summary,
                now,
            ]
            if title:
                update_fields.append("title = ?")
                params.append(title)
            if provider:
                update_fields.append("provider = ?")
                params.append(provider)
            params.append(story_id)

            conn.execute(
                f"UPDATE stories SET {', '.join(update_fields)} WHERE id = ?",
                tuple(params),
            )

    def delete_story(self, story_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM stories WHERE id = ?", (story_id,))
            return cur.rowcount > 0
