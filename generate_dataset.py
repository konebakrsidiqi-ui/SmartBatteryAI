import csv
import random
from pathlib import Path
from soh_model import evaluer_batterie


def generer_dataset(
    chemin_csv="data/battery_cycles_dataset.csv",
    nb_batteries=60,
    points_par_batterie=15,
    seed=42,
):
    """
    Genere un jeu de donnees synthétique de suivi de cycles et de vieillissement
    compatible avec les fonctions de soh_model.py.
    """
    rng = random.Random(seed)
    fichier = Path(chemin_csv)
    fichier.parent.mkdir(parents=True, exist_ok=True)

    profils = [
        ("Lithium", 13.3, 6.0, 50.0, 1500),
        ("Gel", 12.6, 8.5, 100.0, 600),
        ("AGM / Plomb", 12.5, 5.5, 70.0, 500),
    ]

    champs = [
        "battery_id",
        "chimie_cible",
        "cycle",
        "tension_v",
        "resistance_mohm",
        "temp_c",
        "courant_a",
        "capacite_ah",
        "capacite_nominale_ah",
        "soh_pct",
        "etat",
        "rul_cycles",
        "rul_mois_estimes",
    ]

    lignes = []
    for b_idx in range(1, nb_batteries + 1):
        chimie_cible, v_init, r_init, cap_nom, cycles_max = profils[b_idx % len(profils)]
        bat_id = f"BAT-{b_idx:03d}"
        temp_base = rng.uniform(24.0, 39.0)
        courant_base = rng.uniform(3.0, 22.0)
        facteur_usure = rng.uniform(0.8, 1.35)

        for p_idx in range(points_par_batterie):
            progression = p_idx / max(1, points_par_batterie - 1)
            cycle = int(round(progression * cycles_max * rng.uniform(0.7, 1.15)))
            temp_c = round(temp_base + rng.uniform(-2.5, 3.5), 1)
            courant_a = round(courant_base * rng.uniform(0.75, 1.25), 2)

            degradation = min(0.55, (cycle / max(1, cycles_max)) * 0.42 * facteur_usure)
            tension_v = round(v_init - degradation * 1.4 + rng.uniform(-0.08, 0.08), 2)
            resistance_mohm = round(r_init * (1.0 + degradation * 2.2) + rng.uniform(-0.3, 0.4), 2)
            capacite_ah = round(cap_nom * max(0.45, 1.0 - degradation), 2)

            diag = evaluer_batterie(
                tension_v=tension_v,
                resistance_mohm=resistance_mohm,
                r_neuve_mohm=r_init,
                temp_c=temp_c,
                battery_id=bat_id,
                courant_a=courant_a,
                capacite_ah=capacite_ah,
                capacite_nominale_ah=cap_nom,
                cycles=cycle,
            )

            lignes.append(
                {
                    "battery_id": bat_id,
                    "chimie_cible": chimie_cible,
                    "cycle": cycle,
                    "tension_v": tension_v,
                    "resistance_mohm": resistance_mohm,
                    "temp_c": temp_c,
                    "courant_a": courant_a,
                    "capacite_ah": capacite_ah,
                    "capacite_nominale_ah": cap_nom,
                    "soh_pct": diag["soh_pct"],
                    "etat": diag["etat"],
                    "rul_cycles": diag["rul_cycles"],
                    "rul_mois_estimes": diag["rul_mois_estimes"],
                }
            )

    with open(fichier, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=champs)
        writer.writeheader()
        writer.writerows(lignes)

    return str(fichier), len(lignes)


if __name__ == "__main__":
    chemin, total = generer_dataset()
    print(f"Dataset genere : {chemin} ({total} lignes)")
