"""Central configuration for Drishti Sense.

All settings are environment-driven (12-factor style) so the same code runs in
replay mode, in a long-running `watch` loop, or inside a container without
changes. Copy `.env.example` to `.env` and fill in what you need; everything
has a sane default for the offline replay demo.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

REPO_ROOT = Path(__file__).resolve().parents[2]


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    # --- Feed polling ---------------------------------------------------
    gdacs_base_url: str = os.getenv(
        "GDACS_BASE_URL", "https://www.gdacs.org/gdacsapi/api/events/geteventlist/MAP"
    )
    gdacs_event_types: list[str] = field(
        default_factory=lambda: [
            t.strip().upper()
            for t in os.getenv("GDACS_EVENT_TYPES", "FL,TC,EQ,WF").split(",")
            if t.strip()
        ]
    )
    usgs_min_magnitude: float = float(os.getenv("USGS_MIN_MAGNITUDE", "5.5"))
    poll_interval_seconds: int = int(os.getenv("POLL_INTERVAL_SECONDS", "300"))

    # NASA FIRMS active-fire hotspots (free MAP_KEY: https://firms.modaps.eosdis.nasa.gov/api/map_key/)
    firms_map_key: str = os.getenv("FIRMS_MAP_KEY", "")
    firms_bbox: str = os.getenv("FIRMS_BBOX", "68.0,6.0,97.5,37.0")  # India bbox
    firms_day_range: int = int(os.getenv("FIRMS_DAY_RANGE", "1"))

    # --- State ----------------------------------------------------------
    output_dir: Path = Path(os.getenv("OUTPUT_DIR", REPO_ROOT / "outputs"))
    seen_store_path: Path = Path(
        os.getenv("SEEN_STORE_PATH", REPO_ROOT / "outputs" / "seen_events.json")
    )

    # --- Optional notifications -----------------------------------------
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id: str = os.getenv("TELEGRAM_CHAT_ID", "")

    # --- Optional LLM planner/polisher -----------------------------------
    # Any OpenAI-compatible endpoint works (OpenAI, Azure, Ollama, vLLM...).
    # Leave LLM_API_KEY empty to run fully offline with the deterministic
    # template reporter - the replay demo never needs an LLM.
    llm_api_base: str = os.getenv("LLM_API_BASE", "")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "")

    # --- Behaviour -------------------------------------------------------
    offline: bool = _env_bool("DRISHTI_OFFLINE", False)

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_api_base and self.llm_api_key and self.llm_model)

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)


settings = Settings()
