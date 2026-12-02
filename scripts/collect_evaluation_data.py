"""Collect the fixed later-period Binance snapshot, separate from the 54 input files.
Inputs: public Binance Spot archives, their checksums, and the public klines API for the tail.
Outputs: one folder per asset and manifest.json under data/evaluation.
Used by: the later-period study, after the model choice is frozen.
Why: the window and its evidence stay the same whoever repeats the study.

Run once: python scripts/collect_evaluation_data.py
It collects and checks only. It computes no feature, label or score, and it refuses to
write into a folder that already holds a snapshot. Only the standard library is used."""

import argparse
import csv
import hashlib
import io
import json
import logging
import sys
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "data" / "evaluation"
SEPTEMBER = "data/raw/{symbol}/{symbol}-1m-2026-09.csv"
SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
START = datetime(2026, 10, 1, tzinfo=timezone.utc)
CUTOFF = datetime(2026, 12, 1, 14, 16, tzinfo=timezone.utc)  # exclusive, never moved
TAIL_START = datetime(2026, 12, 1, tzinfo=timezone.utc)  # from here: API, not archives
ARCHIVES = "https://data.binance.vision/data/spot"
API = "https://data-api.binance.vision/api/v3/klines"
PAGE_LIMIT = 1000
MINUTE_US = 60_000_000
COLUMNS = 12


class CollectionError(Exception):
    """The snapshot cannot be trusted as collected."""


def to_us(moment: datetime) -> int:
    """Microseconds since 1970, computed with integers."""
    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
    return (moment - epoch) // timedelta(microseconds=1)


def iso(value_us: int) -> str:
    """Readable UTC minute for a microsecond timestamp."""
    moment = datetime.fromtimestamp(value_us // 1_000_000, tz=timezone.utc)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(content: bytes) -> str:
    """SHA-256 of some bytes."""
    return hashlib.sha256(content).hexdigest()


def download(url: str) -> bytes:
    """Read one public HTTPS resource."""
    request = urllib.request.Request(url, headers={"User-Agent": "market-data-study"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def archive_names(symbol: str) -> list[tuple[str, str]]:
    """Folder and base name of each archive: October monthly, then each November day."""
    names = [("monthly", f"{symbol}-1m-2026-10")]
    names += [("daily", f"{symbol}-1m-2026-11-{day:02d}") for day in range(1, 31)]
    return names


def parse_rows(text: str, source: str) -> list[list[str]]:
    """Check headerless 12-column rows with microsecond opening times."""
    rows = [row for row in csv.reader(io.StringIO(text)) if row]
    for row in rows:
        if len(row) != COLUMNS or not row[0].isdigit():
            raise CollectionError(f"{source}: unexpected row {row[:2]}")
        opened, closed = int(row[0]), int(row[6])
        if not to_us(START) <= opened < to_us(CUTOFF) or opened % MINUTE_US:
            raise CollectionError(
                f"{source}: opening time {row[0]} is outside the snapshot"
            )
        if closed != opened + MINUTE_US - 1:
            raise CollectionError(
                f"{source}: closing time {row[6]} does not match its minute"
            )
    return rows


def fetch_archive(symbol: str, kind: str, name: str) -> tuple[bytes, dict]:
    """Download one archive, verify its published checksum and return its CSV."""
    url = f"{ARCHIVES}/{kind}/klines/{symbol}/1m/{name}.zip"
    content = download(url)
    published = download(f"{url}.CHECKSUM").decode("ascii").split()
    if published != [sha256(content), f"{name}.zip"]:
        raise CollectionError(f"{name}: the published checksum does not match")
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        if archive.namelist() != [f"{name}.csv"]:
            raise CollectionError(
                f"{name}: unexpected archive content {archive.namelist()}"
            )
        text = archive.read(f"{name}.csv")
    return text, {"url": url, "zip_sha256": sha256(content)}


def fetch_klines(
    symbol: str, start: datetime, end: datetime
) -> tuple[list[list], list[dict]]:
    """Read API pages from start up to end (exclusive); opening times stay in milliseconds."""
    rows, pages = [], []
    cursor, last = to_us(start) // 1000, to_us(end) // 1000 - 1
    while cursor <= last:
        url = (
            f"{API}?symbol={symbol}&interval=1m&startTime={cursor}"
            f"&endTime={last}&limit={PAGE_LIMIT}"
        )
        content = download(url)
        page = json.loads(content)
        pages.append(
            {"url": url, "response_sha256": sha256(content), "rows": len(page)}
        )
        if not page:
            break
        if page[0][0] < cursor:
            raise CollectionError(
                f"{symbol}: the API returned a candle before the request"
            )
        rows += page
        cursor = page[-1][0] + 60_000
    return rows, pages


def api_row_to_csv(row: list) -> list[str]:
    """Write one API candle in the archive layout: microseconds, same 12 columns."""
    values = [str(value) for value in row]
    values[0] = str(row[0] * 1000)
    values[6] = str(row[6] * 1000 + 999)
    return values


def same_candle(left: list[str], right: list[str]) -> bool:
    """Compare times as integers and the other used columns as numbers."""
    return [int(left[0]), int(left[6]), int(left[8])] == [
        int(right[0]),
        int(right[6]),
        int(right[8]),
    ] and all(float(left[i]) == float(right[i]) for i in (1, 2, 3, 4, 5, 7, 9, 10))


def summarize(symbol: str, rows: list[list[str]]) -> dict:
    """Coverage of one asset; a conflicting duplicate stops the collection."""
    seen: dict[int, list[str]] = {}
    duplicates = 0
    for row in rows:
        opened = int(row[0])
        if opened in seen:
            if not same_candle(seen[opened], row):
                raise CollectionError(f"{symbol}: conflicting candles at {iso(opened)}")
            duplicates += 1
        seen[opened] = row
    missing = [
        iso(value)
        for value in range(to_us(START), to_us(CUTOFF), MINUTE_US)
        if value not in seen
    ]
    broken = [
        iso(opened) for opened, row in sorted(seen.items()) if not valid_prices(row)
    ]
    ordered = [int(row[0]) for row in rows]
    return {
        "first_open": iso(min(seen)) if seen else None,
        "last_open": iso(max(seen)) if seen else None,
        "rows": len(rows),
        "expected_minutes": (to_us(CUTOFF) - to_us(START)) // MINUTE_US,
        "identical_duplicates": duplicates,
        "in_order": ordered == sorted(ordered),
        "missing_minutes": missing,
        "invalid_candles": broken,
    }


def valid_prices(row: list[str]) -> bool:
    """Apply the price, volume and trade rules of the candle contract."""
    opened, high, low, closed, volume = (float(row[i]) for i in range(1, 6))
    return (
        0 < low <= min(opened, closed)
        and max(opened, closed) <= high < float("inf")
        and 0 <= volume < float("inf")
        and int(row[8]) >= 0
    )


def check_boundaries(symbol: str, rows: list[list[str]]) -> dict:
    """Check the join with September, and the API against the last archive hour."""
    with (ROOT / SEPTEMBER.format(symbol=symbol)).open(encoding="utf-8") as handle:
        last_open = int(handle.read().strip().splitlines()[-1].split(",")[0])
    if last_open != to_us(START) - MINUTE_US:
        raise CollectionError(
            f"{symbol}: September does not end at the minute before the start"
        )
    opens = {int(row[0]): row for row in rows}
    overlap, _ = fetch_klines(symbol, TAIL_START - timedelta(hours=1), TAIL_START)
    differing = []
    for candle in overlap:
        converted = api_row_to_csv(candle)
        archived = opens.get(int(converted[0]))
        if archived is None or not same_candle(archived, converted):
            differing.append(iso(int(converted[0])))
    if len(overlap) != 60 or differing:
        raise CollectionError(
            f"{symbol}: API and archive differ in the overlap: {differing}"
        )
    return {
        "september_last_open": iso(last_open),
        "joins_september": to_us(START) in opens,
        "joins_api_tail": {to_us(TAIL_START) - MINUTE_US, to_us(TAIL_START)}
        <= opens.keys(),
        "api_archive_overlap_minutes_equal": len(overlap),
    }


def collect_symbol(symbol: str, output: Path) -> dict:
    """Collect, check and write one asset."""
    folder = output / symbol
    folder.mkdir(parents=True)
    inputs, rows = [], []

    def save(name: str, content: bytes, source: dict) -> None:
        """Validate one archive, save its bytes and record its rows and checksum."""
        parsed = parse_rows(content.decode("ascii"), name)
        (folder / name).write_bytes(content)
        rows.extend(parsed)
        inputs.append(
            {"file": name, "sha256": sha256(content), "rows": len(parsed), **source}
        )

    for kind, name in archive_names(symbol):
        content, source = fetch_archive(symbol, kind, name)
        save(f"{name}.csv", content, source)
    candles, pages = fetch_klines(symbol, TAIL_START, CUTOFF)
    lines = [",".join(api_row_to_csv(candle)) for candle in candles]
    save(
        f"{symbol}-1m-2026-12-01-api.csv",
        ("\n".join(lines) + "\n").encode("ascii"),
        {"pages": pages, "conversion": "milliseconds to microseconds"},
    )
    summary = summarize(symbol, rows)
    summary["boundaries"] = check_boundaries(symbol, rows)
    logger.info(
        "%s: %d rows of %d expected, %d missing, %d invalid",
        symbol,
        summary["rows"],
        summary["expected_minutes"],
        len(summary["missing_minutes"]),
        len(summary["invalid_candles"]),
    )
    return {"coverage": summary, "inputs": inputs}


def main(arguments: list[str] | None = None) -> int:
    """Collect the snapshot; exit code 1 when it cannot be trusted."""
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    parser = argparse.ArgumentParser(description="Collect the later-period snapshot")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(arguments)
    if datetime.now(tz=timezone.utc) < CUTOFF:
        logger.error("The snapshot window is not complete yet")
        return 1
    if args.output.exists() and any(args.output.iterdir()):
        logger.error("%s is not empty: a snapshot is never overwritten", args.output)
        return 1
    try:
        assets = {symbol: collect_symbol(symbol, args.output) for symbol in SYMBOLS}
    except (CollectionError, OSError, ValueError, zipfile.BadZipFile) as error:
        logger.error("COLLECTION FAILED: %s", error)
        return 1
    manifest = {
        "purpose": "later-period study; kept apart from the 54 input files; not scored",
        "start_inclusive": iso(to_us(START)),
        "cutoff_exclusive": iso(to_us(CUTOFF)),
        "collected_at": datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "assets": assets,
    }
    (args.output / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    logger.info("COLLECTION COMPLETE: %s", args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
