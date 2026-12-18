from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any


COLONNES_CSV = [
    "date_diagnostic",
    "chimie",
    "n_est",
    "n_max_ref",
    "soh_pct",
    "r0_eff_mohm",
    "r0_ajuste_mohm",
    "source_r0",
    "delta_r_mohm",
    "facteur_t",
    "k_eff",
    "ratio_capacite",
    "statut",
    "recommandation",
    "chimie_detectee",
    "confiance_detection",
    "notes",
]


def _preparer_ligne(resultat: dict[str, Any]) -> dict[str, Any]:
    """Ajoute l'horodatage et aplatit les champs utiles pour JSON/CSV."""
    ligne = dict(resultat)
    ligne["date_diagnostic"] = datetime.now().isoformat(timespec="seconds")

    detection = ligne.pop("detection_chimie", None) or {}
    ligne["chimie_detectee"] = detection.get("chimie_detectee", "")
    ligne["confiance_detection"] = detection.get("confiance", "")

    notes = ligne.get("notes", [])
    if isinstance(notes, list):
        ligne["notes"] = " | ".join(str(n) for n in notes)

    return ligne


def exporter_json(resultat: dict[str, Any], chemin_fichier: str = "rapport_batterie.json") -> str:
    """Enregistre un diagnostic complet au format JSON."""
    payload = dict(resultat)
    payload["date_diagnostic"] = datetime.now().isoformat(timespec="seconds")

    chemin = Path(chemin_fichier)
    chemin.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(chemin.resolve())


def exporter_csv(resultat: dict[str, Any], chemin_fichier: str = "historique_batteries.csv") -> str:
    """Ajoute un diagnostic au fichier CSV (crée l'en-tête si absent)."""
    chemin = Path(chemin_fichier)
    fichier_existe = chemin.exists() and chemin.stat().st_size > 0
    ligne = _preparer_ligne(resultat)

    with chemin.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLONNES_CSV, extrasaction="ignore")
        if not fichier_existe:
            writer.writeheader()
        writer.writerow(ligne)

    return str(chemin.resolve())
