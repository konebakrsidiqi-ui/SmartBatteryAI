import unittest

from diagnostic import (
    classifier_etat_soh,
    detecter_anomalies,
    diagnostiquer_batterie,
    preparer_modele_soh,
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


if __name__ == "__main__":
    unittest.main()
