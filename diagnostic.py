import sys

from soh_model import estimer_rul, estimer_soh
from train_soh_ml import (
    calculer_stats_standardisation,
    charger_donnees_soh,
    entrainer_ridge_sgd,
    predire_soh_mesure,
    separer_train_test,
    standardiser_features,
)


def extraire_valeur_numerique(resultat):
    if isinstance(resultat, (tuple, list)):
        return float(resultat[0])
    return float(resultat)


def preparer_modele_soh(chemin_csv="data/battery_cycles_dataset.csv"):
    X_brut, y = charger_donnees_soh(chemin_csv)
    X_train_b, y_train, _, _ = separer_train_test(X_brut, y)
    moyennes, ecarts = calculer_stats_standardisation(X_train_b)
    X_train, _ = standardiser_features(X_train_b, X_train_b, moyennes, ecarts)
    poids, biais = entrainer_ridge_sgd(X_train, y_train)
    return {
        "poids": poids,
        "biais": biais,
        "moyennes": moyennes,
        "ecarts": ecarts,
    }


def classifier_etat_soh(soh_pct):
    if soh_pct >= 85.0:
        return "Bon"
    if soh_pct >= 70.0:
        return "A surveiller"
    if soh_pct >= 50.0:
        return "Degrade"
    return "Critique"


def detecter_anomalies(
    resistance_mohm,
    r_neuve_mohm,
    temp_c,
    courant_a,
    capacite_ah,
    capacite_nominale_ah,
):
    alertes = []

    if temp_c > 45.0:
        alertes.append(f"Temperature elevee ({temp_c:.1f} C > 45.0 C)")
    elif temp_c > 35.0:
        alertes.append(f"Echauffement modere ({temp_c:.1f} C > 35.0 C)")

    if abs(courant_a) > 20.0:
        alertes.append(f"Fort courant ({abs(courant_a):.1f} A > 20.0 A)")

    if r_neuve_mohm > 0 and resistance_mohm > 2.0 * r_neuve_mohm:
        alertes.append(
            f"Resistance interne elevee ({resistance_mohm:.1f} mOhm vs {r_neuve_mohm:.1f} mOhm neuf)"
        )

    if capacite_nominale_ah > 0:
        ratio = capacite_ah / capacite_nominale_ah
        if ratio < 0.60:
            alertes.append(f"Perte de capacite importante ({ratio * 100:.1f}% du nominal)")

    return alertes


def recommander_action(etat, alertes, rul_cycles):
    rul_val = extraire_valeur_numerique(rul_cycles)
    if etat == "Critique" or rul_val < 30.0:
        return "Remplacer ou isoler la batterie ; verifier l'etat des cellules/elements."
    if alertes:
        return "Reduire la charge thermique/courant et verifier la connectique ou l'equilibrage."
    if etat == "Degrade":
        return "Limiter la profondeur de decharge et planifier un controle periodique."
    if etat == "A surveiller":
        return "Poursuivre l'exploitation en surveillant la temperature et la capacite."
    return "Fonctionnement normal ; maintenir les bonnes pratiques de charge."


def diagnostiquer_batterie(
    chimie,
    cycle,
    tension_v,
    resistance_mohm,
    temp_c,
    courant_a,
    capacite_ah,
    capacite_nominale_ah,
    r_neuve_mohm,
    modele_soh=None,
):
    soh_phys_brut = estimer_soh(
        tension_v,
        resistance_mohm,
        r_neuve_mohm=r_neuve_mohm,
        temp_c=temp_c,
        capacite_ah=capacite_ah,
        capacite_nominale_ah=capacite_nominale_ah,
        chimie=chimie,
    )
    soh_phys = extraire_valeur_numerique(soh_phys_brut)

    soh_ml = None
    ecart_soh = None
    if modele_soh is not None:
        soh_ml_brut = predire_soh_mesure(
            modele_soh["poids"],
            modele_soh["biais"],
            modele_soh["moyennes"],
            modele_soh["ecarts"],
            chimie=chimie,
            cycle=cycle,
            tension_v=tension_v,
            resistance_mohm=resistance_mohm,
            temp_c=temp_c,
            courant_a=courant_a,
            capacite_ah=capacite_ah,
            capacite_nominale_ah=capacite_nominale_ah,
        )
        soh_ml = extraire_valeur_numerique(soh_ml_brut)
        ecart_soh = abs(soh_phys - soh_ml)

    soh_reference = soh_ml if soh_ml is not None else soh_phys
    rul_brut = estimer_rul(
        soh_reference,
        chimie=chimie,
        temp_c=temp_c,
        cycles=cycle,
        courant_a=courant_a,
    )
    rul_cycles = extraire_valeur_numerique(rul_brut)

    etat = classifier_etat_soh(soh_reference)
    alertes = detecter_anomalies(
        resistance_mohm=resistance_mohm,
        r_neuve_mohm=r_neuve_mohm,
        temp_c=temp_c,
        courant_a=courant_a,
        capacite_ah=capacite_ah,
        capacite_nominale_ah=capacite_nominale_ah,
    )
    recommandation = recommander_action(etat, alertes, rul_cycles)

    return {
        "chimie": chimie,
        "cycle": cycle,
        "soh_physique_pct": round(soh_phys, 2),
        "soh_ml_pct": round(soh_ml, 2) if soh_ml is not None else None,
        "ecart_soh_pct": round(ecart_soh, 2) if ecart_soh is not None else None,
        "rul_cycles": round(rul_cycles, 1),
        "etat": etat,
        "alertes": alertes,
        "recommandation": recommandation,
    }


def afficher_rapport(rapport):
    print("=== Diagnostic Batterie ===")
    for cle, val in rapport.items():
        print(f"  {cle}: {val}")
    print()


def saisir_mesures_interactives():
    print("--- Saisie des mesures batterie ---")
    chimie = input("Chimie (Lithium / Gel / AGM / Plomb) [Lithium]: ").strip() or "Lithium"
    cycle = int(input("Nombre de cycles [200]: ").strip() or "200")
    tension_v = float(input("Tension (V) [12.6]: ").strip() or "12.6")
    resistance_mohm = float(input("Resistance interne (mOhm) [10.0]: ").strip() or "10.0")
    temp_c = float(input("Temperature (C) [30.0]: ").strip() or "30.0")
    courant_a = float(input("Courant (A) [10.0]: ").strip() or "10.0")
    capacite_ah = float(input("Capacite mesuree (Ah) [40.0]: ").strip() or "40.0")
    capacite_nominale_ah = float(input("Capacite nominale (Ah) [50.0]: ").strip() or "50.0")
    r_neuve_mohm = float(input("Resistance neuve reference (mOhm) [6.0]: ").strip() or "6.0")
    return (
        chimie,
        cycle,
        tension_v,
        resistance_mohm,
        temp_c,
        courant_a,
        capacite_ah,
        capacite_nominale_ah,
        r_neuve_mohm,
    )


def main():
    modele_soh = preparer_modele_soh()

    if "--interactif" in sys.argv:
        mesures = saisir_mesures_interactives()
        chimie, cyc, v, r, temp, i_a, cap, cap_nom, r_ref = mesures
        rapport = diagnostiquer_batterie(
            chimie=chimie,
            cycle=cyc,
            tension_v=v,
            resistance_mohm=r,
            temp_c=temp,
            courant_a=i_a,
            capacite_ah=cap,
            capacite_nominale_ah=cap_nom,
            r_neuve_mohm=r_ref,
            modele_soh=modele_soh,
        )
        afficher_rapport(rapport)
        return

    cas = [
        ("Lithium", 240, 13.1, 7.5, 34.0, 12.0, 42.0, 50.0, 6.0),
        ("Gel", 480, 11.8, 19.5, 42.0, 22.0, 56.0, 100.0, 8.5),
    ]

    for chimie, cyc, v, r, temp, i_a, cap, cap_nom, r_ref in cas:
        rapport = diagnostiquer_batterie(
            chimie=chimie,
            cycle=cyc,
            tension_v=v,
            resistance_mohm=r,
            temp_c=temp,
            courant_a=i_a,
            capacite_ah=cap,
            capacite_nominale_ah=cap_nom,
            r_neuve_mohm=r_ref,
            modele_soh=modele_soh,
        )
        afficher_rapport(rapport)


if __name__ == "__main__":
    main()
