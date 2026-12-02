"""Exercise the snapshot collector offline with synthetic archives and API pages."""

import hashlib
import io
import json
import re
import zipfile
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from scripts import collect_evaluation_data as collector

MINUTE_MS = 60_000


def candle(opened_us: int, close: str = "100.5") -> list[str]:
    """One valid archive row."""
    closed = opened_us + collector.MINUTE_US - 1
    return [
        str(opened_us),
        "100.0",
        "101.0",
        "99.0",
        close,
        "5.0",
        str(closed),
        "500.0",
        "7",
        "2.0",
        "200.0",
        "0",
    ]


def api_candle(opened_ms: int) -> list:
    """The same candle as the API returns it, in milliseconds."""
    row = candle(opened_ms * 1000)
    return [opened_ms, *row[1:6], opened_ms + MINUTE_MS - 1, row[7], 7, *row[9:]]


def zip_bytes(name: str, rows: list[list[str]]) -> bytes:
    """A Binance-style archive with one CSV."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(f"{name}.csv", "\n".join(",".join(row) for row in rows) + "\n")
    return buffer.getvalue()


class FakeBinance:
    """Serve a small, complete snapshot: two archive hours and a two-hour API tail."""

    def __init__(self):
        self.archive_rows = {}
        self.bad_checksum = False
        self.empty_api = False
        self.api_close = None

    def download(self, url: str) -> bytes:
        if "klines?" in url:
            return self.page(url)
        archive_name = re.search(r"/([A-Z]+-1m-[\d-]+)\.zip", url)
        assert archive_name is not None, f"Unexpected archive URL: {url}"
        name = archive_name.group(1)
        content = zip_bytes(
            name, self.archive_rows[name.split("-", 1)[0]].get(name, [])
        )
        if url.endswith(".CHECKSUM"):
            digest = (
                "0" * 64 if self.bad_checksum else hashlib.sha256(content).hexdigest()
            )
            return f"{digest}  {name}.zip\n".encode("ascii")
        return content

    def page(self, url: str) -> bytes:
        if self.empty_api:
            return b"[]"
        query = parse_qs(urlsplit(url).query)
        assert (
            "startTime" in query and "endTime" in query
        ), f"Missing API time bounds: {url}"
        start, end = (int(query[key][0]) for key in ("startTime", "endTime"))
        rows = [api_candle(ms) for ms in range(start, end + 1, MINUTE_MS)][
            : collector.PAGE_LIMIT
        ]
        if self.api_close:
            rows[0][4] = self.api_close
        return json.dumps(rows).encode("ascii")


@pytest.fixture(name="binance")
def fixture_binance(tmp_path, monkeypatch) -> FakeBinance:
    """A shortened snapshot (four hours) in a temporary repository."""
    start = collector.TAIL_START - timedelta(hours=2)
    monkeypatch.setattr(collector, "START", start)
    monkeypatch.setattr(collector, "CUTOFF", collector.TAIL_START + timedelta(hours=2))
    monkeypatch.setattr(collector, "PAGE_LIMIT", 50)
    monkeypatch.setattr(collector, "ROOT", tmp_path)
    monkeypatch.setattr(
        collector,
        "archive_names",
        lambda symbol: [("daily", f"{symbol}-1m-2026-11-30")],
    )
    fake = FakeBinance()
    first = collector.to_us(start)
    for symbol in collector.SYMBOLS:
        rows = [candle(first + i * collector.MINUTE_US) for i in range(120)]
        fake.archive_rows[symbol] = {f"{symbol}-1m-2026-11-30": rows}
        september = tmp_path / collector.SEPTEMBER.format(symbol=symbol)
        september.parent.mkdir(parents=True)
        september.write_text(",".join(candle(first - collector.MINUTE_US)) + "\n")
    monkeypatch.setattr(collector, "download", fake.download)
    return fake


def run(tmp_path: Path) -> int:
    return collector.main(["--output", str(tmp_path / "evaluation")])


def btc_rows(fake: FakeBinance) -> list[list[str]]:
    return fake.archive_rows["BTCUSDT"]["BTCUSDT-1m-2026-11-30"]


def test_complete_snapshot_is_written_with_its_evidence(binance, tmp_path):
    assert run(tmp_path) == 0
    manifest = json.loads((tmp_path / "evaluation/manifest.json").read_text())
    assert set(manifest["assets"]) == set(collector.SYMBOLS)
    for symbol, asset in manifest["assets"].items():
        coverage = asset["coverage"]
        assert coverage["rows"] == coverage["expected_minutes"] == 240
        assert coverage["missing_minutes"] == coverage["invalid_candles"] == []
        assert coverage["in_order"]
        assert coverage["boundaries"]["joins_september"]
        assert coverage["boundaries"]["joins_api_tail"]
        assert len(asset["inputs"][-1]["pages"]) == 3
        for item in asset["inputs"]:
            content = (tmp_path / "evaluation" / symbol / item["file"]).read_bytes()
            assert hashlib.sha256(content).hexdigest() == item["sha256"]


def test_existing_snapshot_is_never_overwritten(binance, tmp_path):
    assert run(tmp_path) == 0
    before = (tmp_path / "evaluation/manifest.json").read_bytes()
    assert run(tmp_path) == 1
    assert (tmp_path / "evaluation/manifest.json").read_bytes() == before


def test_window_must_be_over(binance, tmp_path, monkeypatch):
    future = collector.datetime.now(tz=collector.timezone.utc) + timedelta(days=1)
    monkeypatch.setattr(collector, "CUTOFF", future)
    assert run(tmp_path) == 1
    assert not (tmp_path / "evaluation").exists()


def test_gap_and_identical_duplicate_are_reported(binance, tmp_path):
    rows = btc_rows(binance)
    gap = collector.iso(int(rows[5][0]))
    rows[5] = list(rows[4])
    assert run(tmp_path) == 0
    manifest = json.loads((tmp_path / "evaluation/manifest.json").read_text())
    coverage = manifest["assets"]["BTCUSDT"]["coverage"]
    assert coverage["missing_minutes"] == [gap]
    assert coverage["identical_duplicates"] == 1


def test_invalid_prices_are_reported(binance, tmp_path):
    rows = btc_rows(binance)
    rows[5][2] = "50.0"
    assert run(tmp_path) == 0
    manifest = json.loads((tmp_path / "evaluation/manifest.json").read_text())
    coverage = manifest["assets"]["BTCUSDT"]["coverage"]
    assert coverage["invalid_candles"] == [collector.iso(int(rows[5][0]))]


def break_checksum(fake):
    fake.bad_checksum = True


def break_columns(fake):
    btc_rows(fake)[5] = btc_rows(fake)[5][:5]


def break_window(fake):
    btc_rows(fake)[5] = candle(int(btc_rows(fake)[0][0]) - collector.MINUTE_US)


def break_close_time(fake):
    btc_rows(fake)[5][6] = "1"


def break_duplicate(fake):
    btc_rows(fake)[5] = candle(int(btc_rows(fake)[4][0]), close="100.7")


def break_overlap(fake):
    fake.api_close = "100.9"


def break_api(fake):
    fake.empty_api = True


@pytest.mark.parametrize(
    "fault, message",
    [
        (break_checksum, "checksum"),
        (break_columns, "unexpected row"),
        (break_window, "outside the snapshot"),
        (break_close_time, "closing time"),
        (break_duplicate, "conflicting"),
        (break_overlap, "overlap"),
        (break_api, "overlap"),
    ],
)
def test_untrusted_input_stops_the_collection(
    binance, tmp_path, caplog, fault, message
):
    fault(binance)
    assert run(tmp_path) == 1
    assert message in caplog.text
    assert not (tmp_path / "evaluation/manifest.json").exists()


def test_archive_with_another_file_is_rejected(monkeypatch):
    content = zip_bytes("other", [])
    checksum = f"{hashlib.sha256(content).hexdigest()}  name.zip".encode("ascii")
    monkeypatch.setattr(
        collector,
        "download",
        lambda url: checksum if url.endswith("CHECKSUM") else content,
    )
    with pytest.raises(collector.CollectionError, match="unexpected archive"):
        collector.fetch_archive("BTCUSDT", "daily", "name")


def test_api_candle_before_the_request_is_rejected(monkeypatch):
    start = collector.TAIL_START
    page = json.dumps([api_candle(collector.to_us(start) // 1000 - MINUTE_MS)]).encode()
    monkeypatch.setattr(collector, "download", lambda _url: page)
    with pytest.raises(collector.CollectionError, match="before the request"):
        collector.fetch_klines("BTCUSDT", start, start + timedelta(hours=1))


def test_september_must_end_right_before_the_start(binance, tmp_path, caplog):
    path = tmp_path / collector.SEPTEMBER.format(symbol="BTCUSDT")
    path.write_text(",".join(candle(0)) + "\n")
    assert run(tmp_path) == 1
    assert "September does not end" in caplog.text


def test_published_snapshot_window_is_fixed():
    assert collector.iso(collector.to_us(collector.START)) == "2026-10-01T00:00:00Z"
    assert collector.iso(collector.to_us(collector.CUTOFF)) == "2026-12-01T14:16:00Z"
    names = collector.archive_names("BTCUSDT")
    assert names[0] == ("monthly", "BTCUSDT-1m-2026-10")
    assert len(names) == 31
    assert names[-1] == ("daily", "BTCUSDT-1m-2026-11-30")
