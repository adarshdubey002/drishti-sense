# drishti-sense — Architecture Notes

## Pipeline (sequence)

```mermaid
sequenceDiagram
    participant F as Feeds (GDACS/USGS/FIRMS)
    participant O as Orchestrator
    participant W as Open-Meteo
    participant V as Folium map
    participant R as SITREP composer
    participant T as Telegram
    participant S as SeenStore

    loop every POLL_INTERVAL_SECONDS
        F->>O: raw events (GeoJSON)
        O->>S: dedupe check (key = source:type:id:episode)
        S-->>O: new events only
        O->>W: nowcast + 48h rain (skipped offline)
        O->>V: render situation map
        O->>R: event + weather + context lines
        R-->>O: SITREP (EN headline, HI headline, body md)
        O->>T: headline + map (optional)
        O->>S: mark seen
    end
```

## Key decisions

1. **Normalisation at the boundary.** Every feed is parsed into `DisasterEvent` the moment it arrives (`models.py`). Downstream code never sees a vendor dialect. Adding a new feed = one parser + one client, nothing else changes.

2. **Tool registry with function-calling schema.** `agent/tools.py` describes tools with names, descriptions and arg specs — the same shape an LLM function-calling planner consumes. The current orchestrator runs a fixed plan; swapping in an LLM planner later changes *selection*, not the tool surface.

3. **LLM as polisher, not dependency.** `report/llm.py` degrades silently to the deterministic template on any failure. Rationale: disaster pipelines must have a floor. The prompt explicitly forbids inventing facts.

4. **Replay-first testing.** Fixtures in `tests/data/` are trimmed real API responses (GDACS FL/EQ, USGS M5.5+). The pytest suite runs offline in CI-like seconds; the same files power the `replay` CLI demo.

5. **Dedupe store.** JSON file with atomic replace (`tmp → rename`). For a single-machine watcher this removes Redis as a dependency; `drishti-pipeline` (the flagship) documents the Redis/Kafka upgrade path.

## Verified data sources

| Source | Endpoint | Key | Shape |
| --- | --- | --- | --- |
| GDACS | `GET https://www.gdacs.org/gdacsapi/api/events/geteventlist/MAP?eventtype={FL,TC,EQ,WF,VO,DR}` | none | GeoJSON FeatureCollection |
| USGS | `GET https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&...` | none | GeoJSON FeatureCollection |
| NASA FIRMS | `GET https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/{bbox}/{days}/{source}` | free MAP_KEY | CSV |
| Open-Meteo | `GET https://api.open-meteo.com/v1/forecast?...` | none | JSON |

## Scaling story (what drishti-pipeline changes)

- feed polling → one `trigger` service writing to a queue (Redis Streams, Kafka-ready)
- enrichment/reporting → stateless workers, horizontally scalable
- outputs → shared volume/object store; SITREPs gain satellite-derived flood/damage layers from the other Drishti repos
