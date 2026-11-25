"""Ticker contract: accept future rows without inventing financial semantics."""

import csv
import io
import re
from dataclasses import dataclass
from datetime import datetime

COLUMNS = ["INSERT_TIMESTAMP", "TIP", "YERLESIM", "SIRA", "VERI1", "VERI2", "VERI3", "VERI4"]
MAX_BYTES = 2_000_000
NUMBER = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?\Z")


class InvalidSnapshot(ValueError):
    pass


@dataclass(frozen=True)
class Snapshot:
    rows: tuple[dict[str, str], ...]
    timestamp: str


def check_quoting(text: str) -> None:
    # csv.reader(strict=True) still accepts quotes inside an unquoted field.
    # Enforce the same quoted-field boundaries as the browser's RFC parser.
    state, index = "start", 0
    while index < len(text):
        char = text[index]
        if state == "quoted":
            if char == '"':
                if text[index:index + 2] == '""':
                    index += 1
                else:
                    state = "closed"
        elif char == '"' and state == "start":
            state = "quoted"
        elif char in ",\r\n":
            if char == "\r":
                index += 1
                if index >= len(text) or text[index] != "\n":
                    raise InvalidSnapshot("CSV satır sonu geçersiz")
            state = "start"
        elif state == "closed" or char == '"':
            raise InvalidSnapshot("CSV tırnaklama geçersiz")
        else:
            state = "plain"
        index += 1
    if state != "start":
        raise InvalidSnapshot("CSV kaydı tamamlanmamış")


def validate(data: bytes) -> Snapshot:
    if not data or len(data) > MAX_BYTES or not data.endswith(b"\n"):
        raise InvalidSnapshot("CSV boş, çok büyük veya son kaydı tamamlanmamış")
    try:
        text = data.decode("utf-8-sig")
        check_quoting(text)
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        if next(reader, None) != COLUMNS:
            raise InvalidSnapshot("CSV başlığı beklenen sekiz kolonla eşleşmiyor")
        rows, names, orders, timestamps = [], set(), set(), set()
        for cells in reader:
            if len(cells) != len(COLUMNS):
                raise InvalidSnapshot("CSV kolon sayısı yanlış")
            row = dict(zip(COLUMNS, cells, strict=True))
            if any(not value.strip() or value != value.strip() or
                   len(value) > 512 or any(ord(c) < 32 for c in value) for value in cells):
                raise InvalidSnapshot("CSV alanı boş, çok uzun veya kontrol karakteri içeriyor")
            stamp = row["INSERT_TIMESTAMP"]
            if datetime.strptime(stamp, "%d/%m/%Y %H:%M").strftime("%d/%m/%Y %H:%M") != stamp:
                raise InvalidSnapshot("CSV zamanı GG/AA/YYYY SS:DD olmalıdır")
            if not re.fullmatch(r"[1-9][0-9]{0,14}", row["SIRA"]):
                raise InvalidSnapshot("SIRA pozitif bir tam sayı olmalıdır")
            order, name = int(row["SIRA"]), row["VERI1"]
            if order in orders or name in names:
                raise InvalidSnapshot("Gösterge adı ve SIRA benzersiz olmalıdır")
            for key in ("VERI2", "VERI3"):
                value = row[key]
                if not NUMBER.fullmatch(value) or sum(c.isdigit() for c in value) > 100:
                    raise InvalidSnapshot(f"{key}: noktalı ondalık sayı bekleniyor")
            if row["VERI4"].lower() not in {"up", "down", "stable"}:
                raise InvalidSnapshot("VERI4 up/down/stable olmalıdır")
            # Do not infer a direction, percentage unit or economic interpretation
            # from VERI3. The producer owns these semantics, including future CPI.
            orders.add(order)
            names.add(name)
            timestamps.add(stamp)
            rows.append(row)
        if not rows or len(timestamps) != 1:
            raise InvalidSnapshot("Boş veya farklı snapshot zamanları içeren CSV")
        return Snapshot(tuple(sorted(rows, key=lambda row: int(row["SIRA"]))), timestamps.pop())
    except (UnicodeError, csv.Error, ValueError) as exc:
        if isinstance(exc, InvalidSnapshot):
            raise
        raise InvalidSnapshot(f"CSV ayrıştırılamadı: {exc}") from exc
