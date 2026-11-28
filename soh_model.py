import numpy as np
import pandas as pd

def estimer_soh(tension_v, resistance_mohm, r_neuve_mohm=8.0):
    soh_resistance = 100.0 - max(0.0, resistance_mohm - r_neuve_mohm) * 4.0
    penalite_tension = -15.0 if tension_v < 11.8 else 0.0
    return float(np.clip(soh_resistance + penalite_tension, 0.0, 100.0))

if __name__ == "__main__":
    df = pd.DataFrame([
        {"tension_v": 12.6, "resistance_mohm": 8.0},
        {"tension_v": 12.1, "resistance_mohm": 13.0},
        {"tension_v": 11.5, "resistance_mohm": 20.0},
    ])
    df["soh_pct"] = df.apply(lambda r: estimer_soh(r["tension_v"], r["resistance_mohm"]), axis=1)
    print(df.to_string(index=False))
