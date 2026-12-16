"""One scheduled cycle. Only a committed collection can reach the publisher."""

import argparse
import json
import time
from pathlib import Path

from forinvest import collector
from forinvest.config import load_output_paths, private_path, read_ini
from forinvest.errors import DashboardError
from ticker import publisher
from ticker.prepare_site import prepare_configured


def recent_snapshot(config: Path) -> bool:
    # Ignore closely spaced logon and timer triggers, including missed timer runs.
    try:
        gate = private_path(config.parent, "output", ".runtime", "next")
        return 0 <= time.time() - gate.stat().st_mtime < 60
    except (OSError, DashboardError):
        return False


def run(config: Path) -> int:
    config = config.resolve()
    confirmed = None

    def observe(source, record):
        nonlocal confirmed
        parser = read_ini(config)
        paths = load_output_paths(parser, config.parent)
        if paths.environment != json.loads(record["source_results"])["environment"]:
            raise ValueError("Toplama sırasında ortam değişti")
        prepare_configured(paths, parser)
        publisher.confirm_snapshot(paths, source, record)
        confirmed = paths

    result = collector.run(config, on_committed=observe)
    summary = {"collector": result, "ticker_receipt": "not_confirmed"}
    if result["status"] != "success":
        code = 1
    elif confirmed is None:
        summary["ticker"] = {"status": "error", "code": "SITE_OR_RECEIPT_ERROR"}
        code = 3
    else:
        summary["ticker_receipt"] = "confirmed"
        publication = publisher.run(confirmed, result["run_id"])
        summary["ticker"] = publication
        code = 0 if publication["status"] in {"published", "unchanged"} else 4
    print(json.dumps(summary))
    return code


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Forinvest toplama ve ticker yayını")
    parser.add_argument("--config", type=Path, default=collector.ROOT / "config.txt")
    parser.add_argument("--scheduled", action="store_true")
    args = parser.parse_args()
    if args.scheduled and recent_snapshot(args.config):
        print('{"status":"skipped","code":"RECENT_SNAPSHOT"}')
        raise SystemExit(0)
    raise SystemExit(run(args.config))
