from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_JSONL = Path("telemetry_log.jsonl")
DEFAULT_CSV = Path("telemetry_log.csv")

CSV_COLUMNS = [
    "timestamp_utc",
    "battery_id",
    "chimie",
    "cycle",
    "tension_v",
    "courant_a",
    "temperature_c",
    "r_int_mohm",
    "capacite_ah",
    "soh_pct",
    "rul_cycles",
    "statut",
]


def enregistrer_telemetrie(
    mesures: dict[str, Any],
    rapport: dict[str, Any] | None = None,
    battery_id: str = "BAT-01",
    jsonl_path: Path | str = DEFAULT_JSONL,
    csv_path: Path | str = DEFAULT_CSV,
) -> dict[str, Any]:
    """Ajoute une entree horodatee dans le journal JSONL et le CSV de telemetrie."""
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    diag = rapport if isinstance(rapport, dict) else {}

    entry = {
        "timestamp_utc": ts,
        "battery_id": battery_id or "BAT-01",
        "chimie": diag.get("chimie_detectee") or mesures.get("chimie", "Lithium"),
        "cycle": mesures.get("cycle", diag.get("n_est")),
        "tension_v": mesures.get("tension_v"),
        "courant_a": mesures.get("courant_a"),
        "temperature_c": mesures.get("temperature_c", mesures.get("temp_c")),
        "r_int_mohm": mesures.get("r_int_mohm", mesures.get("resistance_mohm")),
        "capacite_ah": mesures.get("capacite_ah"),
        "soh_pct": diag.get("soh_pct"),
        "rul_cycles": diag.get("rul_cycles"),
        "statut": diag.get("statut", ""),
    }

    p_jsonl = Path(jsonl_path)
    with p_jsonl.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    p_csv = Path(csv_path)
    write_header = not p_csv.exists() or p_csv.stat().st_size == 0
    with p_csv.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        if write_header:
            writer.writeheader()
        writer.writerow({col: entry.get(col, "") for col in CSV_COLUMNS})

    return entry


def lire_dernieres_mesures(limit: int = 20, jsonl_path: Path | str = DEFAULT_JSONL) -> list[dict[str, Any]]:
    """Retourne les N dernieres entrees de telemetrie."""
    p_jsonl = Path(jsonl_path)
    if not p_jsonl.exists():
        return []
    lines = p_jsonl.read_text(encoding="utf-8").splitlines()
    out: list[dict[str, Any]] = []
    for line in lines[-max(1, limit):]:
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out
