def detecter_chimie(tension_v, resistance_mohm, temp_c=25.0):
    """
    Estime la chimie probable d'une batterie (profils indicatifs a calibrer sur terrain)
    et retourne (chimie, confiance_pct, remarque).
    """
    if tension_v <= 0 or resistance_mohm <= 0:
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

    return "Indeterminee", 40.0, "Mesures ambigues : verifier la tension nominale ou faire un test de charge"


def r_reference_par_chimie(chimie):
    references = {
        "Lithium": 6.0,
        "AGM / Plomb": 5.0,
        "Gel": 8.0,
        "Indeterminee": 6.0,
    }
    return references.get(chimie, 6.0)


def estimer_soh(
    tension_v,
    resistance_mohm,
    r_neuve_mohm=None,
    temp_c=25.0,
    capacite_ah=None,
    capacite_nominale_ah=None,
    chimie=None,
):
    """
    Estime le State of Health (SoH en %) a partir de la resistance interne,
    de la temperature et, si disponibles, de la capacite mesuree / nominale.
    """
    if tension_v <= 0 or resistance_mohm <= 0:
        return 0.0

    chimie_active = chimie or detecter_chimie(tension_v, resistance_mohm, temp_c)[0]
    r_ref = r_neuve_mohm if (r_neuve_mohm is not None and r_neuve_mohm > 0) else r_reference_par_chimie(chimie_active)

    # Compensation thermique legere autour de 25 C
    facteur_temp = 1.0 + 0.004 * (25.0 - temp_c)
    facteur_temp = max(0.75, min(1.25, facteur_temp))
    r_corrigee = resistance_mohm * facteur_temp

    # Modele de degradation par resistance interne
    ratio_r = r_ref / r_corrigee
    soh_resistance = 100.0 * (ratio_r ** 0.65)
    soh_resistance = max(0.0, min(100.0, soh_resistance))

    # Si capacite mesuree et capacite nominale sont fournies, fusion ponderee
    if (
        capacite_ah is not None
        and capacite_nominale_ah is not None
        and capacite_ah > 0
        and capacite_nominale_ah > 0
    ):
        soh_capacite = 100.0 * (capacite_ah / capacite_nominale_ah)
        soh_capacite = max(0.0, min(100.0, soh_capacite))
        soh_final = 0.6 * soh_capacite + 0.4 * soh_resistance
    else:
        soh_final = soh_resistance

    return round(max(0.0, min(100.0, soh_final)), 1)


def estimer_rul(
    soh_pct,
    chimie="Indeterminee",
    temp_c=25.0,
    cycles=None,
    courant_a=None,
    seuil_fin_vie_pct=60.0,
):
    """
    Estime la duree de vie restante (RUL) en cycles et en mois estimes
    au-dessus d'un seuil de fin de vie (par defaut 60% de SoH).
    Retourne (rul_cycles, rul_mois_estimes).
    """
    if soh_pct <= seuil_fin_vie_pct:
        return 0, 0.0

    cycles_nominaux = {
        "Lithium": 1500.0,
        "Gel": 600.0,
        "AGM / Plomb": 500.0,
        "Indeterminee": 700.0,
    }.get(chimie, 700.0)

    # Marge utile entre le SoH actuel et le seuil de fin de vie (sur une plage utile de 40 pts : 100% -> 60%)
    marge_utile = (soh_pct - seuil_fin_vie_pct) / max(1.0, (100.0 - seuil_fin_vie_pct))
    marge_utile = max(0.0, min(1.0, marge_utile))

    # Penalite thermique au-dela de 25 C
    facteur_thermique = 1.0
    if temp_c > 25.0:
        facteur_thermique = max(0.45, 1.0 - 0.015 * (temp_c - 25.0))

    # Penalite optionnelle si courant eleve (en valeur absolue)
    facteur_courant = 1.0
    if courant_a is not None:
        i_abs = abs(courant_a)
        if i_abs > 10.0:
            facteur_courant = max(0.65, 1.0 - 0.01 * (i_abs - 10.0))

    rul_estime_cycles = cycles_nominaux * marge_utile * facteur_thermique * facteur_courant

    # Ajustement si un compteur de cycles est fourni et depasse la part deja consommee
    if cycles is not None and cycles >= 0:
        cycles_consommes_theoriques = cycles_nominaux * (1.0 - marge_utile)
        if cycles > cycles_consommes_theoriques:
            depassement = cycles - cycles_consommes_theoriques
            rul_estime_cycles = max(0.0, rul_estime_cycles - 0.5 * depassement)

    rul_cycles = int(round(max(0.0, rul_estime_cycles)))
    # Hypothese conservative d'environ 20 cycles complets / equivalents par mois
    rul_mois = round(rul_cycles / 20.0, 1)
    return rul_cycles, rul_mois


def evaluer_batterie(
    tension_v,
    resistance_mohm,
    r_neuve_mohm=None,
    temp_c=25.0,
    battery_id="BAT-001",
    courant_a=None,
    capacite_ah=None,
    capacite_nominale_ah=None,
    cycles=None,
):
    """
    Produit le diagnostic complet pour l'interface et l'export.
    """
    chimie, confiance, remarque = detecter_chimie(tension_v, resistance_mohm, temp_c)
    soh = estimer_soh(
        tension_v,
        resistance_mohm,
        r_neuve_mohm=r_neuve_mohm,
        temp_c=temp_c,
        capacite_ah=capacite_ah,
        capacite_nominale_ah=capacite_nominale_ah,
        chimie=chimie,
    )

    if tension_v <= 0 or resistance_mohm <= 0:
        etat = "Invalide"
        alerte = "Mesure hors plage"
        action = "Verifier capteurs et connexions"
        recuperable = "Non"
        motif_recuperation = "Donnees invalides"
        rul_cycles, rul_mois = 0, 0.0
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
        rul_cycles, rul_mois = estimer_rul(soh, chimie=chimie, temp_c=temp_c, cycles=cycles, courant_a=courant_a)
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
            motif_recuperation = "Desulfatation / charge possible" if tension_v >= 10.5 else "Batterie trop faible ou cellule HS"
        rul_cycles, rul_mois = estimer_rul(soh, chimie=chimie, temp_c=temp_c, cycles=cycles, courant_a=courant_a)

    if courant_a is not None and abs(courant_a) > 30.0 and etat != "Invalide":
        remarque = f"{remarque} | Courant eleve ({courant_a} A)"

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
        "rul_cycles": rul_cycles,
        "rul_mois_estimes": rul_mois,
    }
