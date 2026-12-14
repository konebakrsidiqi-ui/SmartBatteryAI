import os
import tempfile
import unittest

from diagnostic import (
    charger_cas_csv,
    classifier_etat_soh,
    detecter_anomalies,
    diagnostiquer_batterie,
    preparer_modele_soh,
    recommander_action,
)


class TestDiagnosticBatterie(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modele_soh = preparer_modele_soh()

    def test_classification_etat_soh(self):
        self.assertEqual(classifier_etat_soh(92.0), "Bon")
        self.assertEqual(classifier_etat_soh(78.0), "A surveiller")
        self.assertEqual(classifier_etat_soh(58.0), "Degrade")
        self.assertEqual(classifier_etat_soh(35.0), "Critique")

    def test_batterie_saine_sans_anomalie(self):
        rapport = diagnostiquer_batterie(
            chimie="Lithium",
            cycle=120,
            tension_v=13.2,
            resistance_mohm=6.5,
            temp_c=27.0,
            courant_a=8.0,
            capacite_ah=46.0,
            capacite_nominale_ah=50.0,
            r_neuve_mohm=6.0,
            modele_soh=self.modele_soh,
        )
        self.assertEqual(rapport["etat"], "Bon")
        self.assertEqual(rapport["alertes"], [])
        self.assertGreater(rapport["rul_cycles"], 0.0)

    def test_batterie_degradee_avec_alertes(self):
        alertes = detecter_anomalies(
            resistance_mohm=21.0,
            r_neuve_mohm=8.0,
            temp_c=46.0,
            courant_a=25.0,
            capacite_ah=50.0,
            capacite_nominale_ah=100.0,
        )
        self.assertEqual(len(alertes), 4)

        rapport = diagnostiquer_batterie(
            chimie="Gel",
            cycle=520,
            tension_v=11.6,
            resistance_mohm=21.0,
            temp_c=46.0,
            courant_a=25.0,
            capacite_ah=50.0,
            capacite_nominale_ah=100.0,
            r_neuve_mohm=8.0,
            modele_soh=self.modele_soh,
        )
        self.assertIn(rapport["etat"], {"Degrade", "Critique"})
        self.assertGreater(len(rapport["alertes"]), 0)

    def test_recommandations_selon_etat_et_alertes(self):
        self.assertIn("Remplacer", recommander_action("Critique", [], 200.0))
        self.assertIn("Remplacer", recommander_action("Bon", [], 15.0))
        self.assertIn(
            "Reduire la charge",
            recommander_action("Bon", ["Echauffement modere"], 500.0),
        )
        self.assertIn("Fonctionnement normal", recommander_action("Bon", [], 800.0))

    def test_charger_cas_csv(self):
        contenu_csv = (
            "chimie,cycle,tension_v,resistance_mohm,temp_c,courant_a,"
            "capacite_ah,capacite_nominale_ah,r_neuve_mohm\n"
            "Lithium,150,13.2,6.5,28.0,10.0,45.5,50.0,6.0\n"
            "Gel,300,12.1,15.0,36.0,14.0,72.0,100.0,8.5\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            chemin = os.path.join(tmpdir, "mesures_test.csv")
            with open(chemin, "w", encoding="utf-8", newline="") as f:
                f.write(contenu_csv)

            cas = charger_cas_csv(chemin)
            self.assertEqual(len(cas), 2)
            self.assertEqual(cas[0][0], "Lithium")
            self.assertEqual(cas[0][1], 150)
            self.assertAlmostEqual(cas[0][2], 13.2)
            self.assertEqual(cas[1][0], "Gel")


if __name__ == "__main__":
    unittest.main()
