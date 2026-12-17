from soh_model import diagnostiquer_batterie


cas = [
    ("1. Batterie neuve (R_int < R0)", dict(r_int_mohm=4.5, temperature_c=25.0, chimie="lithium", capacite_ah=100.0)),
    ("2. Gel 50 Ah", dict(r_int_mohm=15.0, temperature_c=25.0, chimie="gel", capacite_ah=50.0)),
    ("3. R0 propre forcé", dict(r_int_mohm=12.0, temperature_c=25.0, chimie="agm", capacite_ah=100.0, r0_propre_mohm=9.0)),
    ("4. Température chaude 40°C", dict(r_int_mohm=9.5, temperature_c=40.0, chimie="lithium", capacite_ah=100.0)),
    ("5. Détection auto chimie", dict(r_int_mohm=9.0, temperature_c=25.0, tension_v=13.4, capacite_ah=100.0)),
]

for nom, params in cas:
    res = diagnostiquer_batterie(**params)
    print(f"\n=== {nom} ===")
    print(
        f"chimie={res['chimie']} | n_est={res['n_est']} | soh_pct={res['soh_pct']}% | "
        f"r0_eff={res['r0_eff_mohm']} ({res['source_r0']}) | delta_r={res['delta_r_mohm']} | "
        f"f_T={res['facteur_t']} | statut={res['statut']}"
    )
