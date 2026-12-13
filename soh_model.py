def detecter_chimie(tension_v, resistance_mohm, temp_c=25.0):
    """
    Estime la chimie probable d'une batterie (profils indicatifs a calibrer sur terrain)
    et retourne (chimie, confiance_pct, remarque).
    """
    if tension_v < 0 or resistance_mohm <= 0:
        return "Invalide", 0.0, "Mesures hors plage physique"

    # Profil indicatif pack Lithium / LiFePO4 (ex. ~12.8V - 13.6V au repos)
    if 12.8 <= tension_v <= 14.6 and resistance_mohm <= 25.0:
        confiance = 80.0 if resistance_mohm <= 15.0 else 65.0
        return "Lithium", confiance, "Tension haute et resistance faible"

    # Profil indicatif Gel 12V (resistance souvent un peu plus elevee que AGM a capacite egale)
    if 11.5 <= tension_v <= 13.0 and resistance_mohm > 12.0:
        confiance = 75.0 if 12.0 <= tension_v <= 12.9 else 60.0
        return "Gel", confiance, "Plage tension 12V avec resistance moderee/elevee"

    # Profil indicatif AGM / Plomb 12V
    if 11.5 <= tension_v <= 13.0 and resistance_mohm <= 12.0:
        confiance = 75.0 if 12.0 <= tension_v <= 12.8 else 60.0
        return "AGM / Plomb", confiance, "Plage tension 12V avec resistance faible"

    return "Indeterminee", 40.0, "Mesures ambiguës : verifier la tension nominale ou faire un test de charge"


def r_reference_par_chimie(chimie):
    references = {
        "Lithium": 6.0,
        "AGM / Plomb": 7.5,
        "Gel": 10.0,
    }
    return references.get(chimie, 8.0)

def estimer_soh(tension_v, resistance_mohm, r_neuve_mohm=None, temp_c=25.0):
    """Estime le State of Health (0 a 100 %) a partir de la tension et de la resistance interne."""
    if tension_v < 0 or resistance_mohm <= 0:
        return 0.0

    chimie, _, _ = detecter_chimie(tension_v, resistance_mohm, temp_c=temp_c)
    r_ref = (
        r_neuve_mohm
        if (r_neuve_mohm is not None and r_neuve_mohm > 0)
        else r_reference_par_chimie(chimie)
    )

    facteur_temp = max(0.5, 1.0 + 0.005 * (temp_c - 25.0))
    r_corrigee = max(0.1, resistance_mohm / facteur_temp)
    ratio = r_ref / r_corrigee
    soh_res = min(100.0, max(0.0, ratio * 100.0))

    if chimie != "Lithium":
        if tension_v < 11.5:
            soh_res *= 0.75
        elif tension_v < 12.0:
            soh_res *= 0.90

    return round(min(100.0, max(0.0, soh_res)), 1)


def evaluer_batterie(tension_v, resistance_mohm, r_neuve_mohm=None, temp_c=25.0, battery_id="BAT-001"):
    """Produit le diagnostic complet pour l'interface et l'export."""
    chimie, confiance, remarque = detecter_chimie(tension_v, resistance_mohm, temp_c=temp_c)
    soh = estimer_soh(tension_v, resistance_mohm, r_neuve_mohm=r_neuve_mohm, temp_c=temp_c)

    if tension_v < 0 or resistance_mohm <= 0:
        etat = "Invalide"
        alerte = "Mesure hors plage"
        action = "Verifier capteurs et connexions"
        recuperable = "Non"
        motif_recuperation = "Donnees invalides"
    elif chimie == "Lithium":
        if soh >= 80.0 and tension_v >= 12.8:
            etat = "Bon"
            alerte = "Aucune"
            action = "Service normal"
            recuperable = "Non requis"
            motif_recuperation = "Pack lithium sain"
        elif soh >= 50.0 and tension_v >= 11.5:
            etat = "A surveiller"
            alerte = "Degradation moderee"
            action = "Verifier BMS / equilibrage"
            recuperable = "A verifier"
            motif_recuperation = "Verifier BMS/cellules"
        else:
            etat = "Critique"
            alerte = "Tension basse ou resistance elevee"
            action = "Verifier BMS / cellules"
            recuperable = "Non"
            motif_recuperation = "Tension basse ou resistance elevee"
    else:
        if soh >= 80.0 and tension_v >= 12.2:
            etat = "Bon"
            alerte = "Aucune"
            action = "Service normal"
            recuperable = "Non requis"
            motif_recuperation = "Batterie saine"
        elif soh >= 50.0 and tension_v >= 11.5:
            etat = "A surveiller"
            alerte = "Degradation moderee"
            action = "Charge / desulfatation legere"
            recuperable = "Recuperable"
            motif_recuperation = "Desulfatation / charge possible"
        else:
            etat = "Critique"
            alerte = "SoH faible / tension basse"
            action = "Tester desulfatation ou remplacement"
            recuperable = "Recuperable" if tension_v >= 10.5 else "Non recuperable"
            motif_recuperation = (
                "Desulfatation / charge possible"
                if tension_v >= 10.5
                else "Batterie trop faible ou cellule HS"
            )

    return {
        "battery_id": battery_id,
        "chimie": chimie,
        "confidence_pct": confiance,
        "soh_pct": soh,
        "etat": etat,
        "alerte": alerte,
        "action": action,
        "recuperable": recuperable,
        "motif_recuperation": motif_recuperation,
        "remarque": remarque,
    }

import csv
from datetime import datetime
from pathlib import Path

def enregistrer_diagnostic_csv(diag, tension_v, resistance_mohm, temp_c, chemin_csv="diagnostics_log.csv"):
    """Ajoute une ligne de diagnostic dans un fichier CSV."""
    fichier = Path(chemin_csv)
    nouveau = not fichier.exists()
    champs = [
        "timestamp",
        "battery_id",
        "tension_v",
        "resistance_mohm",
        "temp_c",
        "chimie",
        "confidence_pct",
        "soh_pct",
        "etat",
        "recuperable",
        "motif_recuperation",
        "alerte",
        "action",
    ]
    ligne = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "battery_id": diag.get("battery_id", ""),
        "tension_v": tension_v,
        "resistance_mohm": resistance_mohm,
        "temp_c": temp_c,
        "chimie": diag.get("chimie", ""),
        "confidence_pct": diag.get("confidence_pct", ""),
        "soh_pct": diag.get("soh_pct", ""),
        "etat": diag.get("etat", ""),
        "recuperable": diag.get("recuperable", ""),
        "motif_recuperation": diag.get("motif_recuperation", ""),
        "alerte": diag.get("alerte", ""),
        "action": diag.get("action", ""),
    }
    with open(fichier, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=champs)
        if nouveau:
            writer.writeheader()
        writer.writerow(ligne)
    return str(fichier)
