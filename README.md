# drishti-sense — First-Warning Disaster Agent

> Part of the **Drishti series** — agentic disaster intelligence:
> [`drishti-sense`](https://github.com/adarshdubey002/drishti-sense) (alerts → SITREPs) · `drishti-flood` (foundation-model flood mapping) · `drishti-damage` (damage-assessment benchmark) · `drishti-pipeline` (end-to-end flagship)

<p align="center">
  <strong>An agent that watches global disaster alert feeds and, within minutes of a new event, produces a structured bilingual (English/Hindi) first-hour situation report with an interactive map. Designed to accelerate the first pass for human review; it does not replace official warnings or trained responders.</strong>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-blue.svg">
  <img alt="Status" src="https://img.shields.io/badge/status-research%20prototype-orange.svg">
  <img alt="Feeds" src="https://img.shields.io/badge/feeds-GDACS%20%7C%20USGS%20%7C%20NASA%20FIRMS-orange.svg">
  <img alt="Languages" src="https://img.shields.io/badge/bilingual-EN%20%2F%20HI-yellow.svg">
</p>

---

## What it produces

### Situation map, bilingual SITREP, and dashboard

The replay command generates an interactive Folium map (`.html`) and a bilingual Markdown situation report (`.md`). The optional Flask dashboard lists generated reports and processed events.

A documented sample report is available in [`docs/sample_sitrep.md`](docs/sample_sitrep.md). It is a representative replay output; rerun the command to generate fresh timestamps and artifacts locally.

---

## Why this exists

Disaster response loses its most valuable minutes between *an alert firing somewhere* and *a human writing a coherent first report*. Alert feeds are machine-readable; the first-hour report is still manual. `drishti-sense` closes that gap with an agent over free, public data — **no API keys required for the core demo**, and replay mode processes bundled historical events without calling live disaster or weather APIs. The generated Folium map uses OpenStreetMap tiles when viewed in a browser, so its basemap requires an internet connection.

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

Open the printed `report.md` and `map.html`. That's the core product loop — alert → bilingual report → map — with **no API keys, no LLM, and no live feed/weather calls during replay**. OpenStreetMap tiles in the map require internet access.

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

- **Bilingual headline** — an English line for analysts + a Hindi line written for WhatsApp/SMS last-mile forwarding
- **Alert semantics** — what Green / Orange / Red actually *mean* operationally (not just the colour)
- **Weather nowcast + 48 h precipitation** at the event location (Open-Meteo, skipped when offline)
- **Event age, severity, affected countries, official GDACS report link**
- **Type-specific first-hour recommended actions** — flood, cyclone, earthquake, wildfire each have their own checklist
- **Explicit limitations block** — the report clearly labels itself as *not* an official warning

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
data/sample_events/ real GDACS + USGS fixtures for offline replay
tests/              offline pytest suite on the bundled real fixtures
docs/               architecture notes + sample SITREP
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
- **Priority scoring** (`models.py: calculate_priority`) is a simple, transparent weighted sum of alert level, event type and severity — no opaque ML, so an analyst can audit why an event was ranked where it was.

## Roadmap

- [ ] GDACS polygon footprints on the map (`getgeometry` endpoint already plumbed in `GDACSClient.fetch_event_geometry`)
- [ ] District-level population/land-cover context (WorldPop / GHSL)
- [ ] Speech-ready advisories (TTS) for IVR last-mile channels
- [ ] LLM planner choosing tools dynamically from the registry
- [ ] FIRMS confidence filtering + clustered hotspot rendering

## Status

**Implemented (prototype):** GDACS + USGS feed clients · optional NASA FIRMS client · offline replay · EN/HI SITREP template · Folium maps · optional Telegram delivery · Flask dashboard · pytest suite · transparent priority scoring.

**In progress:** FIRMS confidence filtering polish · footprint rendering.

---

## Tests

```bash
pytest -q
```

The intended test suite uses bundled GDACS/USGS fixtures and should run without live feed credentials. Run it locally and check the CI result before treating a release as verified.

---

Built by **Adarsh Dubey** — B.Tech CSE (Blockchain), Samrat Ashok Technological Institute, Vidisha (MP), India.

This is an evolving research prototype. Feedback, reproducible bug reports, and contributions are welcome via Issues.
