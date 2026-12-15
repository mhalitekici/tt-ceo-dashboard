"""Launch the existing collector with its optional post-commit receipt observer."""

import argparse
import json
from pathlib import Path

from matriks import collector
from ticker.publisher import confirm_snapshot, load_paths


def main() -> int:
    parser = argparse.ArgumentParser(description="Mevcut LIVE toplayıcıyı çalıştır ve ticker makbuzu oluştur")
    parser.add_argument("--config", type=Path, required=True, help="Mevcut toplayıcı config.txt")
    parser.add_argument("--publisher-config", type=Path, required=True)
    args = parser.parse_args()
    paths, receipt_error = None, None
    try:
        paths = load_paths(args.publisher_config)
        if args.config.resolve().parent / "output" != paths.source_directory:
            raise ValueError("Toplayıcı ve publisher farklı kaynak output dizinlerine ayarlanmış")
    except (OSError, ValueError) as exc:
        # Ticker configuration cannot prevent the existing market collection.
        paths, receipt_error = None, str(exc)
    confirmed = False

    def observe(source, record):
        nonlocal confirmed, receipt_error
        try:
            confirm_snapshot(paths, source, record)
        except Exception as exc:
            receipt_error = str(exc)
            raise
        confirmed = True

    result = collector.run(args.config, on_committed=observe if paths else None)
    print(json.dumps(dict(collector=result, ticker_receipt="confirmed" if confirmed else "not_confirmed",
                          receipt_error=receipt_error), ensure_ascii=False))
    return 0 if result["status"] == "success" and confirmed else 1


if __name__ == "__main__":
    raise SystemExit(main())
