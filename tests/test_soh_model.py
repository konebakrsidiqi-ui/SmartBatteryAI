import unittest
from soh_model import detecter_chimie, estimer_rul, estimer_soh, evaluer_batterie


class TestSohModel(unittest.TestCase):
    def test_valeurs_invalides(self):
        chimie, conf, _ = detecter_chimie(0.0, 5.0)
        self.assertEqual(chimie, "Invalide")
        self.assertEqual(conf, 0.0)
        self.assertEqual(estimer_soh(-1.0, 6.0), 0.0)

        diag = evaluer_batterie(0.0, 5.0, battery_id="BAT-INV")
        self.assertEqual(diag["etat"], "Invalide")
        self.assertEqual(diag["rul_cycles"], 0)
        self.assertEqual(diag["rul_mois_estimes"], 0.0)

    def test_appel_retrocompatible(self):
        diag = evaluer_batterie(12.6, 8.0)
        for cle in (
            "battery_id",
            "chimie",
            "confidence_pct",
            "soh_pct",
            "etat",
            "alerte",
            "action",
            "recuperable",
            "motif_recuperation",
            "remarque",
            "rul_cycles",
            "rul_mois_estimes",
        ):
            self.assertIn(cle, diag)
        self.assertEqual(diag["battery_id"], "BAT-001")
        self.assertEqual(diag["chimie"], "AGM / Plomb")
        self.assertGreater(diag["rul_cycles"], 0)

    def test_capacite_et_cycles_lithium(self):
        diag = evaluer_batterie(
            13.2,
            7.0,
            capacite_ah=45.0,
            capacite_nominale_ah=50.0,
            cycles=120,
            courant_a=8.0,
            temp_c=28.0,
            battery_id="LFP-01",
        )
        self.assertEqual(diag["chimie"], "Lithium")
        self.assertEqual(diag["etat"], "Bon")
        self.assertGreater(diag["soh_pct"], 85.0)
        self.assertGreater(diag["rul_cycles"], 500)
        self.assertAlmostEqual(diag["rul_mois_estimes"], round(diag["rul_cycles"] / 20.0, 1), places=1)

    def test_penalite_thermique_et_courant(self):
        rul_frais, _ = estimer_rul(85.0, chimie="Lithium", temp_c=25.0, courant_a=5.0)
        rul_chaud_fort, _ = estimer_rul(85.0, chimie="Lithium", temp_c=42.0, courant_a=25.0)
        self.assertGreater(rul_frais, rul_chaud_fort)

    def test_seuil_fin_de_vie_rul_nul(self):
        rul_cycles, rul_mois = estimer_rul(55.0, chimie="Gel", temp_c=25.0)
        self.assertEqual(rul_cycles, 0)
        self.assertEqual(rul_mois, 0.0)


if __name__ == "__main__":
    unittest.main()
