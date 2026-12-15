"""Prompt engineering and memory context serialization for StoryWeave."""

from __future__ import annotations

import json
from typing import Any, Dict, List


LANGUAGE_INSTRUCTIONS = {
    "English": (
        "Write in evocative, vivid Indian English with natural cultural texture "
        "(e.g., familiar Indian places, idioms, sensory details like monsoon rain, "
        "filter coffee, temple bells, bustling bazaars, or chai)."
    ),
    "Hinglish": (
        "Write in natural, cinematic Hinglish — expressive English prose woven seamlessly "
        "with conversational Hindi dialogues and phrases in Roman script (like a crisp "
        "modern Indian web-series or thriller)."
    ),
    "Hindi": (
        "Write the narrative, scene titles, and user choices in rich, fluent Hindi "
        "(Devanagari script), while keeping JSON keys in English."
    ),
}


def build_memory_context_preview(
    *,
    story: Dict[str, Any],
    characters: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    user_decision: str,
) -> str:
    """Create a transparent, human-readable memory block sent to the AI agent."""
    world_state = story.get("world_state", {})
    lines = [
        f"THEME: {story.get('theme', '')}",
        f"GENRE: {story.get('genre', '')} | TONE: {story.get('tone', '')} | LANGUAGE: {story.get('language', 'English')}",
        f"PROTAGONIST: {story.get('protagonist_name', 'Aarav')}",
        (
            f"WORLD STATE: Location={world_state.get('location', 'Unknown')}, "
            f"Time={world_state.get('time_of_day', 'Dusk')}, "
            f"Dharma={world_state.get('dharma', 50)}/100, "
            f"Tension={world_state.get('tension', 35)}/100"
        ),
        f"INVENTORY / CLUES: {', '.join(world_state.get('inventory', [])) or 'None yet'}",
    ]

    if characters:
        lines.append("REMEMBERED CHARACTERS:")
        for ch in characters[:10]:
            traits = ", ".join(ch.get("traits", [])[:4]) or "unrevealed"
            lines.append(
                f"  - {ch['name']} ({ch['role']}, {ch['archetype']}): "
                f"relationship={ch['relationship']}, trust={ch['trust_score']}/100, "
                f"status={ch['status']}, last_seen={ch.get('last_seen_location', 'unknown')}, "
                f"traits=[{traits}]. Notes: {ch.get('notes', '')}"
            )
    else:
        lines.append("REMEMBERED CHARACTERS: None introduced yet.")

    unresolved = [e for e in events if not e.get("is_resolved")]
    recent_events = events[-6:]
    if recent_events or unresolved:
        lines.append("STORY MEMORY & UNRESOLVED THREADS:")
        seen_ids = set()
        for ev in (unresolved[:5] + recent_events):
            if ev.get("id") in seen_ids:
                continue
            seen_ids.add(ev.get("id"))
            tag = "OPEN THREAD" if not ev.get("is_resolved") else "RESOLVED"
            lines.append(
                f"  - [Ch.{ev['chapter_num']} | {ev['event_type'].upper()} | {tag}] {ev['summary']}"
            )

    if story.get("memory_summary"):
        lines.append(f"RUNNING SAGA SUMMARY: {story['memory_summary']}")

    if user_decision:
        lines.append(f"LATEST USER DECISION: {user_decision}")

    return "\n".join(lines)


def build_llm_messages(
    *,
    story: Dict[str, Any],
    characters: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    recent_segments: List[Dict[str, Any]],
    user_decision: str,
    next_chapter_num: int,
) -> Dict[str, str]:
    """Build system and user prompts for external LLM JSON generation."""
    language = story.get("language", "English")
    lang_guide = LANGUAGE_INSTRUCTIONS.get(language, LANGUAGE_INSTRUCTIONS["English"])
    memory_block = build_memory_context_preview(
        story=story,
        characters=characters,
        events=events,
        user_decision=user_decision,
    )

    recent_excerpt = ""
    if recent_segments:
        last_seg = recent_segments[-1]
        recent_excerpt = (
            f"\nPREVIOUS CHAPTER (Ch.{last_seg['chapter_num']} - {last_seg['scene_title']}):\n"
            f"{last_seg['narrative_text'][-1200:]}\n"
        )

    system_prompt = (
        "You are StoryWeave, an autonomous interactive storytelling AI built for an Indian audience.\n"
        "Your hallmark is CONTINUITY AND MEMORY:\n"
        "1. Never forget previously introduced characters, their trust level, traits, or status.\n"
        "2. Directly modify the unfolding plot based on the user's latest decision.\n"
        "3. Regularly weave callbacks to earlier chapters, unresolved plot threads, and past user choices.\n"
        "4. Ground the world in authentic Indian geography, culture, dialogue cadence, and sensory atmosphere.\n"
        f"5. {lang_guide}\n\n"
        "You MUST return ONLY valid JSON matching this exact schema (no markdown fences):\n"
        + json.dumps(
            {
                "story_title": "Evocative title (keep existing title if chapter > 1)",
                "scene_title": "Short evocative title for this chapter",
                "location": "Specific Indian setting/location for this scene",
                "time_of_day": "e.g. Monsoon Midnight / Dawn on the Ghats",
                "narrative": "3-4 rich paragraphs (220-340 words) advancing the story, honoring the user's decision and recalling past characters/events.",
                "recalled_characters": ["Names of previously introduced characters referenced or appearing in this chapter"],
                "recalled_events": ["Short descriptions of past events or user choices explicitly echoed in this chapter"],
                "new_or_updated_characters": [
                    {
                        "name": "Character Name",
                        "role": "Role in the story",
                        "archetype": "Ally | Mentor | Rival | Informant | Antagonist | Mystery Figure",
                        "relationship": "e.g. Wary Ally, Loyal Friend, Suspicious Official",
                        "trust_delta": 0,
                        "status": "Active | Allied | Suspicious | Missing | Injured | Exposed",
                        "traits": ["trait1", "trait2"],
                        "last_seen_location": "Location",
                        "notes": "One concise sentence on what happened with them in this chapter"
                    }
                ],
                "new_events": [
                    {
                        "event_type": "plot | decision | consequence | callback",
                        "summary": "Concise 1-sentence factual event summary for long-term memory",
                        "involved_characters": ["Name1"],
                        "is_resolved": False,
                        "importance": 4
                    }
                ],
                "resolved_event_summaries": ["Exact or partial summary of any prior open thread resolved in this chapter"],
                "inventory_added": ["Any new clue, object, or artifact gained"],
                "inventory_removed": ["Any item used, lost, or given away"],
                "meter_changes": {"dharma_delta": 0, "tension_delta": 5},
                "memory_summary": "Updated 2-3 sentence cumulative summary of the entire saga so far",
                "choices": [
                    {
                        "id": "choice_1",
                        "label": "Actionable decision label",
                        "consequence_hint": "Brief hint of risk or direction",
                        "approach": "Dharma | Cunning | Bold | Investigative"
                    }
                ]
            },
            indent=2,
        )
    )

    if next_chapter_num == 1:
        user_prompt = (
            f"Begin Chapter 1 of a brand-new interactive Indian story.\n"
            f"{memory_block}\n\n"
            "Introduce 2 memorable Indian characters with distinct voices/traits, establish an atmospheric "
            "Indian setting, plant at least 1 intriguing unresolved mystery/hook and 1 clue/item, and give "
            "the user 3-4 compelling choices to steer Chapter 2."
        )
    else:
        user_prompt = (
            f"Continue the story into Chapter {next_chapter_num}.\n"
            f"{memory_block}\n"
            f"{recent_excerpt}\n"
            f"The user decided: \"{user_decision}\"\n\n"
            "Show immediate, believable consequences of this decision. Bring back or reference at least one "
            "previously remembered character or unresolved thread where natural, update trust/status/world state, "
            "and end on a dramatic hinge with 3-4 distinct next choices."
        )

    return {"system": system_prompt, "user": user_prompt}
