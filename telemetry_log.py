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


def lire_historique_batterie(battery_id: str, log_file=LOG_PATH) -> list[dict]:
    path = Path(log_file)
    if not path.exists() or not battery_id:
        return []
    historique = []
    for item in _charger_lignes_jsonl(path):
        bid = item.get("battery_id") or item.get("id_batterie")
        if str(bid).strip() == str(battery_id).strip() and item.get("timestamp_utc"):
            historique.append(item)
    historique.sort(key=lambda x: str(x.get("timestamp_utc", "")))
    return historique


def estimer_jours_restants(historique: list[dict], soh_seuil: float = 70.0) -> str:
    if len(historique) < 2:
        return "Donnees insuffisantes (au moins 2 releves)"

    p1, p2 = historique[-2], historique[-1]
    t1 = datetime.fromisoformat(str(p1["timestamp_utc"]).replace("Z", "+00:00"))
    t2 = datetime.fromisoformat(str(p2["timestamp_utc"]).replace("Z", "+00:00"))
    dt_jours = (t2 - t1).total_seconds() / 86400.0

    soh1 = p1.get("soh_pct", p1.get("soh_ml_pct", p1.get("soh_physique_pct")))
    soh2 = p2.get("soh_pct", p2.get("soh_ml_pct", p2.get("soh_physique_pct")))
    if dt_jours <= 0 or soh1 is None or soh2 is None:
        return "Intervalle ou SoH non exploitable"

    pente = (float(soh2) - float(soh1)) / dt_jours
    if pente >= 0:
        return "Pas de baisse detectee sur cet intervalle"

    marge = float(soh2) - soh_seuil
    if marge <= 0:
        return f"Seuil {soh_seuil}% deja atteint"

    jours = int(round(marge / abs(pente)))
    return f"~{jours} j estimes vers {soh_seuil}% (tendance indicative)"


def formater_recu(diagnostic: dict, tendance: str = "") -> str:
    lignes = [
        "=== RECU DIAGNOSTIC SMARTBATTERYAI ===",
        f"Batterie   : {diagnostic.get('battery_id', 'N/A')}",
        f"Date (UTC) : {diagnostic.get('timestamp_utc', 'N/A')}",
        f"Chimie     : {diagnostic.get('chimie', 'N/A')}",
        f"Tension    : {diagnostic.get('tension_v', 'N/A')} V",
        f"Resistance : {diagnostic.get('resistance_mohm', 'N/A')} mOhm",
        f"Temperature: {diagnostic.get('temp_c', 'N/A')} C",
        f"SoH        : {diagnostic.get('soh_pct', 'N/A')} %",
        f"RUL        : {diagnostic.get('rul_cycles', 'N/A')} cycles",
        f"Etat / Al. : {diagnostic.get('etat', 'N/A')} | {diagnostic.get('alerte', 'Aucune')}",
    ]
    if tendance:
        lignes.append(f"Tendance   : {tendance}")
    lignes.append("=====================================")
    return "\n".join(lignes)
