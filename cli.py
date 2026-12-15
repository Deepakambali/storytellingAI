"""Terminal-only interactive CLI for StoryWeave Storytelling Agent."""

from __future__ import annotations

import os
import sys
import textwrap
from typing import Any, Dict, List, Optional

from app import INDIAN_PRESETS, _load_dotenv_if_present
from story_engine.agent import StorytellingAgent
from story_engine.builtin_engine import GENRE_PACKS
from story_engine.database import StoryDatabase
from story_engine.llm_providers import resolve_effective_provider


def _configure_utf8_console() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")


def _wrap(text: str, width: int = 84) -> str:
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    return "\n\n".join(textwrap.fill(p, width=width) for p in paragraphs)


def _hr(char: str = "-", length: int = 84) -> str:
    return char * length


def _prompt_choice(label: str, options: List[str], default_idx: int = 0) -> str:
    print(f"\n{label}")
    for idx, opt in enumerate(options, start=1):
        marker = " (default)" if idx - 1 == default_idx else ""
        print(f"  [{idx}] {opt}{marker}")
    raw = input("Select number: ").strip()
    if not raw:
        return options[default_idx]
    if raw.isdigit():
        num = int(raw)
        if 1 <= num <= len(options):
            return options[num - 1]
    return options[default_idx]


def _print_chapter(story: Dict[str, Any], segment: Dict[str, Any], warning: Optional[str] = None) -> None:
    ws = story.get("world_state", {})
    print("\n" + _hr("="))
    print(f"STORY: {story['title']}  |  PROTAGONIST: {story['protagonist_name']}")
    print(
        f"Chapter {segment['chapter_num']}: {segment['scene_title']}  |  "
        f"Location: {segment['location']}"
    )
    print(
        f"Atmosphere: {ws.get('time_of_day', 'Dusk')}  |  "
        f"Dharma: {ws.get('dharma', 50)}/100  |  "
        f"Tension: {ws.get('tension', 30)}/100"
    )
    inv = ws.get("inventory", [])
    print(f"Clues/Relics: {', '.join(inv) if inv else 'None'}")
    print(_hr("="))

    if warning:
        print(f"[Notice] {warning}\n")

    if segment["chapter_num"] > 1 and segment.get("user_decision"):
        print(f"> Your Decision: {segment['user_decision']}\n")

    print(_wrap(segment["narrative_text"]))

    recalled_chars = segment.get("recalled_characters") or []
    recalled_events = segment.get("recalled_events") or []
    if recalled_chars or recalled_events:
        print("\n" + _hr("."))
        if recalled_chars:
            print(f"[Memory Recall - Characters]: {', '.join(recalled_chars)}")
        if recalled_events:
            print(f"[Memory Callback - Events]: {' | '.join(recalled_events)}")
        print(_hr("."))


def _print_memory_vault(story: Dict[str, Any]) -> None:
    print("\n" + _hr("*"))
    print("MEMORY VAULT (Remembered Characters, Events & World State)")
    print(_hr("*"))
    chars = story.get("characters", [])
    print(f"\nRemembered Characters ({len(chars)}):")
    if not chars:
        print("  (None yet)")
    for ch in chars:
        traits = ", ".join(ch.get("traits", []))
        print(
            f"  - {ch['name']} ({ch['role']} | {ch['archetype']}) | "
            f"{ch['relationship']} | Trust: {ch['trust_score']}/100 | Status: {ch['status']}"
        )
        print(
            f"    Last seen: {ch.get('last_seen_location', 'Unknown')} (Ch.{ch['last_chapter']}) | "
            f"Traits: [{traits}]"
        )
        if ch.get("notes"):
            print(f"    Notes: {ch['notes']}")

    events = story.get("events", [])
    print(f"\nEvent & Causal Timeline ({len(events)}):")
    if not events:
        print("  (None yet)")
    for ev in events:
        status = "RESOLVED" if ev["is_resolved"] else "OPEN THREAD"
        print(f"  - [Ch.{ev['chapter_num']} | {ev['event_type'].upper()} | {status}] {ev['summary']}")

    print(f"\nRunning Saga Summary:\n  {story.get('memory_summary', '')}")
    print(_hr("*"))


def _start_new_story_flow(agent: StorytellingAgent) -> Optional[Dict[str, Any]]:
    print("\n" + _hr("-"))
    print("START A NEW INTERACTIVE INDIAN STORY")
    print(_hr("-"))
    print("  [0] Enter your own custom theme")
    for idx, preset in enumerate(INDIAN_PRESETS, start=1):
        print(f"  [{idx}] {preset['title']} ({preset['genre']} - {preset['language']})")

    pick = input("\nChoose 0 for custom or 1-6 for a quick-start theme [0]: ").strip()
    if pick.isdigit() and 1 <= int(pick) <= len(INDIAN_PRESETS):
        preset = INDIAN_PRESETS[int(pick) - 1]
        theme = preset["theme"]
        genre = preset["genre"]
        language = preset["language"]
        tone = preset["tone"]
        protagonist = preset["protagonist"]
        print(f"\nSelected Preset: {preset['title']}")
        print(f"Theme: {theme}")
    else:
        theme = input("\nEnter your story theme or premise: ").strip()
        if not theme:
            print("Theme cannot be empty.")
            return None
        genre = _prompt_choice("Choose Genre / Yuga:", list(GENRE_PACKS.keys()), 0)
        language = _prompt_choice("Choose Language:", ["English", "Hinglish", "Hindi"], 0)
        tone = _prompt_choice(
            "Choose Tone:",
            ["Dramatic & Cinematic", "Mystical & Poetic", "Thrilling & Suspenseful", "Humorous & Witty"],
            0,
        )
        protagonist = input("\nProtagonist Name [Aarav]: ").strip() or "Aarav"

    effective, _ = resolve_effective_provider("auto")
    print(f"\nGenerating Chapter 1 (Engine: {effective})...")
    result = agent.start_new_story(
        theme=theme,
        genre=genre,
        language=language,
        tone=tone,
        protagonist_name=protagonist,
        provider="auto",
    )
    story = result["story"]
    _print_chapter(story, story["segments"][-1], result.get("warning"))
    return story


def _resume_story_flow(db: StoryDatabase) -> Optional[Dict[str, Any]]:
    stories = db.list_stories()
    if not stories:
        print("\nNo saved stories found yet. Start a new story first.")
        return None
    print("\nSaved Stories:")
    for idx, s in enumerate(stories, start=1):
        print(
            f"  [{idx}] {s['title']} | Ch.{s['chapter_count']} | "
            f"{s['character_count']} chars | {s['language']} ({s['id']})"
        )
    raw = input("\nEnter story number to resume (or blank to cancel): ").strip()
    if not raw or not raw.isdigit():
        return None
    pos = int(raw)
    if not (1 <= pos <= len(stories)):
        print("Invalid selection.")
        return None
    story = db.get_story_full(stories[pos - 1]["id"])
    if story and story["segments"]:
        _print_chapter(story, story["segments"][-1])
    return story


def _play_story_loop(agent: StorytellingAgent, story: Dict[str, Any]) -> str:
    """Interactive decision loop for an active story. Returns 'menu' or 'quit'."""
    while True:
        choices = story.get("pending_choices", [])
        print(f"\nWhat will {story['protagonist_name']} do next?")
        for idx, ch in enumerate(choices, start=1):
            hint = f" — {ch['consequence_hint']}" if ch.get("consequence_hint") else ""
            print(f"  [{idx}] [{ch.get('approach', 'Choice')}] {ch['label']}{hint}")
        print("\nEnter choice number, type your own custom decision, or use:")
        print("  /memory (view characters & events) | /context (prompt memory) | /export | /menu | /quit")

        user_input = input("\nYour decision > ").strip()
        if not user_input:
            continue

        cmd = user_input.lower()
        if cmd in ("/quit", "quit", "exit"):
            return "quit"
        if cmd in ("/menu", "menu"):
            return "menu"
        if cmd in ("/memory", "memory"):
            _print_memory_vault(story)
            continue
        if cmd in ("/context", "context"):
            latest = story["segments"][-1]
            print("\n" + _hr("-"))
            print("AGENT MEMORY CONTEXT INJECTED FOR LATEST CHAPTER:")
            print(latest.get("prompt_context_preview", "(None)"))
            print(_hr("-"))
            continue
        if cmd in ("/export", "export"):
            md = agent.export_markdown(story["id"])
            out_path = os.path.abspath(f"story-{story['id']}.md")
            with open(out_path, "w", encoding="utf-8") as fh:
                fh.write(md)
            print(f"\nExported story chronicle to: {out_path}")
            continue

        choice_id: Optional[str] = None
        decision_text: Optional[str] = None
        if user_input.isdigit() and 1 <= int(user_input) <= len(choices):
            choice_id = choices[int(user_input) - 1]["id"]
        else:
            decision_text = user_input

        print("\nWeaving next chapter from remembered characters and your decision...")
        res = agent.advance_story(
            story_id=story["id"],
            choice_id=choice_id,
            decision_text=decision_text,
        )
        story = res["story"]
        _print_chapter(story, story["segments"][-1], res.get("warning"))


def run_cli(db_path: Optional[str] = None) -> None:
    _configure_utf8_console()
    _load_dotenv_if_present()
    db = StoryDatabase(db_path=db_path) if db_path else StoryDatabase()
    agent = StorytellingAgent(db=db)

    print(_hr("="))
    print("  StoryWeave — Autonomous Interactive Indian Storytelling Agent (Terminal CLI)")
    print(_hr("="))

    while True:
        print("\nMAIN MENU:")
        print("  [1] Start a New Interactive Story")
        print("  [2] Resume a Saved Story")
        print("  [3] Exit")
        action = input("Select [1-3]: ").strip()

        if action == "1":
            story = _start_new_story_flow(agent)
            if story:
                nxt = _play_story_loop(agent, story)
                if nxt == "quit":
                    break
        elif action == "2":
            story = _resume_story_flow(db)
            if story:
                nxt = _play_story_loop(agent, story)
                if nxt == "quit":
                    break
        elif action in ("3", "q", "quit", "exit"):
            break
        else:
            print("Please enter 1, 2, or 3.")

    print("\nGoodbye! Your stories remain saved in SQLite.")


if __name__ == "__main__":
    try:
        run_cli()
    except (KeyboardInterrupt, EOFError):
        print("\nSession ended.")
