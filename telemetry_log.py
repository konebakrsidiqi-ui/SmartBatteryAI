from datetime import datetime, timezone
import json
from pathlib import Path
from urllib import error, request

LOG_PATH = Path("alertes_log.jsonl")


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
    with path.open("r", encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.strip()
            if not ligne:
                continue
            item = json.loads(ligne)
            if not item.get("envoye", False) and item.get("alerte") != "OK":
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

    lignes = []
    with path.open("r", encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.strip()
            if ligne:
                lignes.append(json.loads(ligne))

    envoyees = 0
    erreur_reseau = False

    for item in lignes:
        est_alerte = item.get("alerte") != "OK"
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
        1 for item in lignes if not item.get("envoye", False) and item.get("alerte") != "OK"
    )

    if erreur_reseau:
        msg = f"Reseau indisponible : {envoyees} envoyee(s), {restant} gardee(s) hors ligne"
    elif not endpoint_url and simuler_sans_url:
        msg = f"Simulation locale : {envoyees} alerte(s) marquee(s) envoyee(s)"
    else:
        msg = f"Synchronisation terminee : {envoyees} envoyee(s), {restant} en attente"

    return envoyees, restant, msg
