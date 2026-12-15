# StoryWeave — AI-Based Interactive Storytelling Agent

An end-to-end autonomous interactive storytelling system crafted for an Indian audience. Enter any theme—or pick from Indian genres like Mythology, Historical Intrigue, Monsoon Noir, Desi Sci-Fi, Rural Folklore, or Contemporary Drama—and guide an evolving narrative where the AI remembers every introduced character, past decision, clue, and causal event.

## Key Features
- **Autonomous Narrative & Memory Engine**:
  - **Character Registry**: Remembers introduced characters, their traits, allegiance, status, and how your past decisions shaped their attitude toward you.
  - **Event & Consequence Timeline**: Tracks user choices, active plot hooks, and explicitly resurfaces past events/characters in later chapters.
  - **World & Inventory Tracking**: Tracks location, atmosphere, collected clues/artifacts, and Karma / Trust / Tension meters.
  - **Freeform + Guided Decisions**: Choose from context-aware options or type your own custom decision at any point.
- **Built for Indian Audiences**:
  - Curated Indian themes across Mythology, Royal History, Mumbai/Darjeeling Noir, ISRO/Neo-Varanasi Sci-Fi, Folklore, and Family Drama.
  - Supports **Indian English**, **Hinglish**, and **Hindi (Devanagari)** narration modes.
- **End-to-End Architecture & Flexible AI Backend**:
  - **Frontend**: Responsive 3-panel storytelling workspace (Story Library, Narrative & Decision Canvas, Live Memory Vault).
  - **Backend**: Python Flask REST API with persistent **SQLite** database (`story_memory.db`).
  - **AI Providers**:
    - **Built-in Autonomous Narrative Engine** (works 100% offline with zero API keys—dynamically tracks memory, characters, callbacks, and branches).
    - **Google Gemini API** (bring your own key via `.env` or UI Settings).
    - **OpenAI-compatible / Local Ollama** (bring your own endpoint/key via `.env` or UI Settings).

## Quick Start

1. Install dependencies (only Flask & requests are required; both are lightweight standard packages):
   ```bash
   pip install -r requirements.txt
   ```
2. (Optional) Copy `.env.example` to `.env` and add your `GEMINI_API_KEY` or `OPENAI_API_KEY`—or configure it directly inside the app's **AI Engine Settings** modal.
3. Run the application:
   - **Terminal-Only Mode (CLI)**:
     ```bash
     python cli.py
     ```
   - **Web UI Mode**:
     ```bash
     python app.py
     ```
     Then open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

## Running Tests
```bash
python -m unittest discover -s tests -v
```
