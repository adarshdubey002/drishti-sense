# drishti-sense — First-Warning Disaster Agent

> **Part of the Drishti series** — agentic disaster intelligence:
> [`drishti-sense`](../drishti-sense) (alerts → SITREPs) · [`drishti-flood`](../drishti-flood) (foundation-model flood mapping) · [`drishti-damage`](../drishti-damage) (damage-assessment benchmark) · [`drishti-pipeline`](../drishti-pipeline) (end-to-end flagship)

**One-liner:** an agent that watches global disaster alert feeds (GDACS, USGS earthquakes, NASA FIRMS fire hotspots) and, within minutes of a new event, produces a **first-hour SITREP** — a structured, bilingual (English/Hindi) situation report with an interactive map — and pushes it to a dashboard/Telegram. No human analyst needed for the first pass.

## Why this exists

Disaster response loses its most valuable minutes between *an alert firing somewhere* and *a human writing a coherent first report*. Alert feeds are machine-readable; the first-hour report is still manual. `drishti-sense` closes that gap with an agent over free, public data — no API keys required for the core demo, and it runs **fully offline** against historical events (replay mode), which doubles as the test suite's live data.

## Architecture

```mermaid
flowchart LR
    subgraph Feeds
        GD[GDACS alerts<br/>FL TC EQ WF]
        US[USGS earthquakes]
        FI[NASA FIRMS<br/>fire hotspots]
    end
    GD --> ORCH
    US --> ORCH
    FI --> ORCH
    subgraph Agent["Orchestrator (tool registry)"]
        ORCH[dedupe + plan]
        W[weather nowcast<br/>Open-Meteo]
        M[situation map<br/>folium]
        R[SITREP composer<br/>EN + HI template]
        L[LLM polish<br/>optional]
    end
    ORCH --> W --> R
    ORCH --> M --> R
    L -.optional.-> R
    R --> OUT[outputs/<br/>report.md + map.html]
    R --> TG[Telegram<br/>optional]
    OUT --> DASH[Flask dashboard]
```

The agent's tools are exposed in an **LLM function-calling schema** (`src/drishti_sense/agent/tools.py`), so an LLM planner can later choose tools dynamically — but the default orchestrator runs an explicit, deterministic plan, because a disaster pipeline needs a reliable floor. The LLM is an *optional polisher*, never a dependency: pull the plug and reports still generate.

## Quickstart (zero cost, ~60 seconds)

```bash
cd drishti-sense
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .

# 1. Offline demo: replay a real GDACS flood alert into a SITREP + map
python -m drishti_sense.cli replay --input data/sample_events/gdacs_flood_sample.json
```

Open the printed `report.md` and `map.html`. That's the whole product loop — alert → enriched bilingual report → map — with **no keys, no LLM, no network**.

```bash
# 2. See what's happening right now across all feeds (network needed)
python -m drishti_sense.cli fetch-once

# 3. Run the live watch loop (SITREPs on every new event, deduped)
python -m drishti_sense.cli watch --interval 300

# 4. Optional dashboard
pip install -e .[dashboard]
python dashboard/app.py     # http://localhost:5050
```

## What a SITREP contains

- Alert semantics (what Green/Orange/Red actually mean operationally)
- Weather nowcast + 48 h precipitation at the event location (Open-Meteo, skipped offline)
- Event age, severity, affected countries, official GDACS report link
- Type-specific first-hour recommended actions (flood/cyclone/quake/fire)
- Hindi headline line, written for WhatsApp/SMS forwarding
- Explicit limitations block (it is *not* an official warning)

## Repository map

```
src/drishti_sense/
├── feeds/          gdacs.py · usgs.py · firms.py      # normalised to DisasterEvent
├── enrich/         weather.py · context.py            # Open-Meteo, alert semantics
├── agent/          tools.py · orchestrator.py         # tool registry + default plan
├── report/         template.py · llm.py               # deterministic EN+HI, LLM optional
├── notify/         telegram.py                        # plain Bot API, no SDK
├── viz/            map.py                             # folium situation map
├── store.py        seen-event dedupe (JSON; Redis in the flagship pipeline)
├── models.py       DisasterEvent / WeatherNowcast / SITREP dataclasses
└── cli.py          replay · fetch-once · watch
dashboard/          Flask mini-dashboard
tests/              offline pytest suite on bundled real GDACS/USGS fixtures
```

## Configuration

Copy `.env.example` → `.env`. Everything is optional:

| Variable | Purpose |
| --- | --- |
| `FIRMS_MAP_KEY` | free NASA FIRMS key ([get one](https://firms.modaps.eosdis.nasa.gov/api/map_key/)) |
| `GDACS_EVENT_TYPES` | which GDACS event classes to watch (default `FL,TC,EQ,WF`) |
| `USGS_MIN_MAGNITUDE` | earthquake floor (default `5.5`) |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | delivery channel |
| `LLM_API_BASE` / `LLM_API_KEY` / `LLM_MODEL` | any OpenAI-compatible endpoint, for advisory polish |
| `POLL_INTERVAL_SECONDS` | watch-loop interval |

## Design decisions (honest notes)

- **Deterministic template first, LLM second.** Verified during replay runs: reports must not depend on an LLM being reachable. The LLM only rewrites the advisory section, and is instructed not to invent facts.
- **Replay mode is a first-class citizen.** Bundled fixtures are *real* GDACS/USGS responses (trimmed), so offline demos, tests and future regression checks all use production-shaped data.
- **GDACS client is built against the live API shape** (`GET .../geteventlist/MAP?eventtype=FL` → GeoJSON), not documentation guesses.
- **Dedupe via a JSON seen-store** is deliberate for the single-machine case; `drishti-pipeline` swaps in Redis/Kafka at scale.
- **The map ring is a visual aid**, not a hazard footprint — labelled as such in the tooltip.

## Roadmap

- [ ] GDACS polygon footprints on the map (`getgeometry` endpoint already plumbed in `GDACSClient.fetch_event_geometry`)
- [ ] District-level population/land-cover context (WorldPop/GHSL)
- [ ] Speech-ready advisories (TTS) for IVR last-mile channels
- [ ] LLM planner choosing tools dynamically from the registry

## Status

Working: GDACS + USGS feeds, offline replay, SITREP template (EN/HI), folium maps, Telegram delivery, Flask dashboard, offline pytest suite.
In progress: FIRMS confidence filtering polish, footprint rendering.

---

Built by **Adarsh Dubey** — B.Tech CSE, Samrat Ashok Technological Institute, Vidisha (MP), India. Feedback welcome via Issues.
