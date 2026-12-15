"""Autonomous offline Indian storytelling engine with deterministic memory & callbacks."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List, Optional, Tuple


GENRE_PACKS: Dict[str, Dict[str, Any]] = {
    "Mythological / Itihasa": {
        "locations": [
            "Submerged Ghats of Ancient Dwarka",
            "Ashram of Sage Agastya in the Vindhyas",
            "Ruined Mandapam of Hastinapura",
            "Surya Kund Stepwell at Modhera",
            "Sanctum of the Forgotten Astra, Naimisharanya",
        ],
        "times": ["Brahma Muhurta (Pre-Dawn)", "Blood-Moon Eclipse", "Kartik Purnima Dusk", "Twilight Sandhya"],
        "characters": [
            {"name": "Acharya Vedavyas Shastri", "role": "Keeper of Palm-Leaf Sutras", "archetype": "Mentor", "traits": ["cryptic", "scholarly", "bound by oath"]},
            {"name": "Devi Tara", "role": "Guardian of the Temple Seal", "archetype": "Ally", "traits": ["fierce", "observant", "devoted"]},
            {"name": "Senapati Rudra", "role": "Rogue Charioteer of the Shadow Clan", "archetype": "Rival", "traits": ["ambitious", "disciplined", "unforgiving"]},
            {"name": "Kavi Somnath", "role": "Wandering Bard of the Sabhas", "archetype": "Informant", "traits": ["eloquent", "connected", "secretive"]},
        ],
        "artifacts": ["Copper-plate Yantra", "Rudraksha Cipher Bead", "Shattered Conch Seal", "Ashtadhatu Key"],
    },
    "Indian Noir / Monsoon Mystery": {
        "locations": [
            "Dadar Junction Platform 4 in Pouring Rain",
            "Old Irani Cafe near Horniman Circle, Mumbai",
            "Misty Tea Estate Bungalow, Darjeeling",
            "Backroom Archive of the Evening Chronicle, Kolkata",
            "Abandoned Textile Mill in Lower Parel",
        ],
        "times": ["2:15 AM Monsoon Squall", "Cloudburst Evening", "Foggy 5:40 AM Dawn", "Power-Cut Midnight"],
        "characters": [
            {"name": "Inspector Meera Kulkarni", "role": "Crime Branch Detective", "archetype": "Rival", "traits": ["sharp-eyed", "by-the-book", "skeptical"]},
            {"name": "Rustom Irani", "role": "Night-Shift Cafe Owner & Fixer", "archetype": "Informant", "traits": ["street-smart", "loyal to regulars", "cautious"]},
            {"name": "Advocate Kabir Sen", "role": "Corporate Defence Lawyer", "archetype": "Mystery Figure", "traits": ["polished", "guarded", "calculating"]},
            {"name": "Nandini Rao", "role": "Investigative Photojournalist", "archetype": "Ally", "traits": ["fearless", "impatient", "resourceful"]},
        ],
        "artifacts": ["Water-Stained Train Ticket", "Encrypted Burner SIM", "Brass Locker Key #407", "Negative Film Strip"],
    },
    "Historical / Royal Intrigue": {
        "locations": [
            "Diwan-i-Khas Candlelit Corridor, Jaipur",
            "Granite Ramparts of Raigad Fort",
            "Royal Spice Bazaar of Hampi",
            "Secret Tunnel beneath Amber Haveli",
            "Darbar Hall of Tanjore Palace",
        ],
        "times": ["Torchlit Watch (Pahar 3)", "Misty Sahyadri Dawn", "Royal Durbar Sunset", "Diwali Eve"],
        "characters": [
            {"name": "Mahamantri Raghuveer", "role": "Chief Strategist of the Court", "archetype": "Mystery Figure", "traits": ["shrewd", "patient", "politically ruthless"]},
            {"name": "Zoya Begum", "role": "Royal Calligrapher & Cipher-Breaker", "archetype": "Ally", "traits": ["perceptive", "calm under pressure", "witty"]},
            {"name": "Thakur Zorawar Singh", "role": "Commander of the Border Garrison", "archetype": "Rival", "traits": ["proud", "blunt", "territorial"]},
            {"name": "Vaidya Charaka", "role": "Palace Physician", "archetype": "Mentor", "traits": ["wise", "gentle", "knows royal secrets"]},
        ],
        "artifacts": ["Signet Wax Seal", "Coded Persian-Sanskrit Scroll", "Vial of Neelam Ink", "Hidden Map of the Bawri"],
    },
    "Desi Sci-Fi / Solarpunk": {
        "locations": [
            "ISRO Vikram-9 Lunar Relay Dome",
            "Solar-Sail Skyport over Neo-Varanasi",
            "Hydroponic Monsoon Tower, Bengaluru Sector 7",
            "Sub-Oceanic Cable Vault off Kochi",
            "Quantum Observatory at Hanle, Ladakh",
        ],
        "times": ["Solar-Cycle 04:20", "Geomagnetic Storm Watch", "Orbit Eclipse Window", "Midnight Data-Sync"],
        "characters": [
            {"name": "Dr. Ananya Subramanyam", "role": "Lead Quantum Architect", "archetype": "Ally", "traits": ["brilliant", "sleep-deprived", "ethical"]},
            {"name": "Commander Vikramaditya", "role": "Orbital Security Chief", "archetype": "Rival", "traits": ["stern", "tactical", "distrustful of outsiders"]},
            {"name": "Golu-9 (Tark)", "role": "Modified Rickshaw-Core AI Drone", "archetype": "Informant", "traits": ["sarcastic", "encyclopedic", "fiercely loyal"]},
            {"name": "Prof. Harishankar Bose", "role": "Exiled Cryo-Physicist", "archetype": "Mentor", "traits": ["eccentric", "visionary", "haunted by past"]},
        ],
        "artifacts": ["NavIC Biometric Shard", "Black-Box Telemetry Core", "Solar-Keyed Neural Drive", "Encrypted Chandrayaan Log"],
    },
    "Rural Folklore / Magic Realism": {
        "locations": [
            "Hundred-Year-Old Banyan Courtyard in Bastar",
            "Lamp-Lit Yakshagana Stage, Udupi",
            "Misty Bamboo Ferry on the Brahmaputra",
            "Kumbharwada Potter's Kiln at Dusk",
            "Terracotta Shrine at the Edge of Sundarbans",
        ],
        "times": ["Amavasya (New Moon) Night", "First Monsoon Thunder", "Lantern Dusk", "Cock-Crow Dawn"],
        "characters": [
            {"name": "Dadi Rukmini", "role": "Village Storyteller & Herbalist", "archetype": "Mentor", "traits": ["warm", "cryptic", "remembers old pacts"]},
            {"name": "Bhairav Ojha", "role": "Mask-Carver of the Night Troupe", "archetype": "Mystery Figure", "traits": ["intense", "superstitious", "protective"]},
            {"name": "Lakshmi", "role": "Ferrywoman of the Mist River", "archetype": "Ally", "traits": ["brave", "quiet", "unafraid of spirits"]},
            {"name": "Sarpanch Mahendra", "role": "Ambitious Village Headman", "archetype": "Rival", "traits": ["boastful", "secretive", "greedy"]},
        ],
        "artifacts": ["Carved Wooden Yaksha Mask", "Sacred Vermilion Thread", "Brass Bell Without a Clapper", "Pressed Parijat Leaf"],
    },
    "Contemporary / Family & Startup Drama": {
        "locations": [
            "Heritage Bookstore on College Street, Kolkata",
            "Rooftop Chai Tapri in Koramangala, Bengaluru",
            "Ancestral Courtyard House in Mylapore, Chennai",
            "Overnight Sleeper Coach on the Rajdhani Express",
            "Old Family Haveli Courtyard, Lucknow",
        ],
        "times": ["Sunday Filter-Coffee Morning", "Late-Night Chai Break", "Festive Dhanteras Evening", "Rainy Friday Rush Hour"],
        "characters": [
            {"name": "Nana Deshmukh", "role": "Stubborn Patriarch & Retired Archivist", "archetype": "Mentor", "traits": ["traditional", "sharp-tongued", "secretly proud"]},
            {"name": "Riya Chatterjee", "role": "Co-Founder & Childhood Rival", "archetype": "Rival", "traits": ["ambitious", "pragmatic", "witty"]},
            {"name": "Samarth 'Sam' Verma", "role": "Loyal Friend & Streetwise Lawyer", "archetype": "Ally", "traits": ["optimistic", "reliable", "overthinks"]},
            {"name": "Mrs. Kamla Iyer", "role": "All-Knowing Neighbour", "archetype": "Informant", "traits": ["observant", "dramatic", "kind-hearted"]},
        ],
        "artifacts": ["Yellowed 1984 Ledger", "Unposted Handwritten Letter", "Duplicate Brass House Key", "Signed Term-Sheet Draft"],
    },
}


CITY_HINTS = {
    "mumbai": "Marine Drive & Dadar Local, Mumbai",
    "bombay": "Colaba Causeway, Mumbai",
    "delhi": "Chandni Chowk & Old Delhi Lanes",
    "jaipur": "Pink City Haveli Courtyard, Jaipur",
    "varanasi": "Dashashwamedh Ghat, Varanasi",
    "banaras": "Assi Ghat, Banaras",
    "kashi": "Manikarnika Alleyways, Kashi",
    "kolkata": "College Street & Howrah Fog, Kolkata",
    "bengaluru": "Indiranagar Chai Corner, Bengaluru",
    "bangalore": "Koramangala Tech-Alley, Bengaluru",
    "chennai": "Mylapore Temple Tank, Chennai",
    "hyderabad": "Charminar Pearl Bazaar, Hyderabad",
    "darjeeling": "Himalayan Toy-Train Mist, Darjeeling",
    "goa": "Fontainhas Lantern Quarter, Goa",
    "kerala": "Alleppey Backwaters at Dusk",
    "kochi": "Fort Kochi Chinese Fishing Nets",
    "lucknow": "Bara Imambara Courtyard, Lucknow",
    "isro": "ISRO Deep-Space Telemetry Bay, Sriharikota",
    "ladakh": "High-Altitude Hanle Ridge, Ladakh",
    "hampi": "Granite Ruins of Vijayanagara, Hampi",
}


def _pick(items: List[Any], seed_str: str, offset: int = 0) -> Any:
    digest = hashlib.sha256(seed_str.encode("utf-8")).hexdigest()
    idx = (int(digest[:8], 16) + offset) % len(items)
    return items[idx]


def _extract_theme_focus(theme: str) -> str:
    cleaned = re.sub(r"\s+", " ", theme).strip()
    if not cleaned:
        return "an ancient riddle hidden across India"
    return cleaned


def _detect_custom_location(theme: str, default_locations: List[str], seed: str) -> str:
    lower = theme.lower()
    for key, place in CITY_HINTS.items():
        if key in lower:
            return place
    return _pick(default_locations, seed)


def _analyze_user_decision(
    decision: str,
    characters: List[Dict[str, Any]],
    inventory: List[str],
) -> Dict[str, Any]:
    lower = decision.lower()
    mentioned_chars = [
        c["name"]
        for c in characters
        if c["name"].lower() in lower or c["name"].split()[0].lower() in lower
    ]
    mentioned_items = [item for item in inventory if item.lower() in lower]

    if any(w in lower for w in ["help", "trust", "share", "save", "protect", "truth", "honest", "forgive", "chai", "tea", "calm", "peace", "dharma"]):
        approach = "Dharma"
        trust_delta = 12
        dharma_delta = 10
        tension_delta = -4
    elif any(w in lower for w in ["confront", "fight", "attack", "demand", "challenge", "break", "force", "threat", "chase", "bold"]):
        approach = "Bold"
        trust_delta = -8
        dharma_delta = -2
        tension_delta = 14
    elif any(w in lower for w in ["sneak", "bluff", "bribe", "lie", "hide", "steal", "secret", "trap", "cunning", "trick"]):
        approach = "Cunning"
        trust_delta = -4
        dharma_delta = -6
        tension_delta = 10
    else:
        approach = "Investigative"
        trust_delta = 6
        dharma_delta = 4
        tension_delta = 6

    return {
        "approach": approach,
        "mentioned_chars": mentioned_chars,
        "mentioned_items": mentioned_items,
        "trust_delta": trust_delta,
        "dharma_delta": dharma_delta,
        "tension_delta": tension_delta,
    }


def _select_callback_memory(
    characters: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    chapter_num: int,
    mentioned_chars: List[str],
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """Pick a previously introduced character and earlier event to weave back into the plot."""
    chosen_char: Optional[Dict[str, Any]] = None
    if mentioned_chars:
        for ch in characters:
            if ch["name"] in mentioned_chars:
                chosen_char = ch
                break
    if not chosen_char and characters:
        # Prefer characters not updated in the immediate turn or with strong trust/distrust
        ordered = sorted(
            characters,
            key=lambda c: (c.get("last_chapter", 1), -abs(c.get("trust_score", 50) - 50)),
        )
        chosen_char = ordered[0]

    unresolved = [e for e in events if not e.get("is_resolved")]
    earlier = unresolved[0] if unresolved else (events[0] if events else None)
    if earlier and earlier.get("chapter_num") == chapter_num:
        earlier = None
    return chosen_char, earlier


def _format_choices(
    *,
    language: str,
    protagonist: str,
    primary_char: str,
    secondary_char: str,
    location: str,
    artifact: str,
    chapter_num: int,
    theme_focus: str,
) -> List[Dict[str, Any]]:
    if language == "Hindi":
        return [
            {
                "id": "choice_1",
                "label": f"{primary_char} पर भरोसा करें और '{artifact}' का सच साझा करें",
                "consequence_hint": "सहयोग बढ़ेगा, पर पुराना राज़ खुल सकता है",
                "approach": "Dharma",
            },
            {
                "id": "choice_2",
                "label": f"{secondary_char} का चुपके से पीछा करके असली साज़िश का पता लगाएं",
                "consequence_hint": "जोखिम भरा सुराग और नया मोड़",
                "approach": "Investigative",
            },
            {
                "id": "choice_3",
                "label": f"{location} में मौजूद सभी संदिग्धों को सीधी चुनौती दें",
                "consequence_hint": "तनाव तेज़ी से बढ़ेगा, तुरंत टकराव होगा",
                "approach": "Bold",
            },
        ]

    if language == "Hinglish":
        return [
            {
                "id": "choice_1",
                "label": f"{primary_char} ke saath haath milao aur '{artifact}' ka raaz kholo",
                "consequence_hint": "Trust badhega, par sach sabke saamne aa sakta hai",
                "approach": "Dharma",
            },
            {
                "id": "choice_2",
                "label": f"Chupchaap {secondary_char} ko track karo aur {location} ke hidden angle check karo",
                "consequence_hint": "High-risk investigation, naya clue mil sakta hai",
                "approach": "Investigative",
            },
            {
                "id": "choice_3",
                "label": f"Seedha confront karo — bina kisi deal ke apni shart rakho",
                "consequence_hint": "Tension peak par jayegi, alliance toot bhi sakti hai",
                "approach": "Bold",
            },
            {
                "id": "choice_4",
                "label": f"Ek smart bluff khelo taaki dushman khud galti kar baithe",
                "consequence_hint": "Cunning move — trust kam par control zyada",
                "approach": "Cunning",
            },
        ]

    return [
        {
            "id": "choice_1",
            "label": f"Trust {primary_char} and examine the '{artifact}' together",
            "consequence_hint": f"Builds alliance with {primary_char}, though secrets may surface",
            "approach": "Dharma",
        },
        {
            "id": "choice_2",
            "label": f"Investigate {location} quietly and shadow {secondary_char}",
            "consequence_hint": "Uncovers hidden motives behind the theme without tipping your hand",
            "approach": "Investigative",
        },
        {
            "id": "choice_3",
            "label": f"Confront {secondary_char} directly about {theme_focus[:42]}",
            "consequence_hint": "Escalates tension immediately and forces an open reveal",
            "approach": "Bold",
        },
        {
            "id": "choice_4",
            "label": f"Set a careful decoy using what you learned in Chapter {max(1, chapter_num - 1)}",
            "consequence_hint": "Calculated gamble that tests everyone's true loyalty",
            "approach": "Cunning",
        },
    ]


def generate_builtin_chapter(
    *,
    story: Dict[str, Any],
    characters: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    user_decision: str,
    next_chapter_num: int,
) -> Dict[str, Any]:
    """Generate a rich, stateful chapter using the built-in Indian storytelling engine."""
    genre = story.get("genre", "Indian Noir / Monsoon Mystery")
    pack = GENRE_PACKS.get(genre, GENRE_PACKS["Indian Noir / Monsoon Mystery"])
    theme = story.get("theme", "A hidden secret across India")
    theme_focus = _extract_theme_focus(theme)
    language = story.get("language", "English")
    tone = story.get("tone", "Dramatic & Cinematic")
    protagonist = story.get("protagonist_name", "Aarav")
    world_state = story.get("world_state", {})
    inventory: List[str] = list(world_state.get("inventory", []))

    seed = f"{story.get('id', 'new')}:{theme}:{next_chapter_num}:{user_decision}"
    location = _detect_custom_location(
        theme if next_chapter_num == 1 else f"{theme} {user_decision}",
        pack["locations"],
        seed,
    )
    if next_chapter_num > 1 and location == world_state.get("location"):
        location = _pick(pack["locations"], seed, offset=next_chapter_num)

    time_of_day = _pick(pack["times"], seed, offset=1)

    # Chapter 1: Establish world, introduce 2 characters, plant clue + unresolved thread
    if next_chapter_num == 1:
        char_a = dict(pack["characters"][0])
        char_b = dict(pack["characters"][1])
        artifact = pack["artifacts"][0]
        existing_title = (story.get("title") or "").strip()
        story_title = (
            _build_story_title(theme_focus, genre)
            if not existing_title or existing_title == "Untitled Story"
            else existing_title
        )

        if language == "Hindi":
            scene_title = "पहला सूत्र: अनकहा रहस्य"
            narrative = (
                f"{location} में {time_of_day} की ख़ामोशी अचानक एक अनजानी आहट से टूटती है। "
                f"{protagonist} के सामने वही सवाल खड़ा है जिसने इस पूरे सफ़र की नींव रखी—\"{theme_focus}\"।\n\n"
                f"तभी साए से निकलकर {char_a['name']} ({char_a['role']}) आगे आते हैं। उनकी आँखों में चिंता भी है और चेतावनी भी। "
                f"वे धीरे से {protagonist} के हाथ में '{artifact}' रखते हुए कहते हैं कि इसके पीछे {char_b['name']} ({char_b['role']}) का नाम जुड़ा है।\n\n"
                f"दूर मंदिर की घंटियों और हवा की सरसराहट के बीच {char_b['name']} भी वहीं पहुँच जाते हैं—नज़रें सीधी, मगर इरादे अब भी पहेली बने हुए हैं। "
                f"पहला कदम अब {protagonist} के फ़ैसले पर टिका है।"
            )
        elif language == "Hinglish":
            scene_title = "Chapter 1: Pehli Chingari"
            narrative = (
                f"{time_of_day} ka waqt tha aur {location} ki hawa mein ek ajeeb si bechaini tair rahi thi. "
                f"{protagonist} jaanta tha ki aaj ki raat sirf ek kissa nahi, balki \"{theme_focus}\" ka asli imtihaan hai.\n\n"
                f"Tabhi bheed ya andhere se nikal kar {char_a['name']} ({char_a['role']}) saamne aate hain. "
                f"Unhone chupchaap {protagonist} ko '{artifact}' thama diya aur fusfusaye: 'Yeh cheez {char_b['name']} ke paas nahi pahuchni chahiye—kam se kam bina sach jaane.'\n\n"
                f"Lekin der nahi hui thi ki {char_b['name']} ({char_b['role']}) khud wahan aa pahunche—ek thandi muskaan ke saath, jaise unhe pehle se pata tha ki {protagonist} yahan aayega. "
                f"Ab saara khel is baat par hai ki {protagonist} apna pehla daav kaise chalta hai."
            )
        else:
            scene_title = "The First Thread in the Mist"
            narrative = (
                f"Under the heavy air of {time_of_day}, {location} hummed with quiet secrets. "
                f"{protagonist} stood at the threshold of a deepening tangle centered on \"{theme_focus}\"—a mystery that had already drawn dangerous eyes.\n\n"
                f"Before the evening could settle, {char_a['name']}, known locally as the {char_a['role']}, stepped close enough to slip a '{artifact}' into {protagonist}'s palm. "
                f"'Keep this away from {char_b['name']} until you understand what was buried before you arrived,' {char_a['name']} warned, glancing nervously toward the archway.\n\n"
                f"Moments later, {char_b['name']} ({char_b['role']}) emerged across the courtyard, calm and unreadable, watching {protagonist} with unmistakable intent. "
                f"In a city of shifting loyalties, {protagonist}'s very first decision would decide who became a lifelong ally—and who became an adversary."
            )

        choices = _format_choices(
            language=language,
            protagonist=protagonist,
            primary_char=char_a["name"],
            secondary_char=char_b["name"],
            location=location,
            artifact=artifact,
            chapter_num=1,
            theme_focus=theme_focus,
        )

        return {
            "story_title": story_title,
            "scene_title": scene_title,
            "location": location,
            "time_of_day": time_of_day,
            "narrative": narrative,
            "recalled_characters": [],
            "recalled_events": [],
            "new_or_updated_characters": [
                {
                    "name": char_a["name"],
                    "role": char_a["role"],
                    "archetype": char_a["archetype"],
                    "relationship": "Cautious Ally",
                    "trust_score": 62,
                    "trust_delta": 0,
                    "status": "Active",
                    "traits": char_a["traits"],
                    "last_seen_location": location,
                    "notes": f"Entrusted {protagonist} with {artifact} and warned about {char_b['name']}.",
                },
                {
                    "name": char_b["name"],
                    "role": char_b["role"],
                    "archetype": char_b["archetype"],
                    "relationship": "Guarded Rival",
                    "trust_score": 38,
                    "trust_delta": 0,
                    "status": "Active",
                    "traits": char_b["traits"],
                    "last_seen_location": location,
                    "notes": f"Appeared at {location} seeking answers tied to {theme_focus[:60]}.",
                },
            ],
            "new_events": [
                {
                    "event_type": "plot",
                    "summary": f"{char_a['name']} passed '{artifact}' to {protagonist} at {location} while warning against {char_b['name']}.",
                    "involved_characters": [char_a["name"], char_b["name"]],
                    "is_resolved": False,
                    "importance": 5,
                }
            ],
            "resolved_event_summaries": [],
            "inventory_added": [artifact],
            "inventory_removed": [],
            "meter_changes": {"dharma_delta": 0, "tension_delta": 10},
            "memory_summary": (
                f"In Chapter 1 at {location}, {protagonist} received '{artifact}' from {char_a['name']} "
                f"and encountered {char_b['name']} amid the unfolding mystery of {theme_focus}."
            ),
            "choices": choices,
        }

    # Chapter 2+: Recall memory, process user's exact decision, evolve characters & plot
    analysis = _analyze_user_decision(user_decision, characters, inventory)
    recalled_char, earlier_event = _select_callback_memory(
        characters, events, next_chapter_num, analysis["mentioned_chars"]
    )

    primary_char = recalled_char["name"] if recalled_char else pack["characters"][0]["name"]
    other_chars = [c for c in characters if c["name"] != primary_char]
    secondary_char_obj = other_chars[0] if other_chars else None

    # Introduce a fresh character at Chapters 2 and 4 to expand the cast naturally
    new_char_introduced: Optional[Dict[str, Any]] = None
    existing_names = {c["name"].lower() for c in characters}
    for candidate in pack["characters"]:
        if candidate["name"].lower() not in existing_names and next_chapter_num in (2, 4, 6):
            new_char_introduced = dict(candidate)
            break

    secondary_name = (
        new_char_introduced["name"]
        if new_char_introduced
        else (secondary_char_obj["name"] if secondary_char_obj else pack["characters"][1]["name"])
    )

    # Check if we discover a new clue/artifact
    new_artifact: Optional[str] = None
    for art in pack["artifacts"]:
        if art not in inventory:
            new_artifact = art
            break

    active_artifact = analysis["mentioned_items"][0] if analysis["mentioned_items"] else (
        inventory[-1] if inventory else (new_artifact or pack["artifacts"][0])
    )

    # Build explicit memory recall strings
    recalled_characters_list: List[str] = []
    if recalled_char:
        recalled_characters_list.append(recalled_char["name"])
    if secondary_char_obj and secondary_char_obj["name"] not in recalled_characters_list:
        recalled_characters_list.append(secondary_char_obj["name"])

    recalled_events_list: List[str] = []
    callback_clause = ""
    if earlier_event:
        recalled_events_list.append(earlier_event["summary"])
        callback_clause = earlier_event["summary"]

    # Determine relationship shift text for narrative
    trust_before = recalled_char.get("trust_score", 50) if recalled_char else 50
    trust_after = max(0, min(100, trust_before + analysis["trust_delta"]))
    if trust_after >= 70:
        attitude_phrase = "with newfound warmth and guarded respect"
        attitude_hi = "भरोसे और सम्मान के साथ"
        attitude_hing = "ek naye bharose ke saath"
        new_rel = "Trusted Ally"
        new_status = "Allied"
    elif trust_after <= 30:
        attitude_phrase = "with sharp suspicion and tightening resolve"
        attitude_hi = "तीखे शक और सतर्कता के साथ"
        attitude_hing = "teekhe shaq aur narazgi ke saath"
        new_rel = "Adversary"
        new_status = "Suspicious"
    else:
        attitude_phrase = "weighing every word carefully"
        attitude_hi = "हर शब्द को तौलते हुए"
        attitude_hing = "har baat ko tolte hue"
        new_rel = recalled_char.get("relationship", "Wary Acquaintance") if recalled_char else "Wary Acquaintance"
        new_status = "Active"

    # Build language-specific narrative reflecting decision + callbacks + new developments
    if language == "Hindi":
        scene_title = f"अध्याय {next_chapter_num}: कर्म और प्रतिध्वनि"
        callback_line = (
            f"अचानक {protagonist} को वह पुरानी घटना याद आ गई—{callback_clause}—और सब कुछ एक नए रूप में जुड़ने लगा। "
            if callback_clause
            else ""
        )
        new_char_line = (
            f"इसी बीच {new_char_introduced['name']} ({new_char_introduced['role']}) के आने से माहौल और गहरा गया। "
            if new_char_introduced
            else ""
        )
        clue_line = (
            f"इस मोड़ पर {protagonist} के हाथ एक नया सुराग लगा—'{new_artifact}'।"
            if new_artifact
            else f"'{active_artifact}' की मौजूदगी ने साबित कर दिया कि खेल अभी ख़त्म नहीं हुआ है।"
        )
        narrative = (
            f"{protagonist} ने बिना हिचके फ़ैसला लिया: \"{user_decision}\"। "
            f"{location} के {time_of_day} माहौल में इस कदम का असर तुरंत दिखाई दिया।\n\n"
            f"{primary_char} ने {protagonist} की ओर {attitude_hi} देखा। "
            f"{callback_line}"
            f"जो पहले सिर्फ़ एक अंदेशा था, अब वह सीधे '{theme_focus}' से जुड़ती एक बड़ी साज़िश बन चुका था।\n\n"
            f"{new_char_line}{clue_line} "
            f"अब आगे का रास्ता पहले से कहीं ज़्यादा पेचीदा और निर्णायक है।"
        )
    elif language == "Hinglish":
        scene_title = f"Chapter {next_chapter_num}: Purane Raaz, Naya Mod"
        callback_line = (
            f"Tabhi {protagonist} ko pichli baat yaad aayi—{callback_clause}—aur poora puzzle achanak fit hone laga. "
            if callback_clause
            else ""
        )
        new_char_line = (
            f"Isi beech {new_char_introduced['name']} ({new_char_introduced['role']}) ki entry ne poora scene palat diya. "
            if new_char_introduced
            else ""
        )
        clue_line = (
            f"Chhaan-been ke dauraan {protagonist} ko ek naya clue mila: '{new_artifact}'."
            if new_artifact
            else f"'{active_artifact}' ne saaf kar diya ki koi andar ka aadmi abhi bhi khel raha hai."
        )
        narrative = (
            f"{protagonist} ne apna agla kadam chuna: \"{user_decision}\". "
            f"{location} mein {time_of_day} ke beech is faisle ki goonj turant mehsoos hui.\n\n"
            f"{primary_char} ne {protagonist} ko {attitude_hing} dekha. "
            f"{callback_line}"
            f"Jo kissa \"{theme_focus}\" se shuru hua tha, ab woh ek aise mod par tha jahan har purana vaada aur dushmani wapas saamne aa rahi thi.\n\n"
            f"{new_char_line}{clue_line} "
            f"Ab ek galat kadam sab kuch khatam kar sakta hai, aur ek sahi faisla poori kahani badal sakta hai."
        )
    else:
        scene_title = f"Echoes at {location.split(',')[0]}"
        callback_line = (
            f"At once, the earlier memory resurfaced—{callback_clause}—casting every gesture in a sharper light. "
            if callback_clause
            else ""
        )
        new_char_line = (
            f"Before the silence could settle, {new_char_introduced['name']} ({new_char_introduced['role']}) stepped into the lamplight, adding a volatile new voice to the standoff. "
            if new_char_introduced
            else ""
        )
        clue_line = (
            f"Amid the shifting alliances, {protagonist} secured '{new_artifact}'—a critical piece tied directly to {theme_focus}."
            if new_artifact
            else f"'{active_artifact}' pulsed with renewed significance, proving that nothing introduced earlier had been accidental."
        )
        narrative = (
            f"Acting on resolve, {protagonist} made a decisive move: \"{user_decision}\". "
            f"Across {location} during {time_of_day}, the ripple effects were immediate and unmistakable.\n\n"
            f"{primary_char} faced {protagonist} {attitude_phrase}, clearly remembering every turn that had brought them this far. "
            f"{callback_line}"
            f"What had begun around \"{theme_focus}\" was no longer an isolated puzzle—past loyalties, unspoken debts, and hidden agendas were now colliding in the open.\n\n"
            f"{new_char_line}{clue_line} "
            f"With tension tightening like a bowstring ({tone}), every eye turned to {protagonist}'s next choice."
        )

    char_updates: List[Dict[str, Any]] = []
    if recalled_char:
        char_updates.append(
            {
                "name": recalled_char["name"],
                "role": recalled_char["role"],
                "archetype": recalled_char["archetype"],
                "relationship": new_rel,
                "trust_delta": analysis["trust_delta"],
                "status": new_status,
                "traits": recalled_char.get("traits", []),
                "last_seen_location": location,
                "notes": f"Responded {analysis['approach'].lower()}ly after {protagonist} decided: '{user_decision[:80]}'.",
            }
        )
    if new_char_introduced:
        char_updates.append(
            {
                "name": new_char_introduced["name"],
                "role": new_char_introduced["role"],
                "archetype": new_char_introduced["archetype"],
                "relationship": "Unpredictable Newcomer",
                "trust_score": 48,
                "trust_delta": 0,
                "status": "Active",
                "traits": new_char_introduced["traits"],
                "last_seen_location": location,
                "notes": f"Entered the story at {location} following {protagonist}'s decision.",
            }
        )

    resolved_summaries: List[str] = []
    if earlier_event and next_chapter_num >= 3 and analysis["approach"] in ("Dharma", "Investigative"):
        resolved_summaries.append(earlier_event["summary"])

    new_events = [
        {
            "event_type": "decision",
            "summary": f"{protagonist} chose ({analysis['approach']}): \"{user_decision[:110]}\" at {location}, shifting {primary_char}'s stance.",
            "involved_characters": [primary_char] + ([new_char_introduced["name"]] if new_char_introduced else []),
            "is_resolved": False,
            "importance": 4,
        }
    ]
    if new_artifact:
        new_events.append(
            {
                "event_type": "plot",
                "summary": f"Uncovered '{new_artifact}' at {location} linked to {theme_focus[:70]}.",
                "involved_characters": [primary_char],
                "is_resolved": False,
                "importance": 4,
            }
        )

    choices = _format_choices(
        language=language,
        protagonist=protagonist,
        primary_char=primary_char,
        secondary_char=secondary_name,
        location=location,
        artifact=new_artifact or active_artifact,
        chapter_num=next_chapter_num,
        theme_focus=theme_focus,
    )

    prev_summary = story.get("memory_summary", "")
    new_summary = (
        f"{prev_summary} In Ch.{next_chapter_num} at {location}, {protagonist} decided '{user_decision[:70]}', "
        f"engaging {primary_char} (trust now {trust_after}/100)."
    ).strip()[-550:]

    return {
        "story_title": story.get("title", "StoryWeave"),
        "scene_title": scene_title,
        "location": location,
        "time_of_day": time_of_day,
        "narrative": narrative,
        "recalled_characters": recalled_characters_list,
        "recalled_events": recalled_events_list,
        "new_or_updated_characters": char_updates,
        "new_events": new_events,
        "resolved_event_summaries": resolved_summaries,
        "inventory_added": [new_artifact] if new_artifact else [],
        "inventory_removed": [],
        "meter_changes": {
            "dharma_delta": analysis["dharma_delta"],
            "tension_delta": analysis["tension_delta"],
        },
        "memory_summary": new_summary,
        "choices": choices,
    }


def _build_story_title(theme_focus: str, genre: str) -> str:
    words = [w for w in re.split(r"\s+", theme_focus) if w]
    short = " ".join(words[:6]).strip(".,:;!?")
    if len(words) > 6:
        short += "..."
    prefix = genre.split("/")[0].strip()
    return f"{short.title()}" if short else f"Chronicles of {prefix}"
