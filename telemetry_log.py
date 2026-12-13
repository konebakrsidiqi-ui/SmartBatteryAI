from datetime import datetime, timezone
import json
from pathlib import Path
from urllib import error, request

LOG_PATH = Path("alertes_log.jsonl")
_STATUTS_INACTIFS = {"", "ok", "aucune", "none", "null"}


def _est_alerte_active(item: dict) -> bool:
    valeur = item.get("alerte")
    if valeur is None:
        return False
    return str(valeur).strip().lower() not in _STATUTS_INACTIFS


def _charger_lignes_jsonl(path: Path) -> list[dict]:
    lignes: list[dict] = []
    with path.open("r", encoding="utf-8") as f:
        for ligne in f:
            texte = ligne.strip()
            if not texte:
                continue
            try:
                data = json.loads(texte)
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict):
                lignes.append(data)
    return lignes


def enregistrer_diagnostic(diagnostic, site_id="SITE-01", log_file=LOG_PATH):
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
    path = Path(log_file)
    if not path.exists():
        return 0
    en_attente = 0
    for item in _charger_lignes_jsonl(path):
        if not item.get("envoye", False) and _est_alerte_active(item):
            en_attente += 1
    return en_attente


def _poster_json(url, payload, timeout=5):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with request.urlopen(req, timeout=timeout) as resp:
        return 200 <= resp.status < 300


def synchroniser_alertes(endpoint_url="", log_file=LOG_PATH, simuler_sans_url=True):
    path = Path(log_file)
    if not path.exists():
        return 0, 0, "Aucun journal d'alertes trouve"

    lignes = _charger_lignes_jsonl(path)
    envoyees = 0
    erreur_reseau = False

    for item in lignes:
        est_alerte = _est_alerte_active(item)
        deja_envoye = item.get("envoye", False)
        if est_alerte and not deja_envoye and not erreur_reseau:
            if endpoint_url:
                try:
                    ok = _poster_json(endpoint_url, item)
                except (error.URLError, TimeoutError, OSError):
                    ok = False
                if ok:
                    item["envoye"] = True
                    item["envoye_utc"] = datetime.now(timezone.utc).isoformat()
                    envoyees += 1
                else:
                    erreur_reseau = True
            elif simuler_sans_url:
                item["envoye"] = True
                item["envoye_utc"] = datetime.now(timezone.utc).isoformat()
                item["mode_envoi"] = "simulation_locale"
                envoyees += 1

    with path.open("w", encoding="utf-8") as f:
        for item in lignes:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    restant = sum(
        1 for item in lignes if not item.get("envoye", False) and _est_alerte_active(item)
    )

    if erreur_reseau:
        msg = f"Reseau indisponible : {envoyees} envoyee(s), {restant} gardee(s) hors ligne"
    elif not endpoint_url and simuler_sans_url:
        msg = f"Simulation locale : {envoyees} alerte(s) marquee(s) envoyee(s)"
    else:
        msg = f"Synchronisation terminee : {envoyees} envoyee(s), {restant} en attente"

    return envoyees, restant, msg
