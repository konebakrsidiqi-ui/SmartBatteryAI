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
    """
    Estime le State of Health (0 a 100 %) a partir de la tension, de la resistance interne
    et d'une resistance de reference (ajustee si besoin).
    """
    chimie, _, _ = detecter_chimie(tension_v, resistance_mohm, temp_c=temp_c)
    r_ref = r_neuve_mohm if (r_neuve_mohm and r_neuve_mohm > 0) else r_reference_par_chimie(chimie)

    if resistance_mohm <= 0:
        return 0.0

    # Correction legere de temperature autour de 25 C
    facteur_temp = 1.0 + 0.005 * (temp_c - 25.0)
    r_corrigee = max(0.1, resistance_mohm / max(0.5, facteur_temp))

    # Ratio de resistance : plus R augmente vs R_ref, plus le SoH baisse
    ratio = r_ref / r_corrigee
    soh_res = min(100.0, max(0.0, ratio * 100.0))

    # Bonus/malus leger selon la tension observee
    if chimie == "Lithium":
        soh_v = min(100.0, max(0.0, ((tension_v - 11.5) / (13.3 - 11.5)) * 100.0))
    else:
        soh_v = min(100.0, max(0.0, ((tension_v - 10.5) / (12.7 - 10.5)) * 100.0))

    soh = 0.75 * soh_res + 0.25 * soh_v
    return round(min(100.0, max(0.0, soh)), 1)


def evaluer_batterie(tension_v, resistance_mohm, r_neuve_mohm=None, temp_c=25.0, battery_id="BAT-001"):
    """
    Retourne un dictionnaire complet pret pour l'interface technicien et l'alerte distante.
    """
    chimie, confiance, remarque = detecter_chimie(tension_v, resistance_mohm, temp_c=temp_c)
    soh = estimer_soh(tension_v, resistance_mohm, r_neuve_mohm=r_neuve_mohm, temp_c=temp_c)

    if soh >= 85.0:
        etat = "Bon etat"
        alerte = "OK"
        action = "Exploitation normale"
    elif soh >= 60.0:
        etat = "A surveiller"
        alerte = "ALERTE_MODERE"
        action = "Verifier charge et surveiller evolution de la resistance"
    else:
        etat = "Faible / A verifier"
        alerte = "ALERTE_CRITIQUE"
        action = "Diagnostic approfondi / remise en etat ou remplacement"

    if confiance < 60.0 and alerte == "OK":
        alerte = "VERIFICATION_CHIMIE"

    return {
        "battery_id": battery_id,
        "chimie": chimie,
        "confiance_pct": confiance,
        "soh_pct": soh,
        "etat": etat,
        "alerte": alerte,
        "action": action,
        "remarque": remarque,
    }
