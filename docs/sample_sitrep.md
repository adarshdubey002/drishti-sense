# Sample SITREP — Flood in Brazil

This is **real output** from:

```bash
python -m drishti_sense.cli replay --input data/sample_events/gdacs_flood_sample.json
```

The fixture is a trimmed but real GDACS GeoJSON response. Weather enrichment is skipped in offline mode; the rest of the pipeline runs exactly as it would on a live event.

---

## Generated SITREP (`outputs/sitreps/gdacs_FL_1104216_12_<timestamp>.md`)

```markdown
# First-Hour SITREP - Flood

**Generated:** 2026-12-03T15:32:22Z  
**Source:** gdacs  
**Event ID:** `gdacs:FL:1104216:12`

## Summary

- Flood [Green] - Flood in Brazil
- Weather: skipped (offline mode)
- Alert level: Green (Informational: monitoring situation, limited expected impact.)
- Severity: Magnitude 0 
- Onset: 2026-10-01T01:00:00 (age 63.6 days)
- Area: Brazil (ISO3 BRA)
- Recommended first-hour actions:
  1. Avoid low-lying roads and underpasses; never drive through floodwater.
  2. Move livestock and critical supplies above expected water levels.
  3. Keep phones charged; follow district administration channels.

Official source page: https://www.gdacs.org/report.aspx?eventid=1104216&episodeid=12&eventtype=FL

## Notes and limitations

This report is an automated first pass from public alert feeds and open
weather APIs. It is not an official warning. Satellite-derived damage and
flood maps (Drishti Flood / Drishti Damage) are appended in later pipeline
stages when available.
```

## Hindi headline (separate channel-ready line)

```
बाढ़ की सूचना: Flood in Brazil - सतर्क रहें, निचले इलाक़ों से बचें।
```

Written in plain, non-technical Hindi suitable for last-mile forwarding on WhatsApp / SMS.

## Companion situation map (`outputs/maps/gdacs_FL_1104216_12.html`)

A folium-rendered HTML map centred on the event centroid, with:

- colour-coded marker (Green / Orange / Red per GDACS alert level)
- an indicative ~40 km context ring (labelled as a visual aid, *not* a hazard footprint)
- popup with event title, source, alert level, severity, onset, and a link to the official GDACS report page
- OpenStreetMap base tiles

Open the file in any browser; it renders correctly even though it was produced fully offline.

## Priority score

```
calculate_priority(event) = 30
  alert_level=Green     -> +5
  event_type=FL         -> +25
  severity_text present -> +0  (Magnitude 0, no bonus)
classify_priority(30)   -> "Moderate"
```

A transparent, auditable score — no opaque ML in the ranking path.
