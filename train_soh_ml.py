import csv
import math
import random
from pathlib import Path
from soh_model import estimer_soh


def charger_donnees_soh(chemin_csv="data/battery_cycles_dataset.csv"):
    chemin = Path(chemin_csv)
    if not chemin.exists():
        raise FileNotFoundError(f"Fichier introuvable : {chemin}")

    chimies = ["Lithium", "Gel", "AGM / Plomb"]
    X_brut = []
    y = []

    with open(chemin, "r", encoding="utf-8") as f:
        lecteur = csv.DictReader(f)
        for ligne in lecteur:
            chimie = ligne.get("chimie_cible", "")
            one_hot = [1.0 if chimie == c else 0.0 for c in chimies]

            cycle = float(ligne["cycle"])
            tension_v = float(ligne["tension_v"])
            resistance_mohm = float(ligne["resistance_mohm"])
            temp_c = float(ligne["temp_c"])
            courant_a = float(ligne["courant_a"])
            capacite_ah = float(ligne["capacite_ah"])
            cap_nom = float(ligne["capacite_nominale_ah"])

            ratio_cap = capacite_ah / cap_nom if cap_nom > 0 else 1.0
            stress_temp = max(0.0, temp_c - 25.0)
            stress_courant = max(0.0, abs(courant_a) - 10.0)

            features = [
                cycle,
                tension_v,
                resistance_mohm,
                temp_c,
                courant_a,
                capacite_ah,
                ratio_cap,
                stress_temp,
                stress_courant,
            ]
            X_brut.append(one_hot + features)
            y.append(float(ligne["soh_pct"]))

    return X_brut, y


def separer_train_test(X, y, ratio_test=0.2, seed=42):
    rng = random.Random(seed)
    indices = list(range(len(X)))
    rng.shuffle(indices)

    taille_test = max(1, int(len(indices) * ratio_test))
    idx_test = set(indices[:taille_test])

    X_train, y_train, X_test, y_test = [], [], [], []
    for i in indices:
        if i in idx_test:
            X_test.append(X[i])
            y_test.append(y[i])
        else:
            X_train.append(X[i])
            y_train.append(y[i])

    return X_train, y_train, X_test, y_test


def calculer_stats_standardisation(X_train, nb_one_hot=3):
    nb_cols = len(X_train[0])
    moyennes = [0.0] * nb_cols
    ecarts = [1.0] * nb_cols

    for col in range(nb_one_hot, nb_cols):
        vals = [ligne[col] for ligne in X_train]
        moy = sum(vals) / len(vals)
        var = sum((v - moy) ** 2 for v in vals) / len(vals)
        ecart = math.sqrt(var) if var > 1e-12 else 1.0
        moyennes[col] = moy
        ecarts[col] = ecart

    return moyennes, ecarts


def standardiser_features(X_train, X_test, moyennes, ecarts, nb_one_hot=3):
    nb_cols = len(X_train[0])

    def transformer(matrice):
        sortie = []
        for ligne in matrice:
            nouvelle = list(ligne)
            for col in range(nb_one_hot, nb_cols):
                nouvelle[col] = (ligne[col] - moyennes[col]) / ecarts[col]
            sortie.append(nouvelle)
        return sortie

    return transformer(X_train), transformer(X_test)


def predire_ligne(x, poids, biais):
    return sum(w * v for w, v in zip(poids, x)) + biais


def entrainer_ridge_sgd(X, y, lr=0.05, epochs=800, l2=0.01):
    nb_ex = len(X)
    nb_feat = len(X[0])
    poids = [0.0] * nb_feat
    biais = sum(y) / nb_ex

    for _ in range(epochs):
        grad_w = [0.0] * nb_feat
        grad_b = 0.0

        for x, cible in zip(X, y):
            err = predire_ligne(x, poids, biais) - cible
            grad_b += err
            for j in range(nb_feat):
                grad_w[j] += err * x[j]

        biais -= lr * (2.0 / nb_ex) * grad_b
        for j in range(nb_feat):
            reg = 2.0 * l2 * poids[j]
            poids[j] -= lr * ((2.0 / nb_ex) * grad_w[j] + reg)

    return poids, biais


def borner_soh(val):
    return max(0.0, min(100.0, val))


def mae(y_vrai, y_pred):
    return sum(abs(a - b) for a, b in zip(y_vrai, y_pred)) / len(y_vrai)


def rmse(y_vrai, y_pred):
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(y_vrai, y_pred)) / len(y_vrai))


def predire_soh_mesure(
    poids,
    biais,
    moyennes,
    ecarts,
    chimie,
    cycle,
    tension_v,
    resistance_mohm,
    temp_c,
    courant_a,
    capacite_ah,
    capacite_nominale_ah,
    nb_one_hot=3,
):
    chimies = ["Lithium", "Gel", "AGM / Plomb"]
    one_hot = [1.0 if chimie == c else 0.0 for c in chimies]
    ratio_cap = capacite_ah / capacite_nominale_ah if capacite_nominale_ah > 0 else 1.0
    stress_temp = max(0.0, temp_c - 25.0)
    stress_courant = max(0.0, abs(courant_a) - 10.0)

    x = one_hot + [
        float(cycle),
        float(tension_v),
        float(resistance_mohm),
        float(temp_c),
        float(courant_a),
        float(capacite_ah),
        ratio_cap,
        stress_temp,
        stress_courant,
    ]
    for col in range(nb_one_hot, len(x)):
        x[col] = (x[col] - moyennes[col]) / ecarts[col]

    return borner_soh(predire_ligne(x, poids, biais))


def main():
    X_brut, y = charger_donnees_soh()
    X_train_b, y_train, X_test_b, y_test = separer_train_test(X_brut, y)
    moyennes, ecarts = calculer_stats_standardisation(X_train_b)
    X_train, X_test = standardiser_features(X_train_b, X_test_b, moyennes, ecarts)

    poids, biais = entrainer_ridge_sgd(X_train, y_train)
    preds_test = [borner_soh(predire_ligne(x, poids, biais)) for x in X_test]

    print(f"Echantillons train/test : {len(X_train)} / {len(X_test)}")
    print(f"MAE test (SoH %)      : {mae(y_test, preds_test):.2f}")
    print(f"RMSE test (SoH %)     : {rmse(y_test, preds_test):.2f}")

    cas_test = [
        ("Lithium", 240, 13.1, 7.5, 34.0, 12.0, 42.0, 50.0, 6.0),
        ("Gel", 310, 12.2, 13.0, 38.0, 15.0, 72.0, 100.0, 8.5),
    ]
    print("\nComparaison modele ML vs estimer_soh :")
    for chimie, cyc, v, r, temp, i_a, cap, cap_nom, r_ref in cas_test:
        soh_ml = predire_soh_mesure(
            poids, biais, moyennes, ecarts, chimie, cyc, v, r, temp, i_a, cap, cap_nom
        )
        soh_phys = estimer_soh(
            v,
            r,
            r_neuve_mohm=r_ref,
            temp_c=temp,
            capacite_ah=cap,
            capacite_nominale_ah=cap_nom,
            chimie=chimie,
        )
        print(f"  {chimie:11s} | ML: {soh_ml:5.1f}% | Physique: {soh_phys:5.1f}%")


if __name__ == "__main__":
    main()
