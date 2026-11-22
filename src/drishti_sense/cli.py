"""Drishti Sense CLI.

Usage::

    python -m drishti_sense.cli replay --input data/sample_events/gdacs_flood_sample.json
    python -m drishti_sense.cli fetch-once
    python -m drishti_sense.cli watch [--interval 300]
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .config import settings
from .models import DisasterEvent

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("drishti")


def _parse_event_file(path: Path, pick: int) -> DisasterEvent:
    from .agent.orchestrator import load_event_from_json

    return load_event_from_json(path, pick=pick)


def cmd_replay(args: argparse.Namespace) -> int:
    """Offline demo: turn a bundled/historical alert into a SITREP, no network."""
    settings.offline = True
    from .agent.orchestrator import Orchestrator

    event = _parse_event_file(Path(args.input), args.pick)
    logger.info("Replaying offline: %s", event.title)
    result = Orchestrator().replay_event(event)

    print("\n" + "=" * 72)
    print("DRISHTI SENSE - OFFLINE REPLAY")
    print("=" * 72)
    print(f"Event      : {result.event.title}")
    print(f"Headline EN: {result.sitrep.headline_en}")
    print(f"Headline HI: {result.sitrep.headline_hi}")
    print(f"SITREP md  : {result.report_path}")
    print(f"Map html   : {result.map_path}")
    print("=" * 72)
    print("Open the .md file to read the report; open the .html file for the map.")
    return 0


def cmd_fetch_once(args: argparse.Namespace) -> int:
    """Single live poll: list current events without generating SITREPs."""
    from drishti_sense.feeds.firms import FIRMSClient
    from drishti_sense.feeds.gdacs import GDACSClient
    from drishti_sense.feeds.usgs import USGSClient

    events = []
    events.extend(GDACSClient().fetch())
    events.extend(USGSClient().fetch())
    events.extend(FIRMSClient().fetch())

    print(f"\n{len(events)} current events:\n")
    for event in sorted(events, key=lambda e: e.alert_level, reverse=True):
        print(f"  [{event.alert_level or '--':<6}] {event.event_type:<3} {event.title[:70]}")
        print(f"         id={event.key}  {event.started_at}")
    return 0


def cmd_watch(args: argparse.Namespace) -> int:
    """Long-running poll loop with dedupe + SITREP generation."""
    if args.interval:
        settings.poll_interval_seconds = args.interval
    from .agent.orchestrator import Orchestrator

    Orchestrator().run_watch_loop()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="drishti", description="Drishti Sense - first-warning disaster SITREP agent")
    sub = parser.add_subparsers(dest="command", required=True)

    p_replay = sub.add_parser("replay", help="Offline demo: SITREP for a bundled/historical event")
    p_replay.add_argument("--input", required=True, help="Path to event JSON (sample or serialized)")
    p_replay.add_argument("--pick", type=int, default=0, help="Feature index if the file is a FeatureCollection")
    p_replay.set_defaults(func=cmd_replay)

    p_fetch = sub.add_parser("fetch-once", help="List current events from all feeds")
    p_fetch.set_defaults(func=cmd_fetch_once)

    p_watch = sub.add_parser("watch", help="Poll continuously and emit SITREPs for new events")
    p_watch.add_argument("--interval", type=int, default=None, help="Poll interval seconds")
    p_watch.set_defaults(func=cmd_watch)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        logger.info("Stopped.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
