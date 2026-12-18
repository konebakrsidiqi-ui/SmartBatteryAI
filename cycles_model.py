from __future__ import annotations

import math
from typing import Any


BASE_CHIMIE: dict[str, dict[str, float]] = {
    "lithium": {
        "c_ref": 100.0,
        "r0": 6.0,
        "k": 0.008,
        "p": 1.10,
        "alpha_t": 0.01,
        "gamma": 0.50,
    },
    "gel": {
        "c_ref": 100.0,
        "r0": 8.5,
        "k": 0.012,
        "p": 1.15,
        "alpha_t": 0.015,
        "gamma": 0.50,
    },
    "agm": {
        "c_ref": 100.0,
        "r0": 7.5,
        "k": 0.011,
        "p": 1.12,
        "alpha_t": 0.012,
        "gamma": 0.50,
    },
    "plomb": {
        "c_ref": 100.0,
        "r0": 10.0,
        "k": 0.015,
        "p": 1.20,
        "alpha_t": 0.018,
        "gamma": 0.50,
    },
}


def _facteur_temperature(temperature_c: float, alpha_t: float, t_ref_c: float = 25.0) -> float:
    facteur = 1.0 + alpha_t * (temperature_c - t_ref_c)
    return max(facteur, 0.1)


def _evaluer_statut(n_est: float, delta_r_mohm: float) -> str:
    if delta_r_mohm <= 0.0 or n_est < 50.0:
        return "Neuf / Faible hausse de résistance"
    if n_est < 400.0:
        return "Usure modérée"
    if n_est < 800.0:
        return "Usure avancée / À surveiller"
    return "Fin de vie probable"


def estimer_cycles(
    r_int_mohm: float,
    temperature_c: float,
    chimie: str,
    capacite_ah: float | None = None,
    r0_propre_mohm: float | None = None,
    t_ref_c: float = 25.0,
) -> dict[str, Any]:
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

    return {
        "n_est": n_est_arrondi,
        "r0_eff_mohm": round(r0_eff, 4),
        "r0_ajuste_mohm": round(r0_ajuste, 4),
        "source_r0": source_r0,
        "delta_r_mohm": round(delta_r, 4),
        "facteur_t": round(f_t, 4),
        "k_eff": round(k_eff, 6),
        "ratio_capacite": round(ratio_cap, 4),
        "statut": _evaluer_statut(n_est_arrondi, delta_r),
        "notes": notes,
    }
