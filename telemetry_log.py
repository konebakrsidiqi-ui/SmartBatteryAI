from datetime import datetime, timezone
import json
from pathlib import Path

LOG_PATH = Path("alertes_log.jsonl")


def enregistrer_diagnostic(diagnostic, site_id="SITE-01", log_file=LOG_PATH):
    """
    Ajoute un enregistrement JSON dans alertes_log.jsonl pour usage hors ligne
    et file d'attente de signalement a distance.
    """
    record = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "site_id": site_id,
        "envoye": False,
        **diagnostic,
    }
    with Path(log_file).open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def compter_alertes_en_attente(log_file=LOG_PATH):
    """Compte les alertes non encore transmises a distance."""
    path = Path(log_file)
    if not path.exists():
        return 0
    en_attente = 0
    with path.open("r", encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.strip()
            if not ligne:
                continue
            item = json.loads(ligne)
            if not item.get("envoye", False) and item.get("alerte") != "OK":
                en_attente += 1
    return en_attente
