"""Core StorytellingAgent orchestrating memory retrieval, generation, and state updates."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from story_engine.database import StoryDatabase
from story_engine.llm_providers import generate_story_turn
from story_engine.prompts import build_memory_context_preview


def _clamp(value: int, low: int = 0, high: int = 100) -> int:
    return max(low, min(high, value))


class StorytellingAgent:
    """Autonomous storytelling agent with persistent character, event, and world memory."""

    def __init__(self, db: Optional[StoryDatabase] = None) -> None:
        self.db = db or StoryDatabase()

    def start_new_story(
        self,
        *,
        theme: str,
        genre: str = "Indian Noir / Monsoon Mystery",
        language: str = "English",
        tone: str = "Dramatic & Cinematic",
        protagonist_name: str = "Aarav",
        provider: str = "auto",
        runtime_config: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        clean_theme = (theme or "").strip()
        if not clean_theme:
            raise ValueError("Please provide a theme for your story.")

        clean_protagonist = (protagonist_name or "Aarav").strip() or "Aarav"
        initial_world_state = {
            "location": "Uncharted India",
            "time_of_day": "Dusk",
            "dharma": 50,
            "tension": 30,
            "inventory": [],
        }

        story_id = self.db.create_story(
            title="Untitled Story",
            theme=clean_theme,
            genre=genre,
            language=language,
            tone=tone,
            protagonist_name=clean_protagonist,
            provider=provider,
            world_state=initial_world_state,
            pending_choices=[],
            memory_summary="",
        )

        story = self.db.get_story_full(story_id)
        assert story is not None

        preview = build_memory_context_preview(
            story=story,
            characters=[],
            events=[],
            user_decision="INITIATE STORY",
        )

        payload, provider_used, warning = generate_story_turn(
            story=story,
            characters=[],
            events=[],
            recent_segments=[],
            user_decision="",
            next_chapter_num=1,
            requested_provider=provider,
            runtime_config=runtime_config,
        )

        self._commit_turn(
            story=story,
            payload=payload,
            chapter_num=1,
            user_decision=f"Theme chosen: {clean_theme}",
            prompt_context_preview=preview,
            provider_used=provider_used,
            is_opening=True,
        )

        updated = self.db.get_story_full(story_id)
        return {
            "story": updated,
            "provider_used": provider_used,
            "warning": warning,
        }

    def advance_story(
        self,
        *,
        story_id: str,
        decision_text: Optional[str] = None,
        choice_id: Optional[str] = None,
        provider: Optional[str] = None,
        runtime_config: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        story = self.db.get_story_full(story_id)
        if not story:
            raise KeyError(f"Story '{story_id}' not found.")

        resolved_decision = (decision_text or "").strip()
        if not resolved_decision and choice_id:
            for ch in story.get("pending_choices", []):
                if ch.get("id") == choice_id:
                    resolved_decision = ch.get("label", "").strip()
                    break

        if not resolved_decision:
            raise ValueError("Please select a choice or enter a custom decision.")

        next_chapter = int(story["chapter_count"]) + 1
        characters = story.get("characters", [])
        events = story.get("events", [])
        segments = story.get("segments", [])

        preview = build_memory_context_preview(
            story=story,
            characters=characters,
            events=events,
            user_decision=resolved_decision,
        )

        effective_pref = provider or story.get("provider", "auto")
        payload, provider_used, warning = generate_story_turn(
            story=story,
            characters=characters,
            events=events,
            recent_segments=segments,
            user_decision=resolved_decision,
            next_chapter_num=next_chapter,
            requested_provider=effective_pref,
            runtime_config=runtime_config,
        )

        self._commit_turn(
            story=story,
            payload=payload,
            chapter_num=next_chapter,
            user_decision=resolved_decision,
            prompt_context_preview=preview,
            provider_used=provider_used,
            is_opening=False,
        )

        updated = self.db.get_story_full(story_id)
        return {
            "story": updated,
            "provider_used": provider_used,
            "warning": warning,
        }

    def _commit_turn(
        self,
        *,
        story: Dict[str, Any],
        payload: Dict[str, Any],
        chapter_num: int,
        user_decision: str,
        prompt_context_preview: str,
        provider_used: str,
        is_opening: bool,
    ) -> None:
        ws = dict(story.get("world_state", {}))
        new_location = str(payload.get("location") or ws.get("location") or "India").strip()
        new_time = str(payload.get("time_of_day") or ws.get("time_of_day") or "Dusk").strip()

        inventory: List[str] = list(ws.get("inventory", []))
        added_items = [str(i).strip() for i in payload.get("inventory_added", []) if str(i).strip()]
        removed_items = {str(i).strip().lower() for i in payload.get("inventory_removed", []) if str(i).strip()}
        inventory = [item for item in inventory if item.lower() not in removed_items]
        for item in added_items:
            if item not in inventory:
                inventory.append(item)

        meters = payload.get("meter_changes") or {}
        dharma = _clamp(int(ws.get("dharma", 50)) + int(meters.get("dharma_delta", 0)))
        tension = _clamp(int(ws.get("tension", 30)) + int(meters.get("tension_delta", 0)))

        updated_world_state = {
            "location": new_location,
            "time_of_day": new_time,
            "dharma": dharma,
            "tension": tension,
            "inventory": inventory,
        }

        # Match any resolved event summaries back to stored event IDs
        resolved_ids: List[int] = []
        resolved_phrases = [
            str(s).strip().lower()
            for s in payload.get("resolved_event_summaries", [])
            if str(s).strip()
        ]
        if resolved_phrases:
            for ev in story.get("events", []):
                if ev.get("is_resolved"):
                    continue
                ev_sum = ev.get("summary", "").lower()
                if any(phrase in ev_sum or ev_sum in phrase for phrase in resolved_phrases):
                    resolved_ids.append(int(ev["id"]))

        raw_choices = payload.get("choices") or []
        choices: List[Dict[str, Any]] = []
        for idx, ch in enumerate(raw_choices[:4], start=1):
            if isinstance(ch, dict) and ch.get("label"):
                choices.append(
                    {
                        "id": str(ch.get("id") or f"choice_{idx}"),
                        "label": str(ch["label"]).strip(),
                        "consequence_hint": str(ch.get("consequence_hint", "")).strip(),
                        "approach": str(ch.get("approach", "Investigative")).strip(),
                    }
                )
        if not choices:
            choices = [
                {
                    "id": "choice_1",
                    "label": "Press forward carefully and question those around you",
                    "consequence_hint": "Seeks clarity without escalating conflict",
                    "approach": "Investigative",
                },
                {
                    "id": "choice_2",
                    "label": "Take a bold risk to uncover the truth immediately",
                    "consequence_hint": "High stakes, dramatic consequences",
                    "approach": "Bold",
                },
            ]

        char_upserts = [
            c for c in (payload.get("new_or_updated_characters") or [])
            if isinstance(c, dict) and str(c.get("name", "")).strip()
        ]
        new_events = [
            e for e in (payload.get("new_events") or [])
            if isinstance(e, dict) and str(e.get("summary", "")).strip()
        ]

        recalled_chars = [str(x) for x in (payload.get("recalled_characters") or []) if str(x).strip()]
        recalled_events = [str(x) for x in (payload.get("recalled_events") or []) if str(x).strip()]

        memory_updates = {
            "characters_touched": [c.get("name") for c in char_upserts],
            "events_added": len(new_events),
            "events_resolved": len(resolved_ids),
            "inventory_added": added_items,
            "inventory_removed": list(removed_items),
            "dharma": dharma,
            "tension": tension,
            "provider_used": provider_used,
        }

        title_to_save = str(payload.get("story_title") or "").strip() if is_opening else None
        if is_opening and not title_to_save:
            title_to_save = story.get("title")

        self.db.save_chapter_turn(
            story_id=story["id"],
            chapter_num=chapter_num,
            title=title_to_save,
            provider=provider_used if is_opening else None,
            user_decision=user_decision,
            scene_title=str(payload.get("scene_title") or f"Chapter {chapter_num}").strip(),
            location=new_location,
            narrative_text=str(payload.get("narrative") or "").strip(),
            recalled_characters=recalled_chars,
            recalled_events=recalled_events,
            memory_updates=memory_updates,
            prompt_context_preview=prompt_context_preview,
            world_state=updated_world_state,
            pending_choices=choices,
            memory_summary=str(payload.get("memory_summary") or story.get("memory_summary") or "").strip(),
            character_upserts=char_upserts,
            new_events=new_events,
            resolved_event_ids=resolved_ids,
        )

    def export_markdown(self, story_id: str) -> str:
        story = self.db.get_story_full(story_id)
        if not story:
            raise KeyError(f"Story '{story_id}' not found.")

        lines = [
            f"# {story['title']}",
            f"**Theme:** {story['theme']}  ",
            f"**Genre:** {story['genre']} | **Language:** {story['language']} | **Tone:** {story['tone']}  ",
            f"**Protagonist:** {story['protagonist_name']} | **Chapters:** {story['chapter_count']}",
            "",
            "---",
            "",
        ]

        for seg in story["segments"]:
            lines.append(f"## Chapter {seg['chapter_num']}: {seg['scene_title']}")
            lines.append(f"*Location: {seg['location']}*")
            if seg["chapter_num"] > 1 and seg["user_decision"]:
                lines.append(f"> **Your Decision:** {seg['user_decision']}")
            lines.append("")
            lines.append(seg["narrative_text"])
            lines.append("")

        lines.append("---")
        lines.append("## Memory Vault: Remembered Characters")
        for ch in story["characters"]:
            traits = ", ".join(ch.get("traits", []))
            lines.append(
                f"- **{ch['name']}** ({ch['role']} · {ch['archetype']}) — "
                f"Relationship: *{ch['relationship']}*, Trust: `{ch['trust_score']}/100`, "
                f"Status: `{ch['status']}` | Traits: {traits}  \n  Notes: {ch['notes']}"
            )

        lines.append("")
        lines.append("## Event & Causal Memory Log")
        for ev in story["events"]:
            state = "Resolved" if ev["is_resolved"] else "Open Thread"
            lines.append(f"- **[Ch.{ev['chapter_num']} · {state}]** {ev['summary']}")

        return "\n".join(lines)
