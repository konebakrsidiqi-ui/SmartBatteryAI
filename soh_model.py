from __future__ import annotations

import math
from typing import Any


BASE_CHIMIE: dict[str, dict[str, float]] = {
    "lithium": {
        "c_ref": 100.0,
        "r0": 6.0,
        "k": 0.008,
        "p": 1.10,
        "alpha_t": 0.010,
        "gamma": 0.50,
        "n_max": 1500.0,
    },
    "gel": {
        "c_ref": 100.0,
        "r0": 8.5,
        "k": 0.012,
        "p": 1.15,
        "alpha_t": 0.015,
        "gamma": 0.50,
        "n_max": 800.0,
    },
    "agm": {
        "c_ref": 100.0,
        "r0": 7.5,
        "k": 0.011,
        "p": 1.12,
        "alpha_t": 0.012,
        "gamma": 0.50,
        "n_max": 700.0,
    },
    "plomb": {
        "c_ref": 100.0,
        "r0": 10.0,
        "k": 0.015,
        "p": 1.20,
        "alpha_t": 0.018,
        "gamma": 0.50,
        "n_max": 500.0,
    },
}


def _facteur_temperature(temperature_c: float, alpha_t: float, t_ref_c: float = 25.0) -> float:
    """Facteur thermique f_T positif, borné pour éviter tout comportement instable."""
    facteur = 1.0 + alpha_t * (temperature_c - t_ref_c)
    return max(facteur, 0.1)


def _evaluer_diagnostic(n_est: float, n_max: float, delta_r_mohm: float) -> tuple[float, str, str]:
    """Calcule soh_pct (0 à 100 %), statut et recommandation terrain."""
    if n_max <= 0.0:
        soh_pct = 100.0
    else:
        soh_pct = max(0.0, min(100.0, 100.0 * (1.0 - (n_est / n_max))))

    if delta_r_mohm <= 0.0 or soh_pct >= 90.0:
        statut = "Bon / Faible hausse de résistance"
        recommandation = "Utilisation normale ; conserver un suivi périodique."
    elif soh_pct >= 65.0:
        statut = "Usure modérée"
        recommandation = "Surveiller l'évolution de R_int et la température en charge."
    elif soh_pct >= 40.0:
        statut = "Usure avancée / À surveiller"
        recommandation = "Contrôle approfondi recommandé (capacité réelle / désulfatation ou équilibrage)."
    else:
        statut = "Fin de vie probable"
        recommandation = "Remplacement ou reconditionnement à envisager."

    return round(soh_pct, 1), statut, recommandation


def detecter_chimie(
    tension_v: float,
    resistance_mohm: float,
    temp_c: float = 25.0,
) -> dict[str, Any]:
    """
    Estime la chimie probable d'une batterie à partir de la tension et de la résistance
    (profils indicatifs à calibrer sur mesures réelles).
    """
    if tension_v <= 0.0 or resistance_mohm <= 0.0:
        return {
            "chimie_detectee": "indeterminee",
            "confiance": 0.0,
            "remarque": "Mesures hors plage physique (tension ou résistance <= 0).",
            "temp_c": temp_c,
        }

    # Profil indicatif pack Lithium / LiFePO4 (plage indicative ~12.8V - 14.6V)
    if 12.8 <= tension_v <= 14.6 and resistance_mohm <= 25.0:
        confiance = 80.0 if resistance_mohm <= 15.0 else 65.0
        return {
            "chimie_detectee": "lithium",
            "confiance": confiance,
            "remarque": "Tension élevée et résistance relativement faible (profil lithium indicatif).",
            "temp_c": temp_c,
        }

    # Profil indicatif Gel 12V
    if 11.5 <= tension_v <= 13.0 and resistance_mohm > 12.0:
        confiance = 75.0 if 12.0 <= tension_v <= 12.9 else 60.0
        return {
            "chimie_detectee": "gel",
            "confiance": confiance,
            "remarque": "Plage tension 12V avec résistance modérée/élevée (profil gel indicatif).",
            "temp_c": temp_c,
        }

    # Profil indicatif AGM / Plomb 12V
    if 11.5 <= tension_v <= 13.0 and resistance_mohm <= 12.0:
        confiance = 75.0 if 12.2 <= tension_v <= 12.8 else 60.0
        return {
            "chimie_detectee": "agm",
            "confiance": confiance,
            "remarque": "Plage tension 12V avec résistance faible (profil AGM/plomb indicatif).",
            "temp_c": temp_c,
        }

    return {
        "chimie_detectee": "indeterminee",
        "confiance": 40.0,
        "remarque": "Mesures ambiguës : préciser la chimie manuellement ou vérifier la tension à vide/charge.",
        "temp_c": temp_c,
    }


def estimer_cycles(
    r_int_mohm: float,
    temperature_c: float,
    chimie: str,
    capacite_ah: float | None = None,
    r0_propre_mohm: float | None = None,
    t_ref_c: float = 25.0,
) -> dict[str, Any]:
    """
    Estime le nombre de cycles N_est et le SoH (%) à partir de R_int, T, la chimie,
    et optionnellement C_nom et R0_propre.
    """
    cle_chimie = chimie.strip().lower()
    if cle_chimie not in BASE_CHIMIE:
        disponibles = ", ".join(sorted(BASE_CHIMIE.keys()))
        raise ValueError(f"Chimie inconnue '{chimie}'. Choisir parmi : {disponibles}")

    if r_int_mohm < 0.0:
        raise ValueError("La résistance interne r_int_mohm doit être positive ou nulle.")
    if capacite_ah is not None and capacite_ah <= 0.0:
        raise ValueError("La capacité nominale capacite_ah doit être strictement positive.")
    if r0_propre_mohm is not None and r0_propre_mohm <= 0.0:
        raise ValueError("La résistance initiale r0_propre_mohm doit être strictement positive.")

    params = BASE_CHIMIE[cle_chimie]
    c_ref = params["c_ref"]
    r0_base = params["r0"]
    k_base = params["k"]
    p = params["p"]
    alpha_t = params["alpha_t"]
    gamma = params["gamma"]
    n_max = params["n_max"]

    notes: list[str] = []

    if capacite_ah is not None:
        ratio_cap = c_ref / capacite_ah
        echelle = ratio_cap ** gamma
    else:
        ratio_cap = 1.0
        echelle = 1.0
        notes.append("capacite_ah non fournie : ratio de capacité fixé à 1.0 (référence C_ref).")

    r0_ajuste = r0_base * echelle
    k_eff = k_base * echelle

    if r0_propre_mohm is not None:
        r0_eff = r0_propre_mohm
        source_r0 = "r0_propre"
    else:
        r0_eff = r0_ajuste
        source_r0 = "r0_ajuste"

    delta_r = max(r_int_mohm - r0_eff, 0.0)
    f_t = _facteur_temperature(temperature_c, alpha_t=alpha_t, t_ref_c=t_ref_c)

    denominateur = k_eff * f_t
    if delta_r == 0.0 or denominateur <= 0.0:
        n_est = 0.0
    else:
        n_est = (delta_r / denominateur) ** (1.0 / p)
        if not math.isfinite(n_est):
            n_est = 0.0

    n_est_arrondi = round(n_est, 1)
    soh_pct, statut, recommandation = _evaluer_diagnostic(n_est_arrondi, n_max, delta_r)

    return {
        "chimie": cle_chimie,
        "n_est": n_est_arrondi,
        "n_max_ref": n_max,
        "soh_pct": soh_pct,
        "r0_eff_mohm": round(r0_eff, 4),
        "r0_ajuste_mohm": round(r0_ajuste, 4),
        "source_r0": source_r0,
        "delta_r_mohm": round(delta_r, 4),
        "facteur_t": round(f_t, 4),
        "k_eff": round(k_eff, 6),
        "ratio_capacite": round(ratio_cap, 4),
        "statut": statut,
        "recommandation": recommandation,
        "notes": notes,
    }


def diagnostiquer_batterie(
    r_int_mohm: float,
    temperature_c: float,
    tension_v: float | None = None,
    chimie: str | None = None,
    capacite_ah: float | None = None,
    r0_propre_mohm: float | None = None,
) -> dict[str, Any]:
    """
    Point d'entrée unique : utilise la chimie fournie ou tente de la détecter
    si `tension_v` est fournie, puis exécute `estimer_cycles`.
    """
    detection: dict[str, Any] | None = None
    chimie_retenue = chimie.strip().lower() if chimie else None

    if not chimie_retenue:
        if tension_v is None:
            raise ValueError("Fournir `chimie` ou `tension_v` pour lancer le diagnostic.")
        detection = detecter_chimie(tension_v=tension_v, resistance_mohm=r_int_mohm, temp_c=temperature_c)
        if detection["chimie_detectee"] == "indeterminee":
            raise ValueError(f"Chimie indéterminée : {detection['remarque']}")
        chimie_retenue = detection["chimie_detectee"]

    diagnostic = estimer_cycles(
        r_int_mohm=r_int_mohm,
        temperature_c=temperature_c,
        chimie=chimie_retenue,
        capacite_ah=capacite_ah,
        r0_propre_mohm=r0_propre_mohm,
    )
    if detection is not None:
        diagnostic["detection_chimie"] = detection
    return diagnostic
