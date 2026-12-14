from kivy.app import App
from kivy.graphics import Color, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

from diagnostic import diagnostiquer_batterie, preparer_modele_soh


COULEURS_ETAT = {
    "Bon": (0.13, 0.55, 0.24, 1),
    "A surveiller": (0.85, 0.50, 0.05, 1),
    "Degrade": (0.80, 0.22, 0.12, 1),
    "Critique": (0.65, 0.06, 0.06, 1),
}


class BadgeEtat(Label):
    def __init__(self, **kwargs):
        super().__init__(
            text="Etat : En attente",
            size_hint_y=None,
            height=42,
            bold=True,
            color=(1, 1, 1, 1),
            **kwargs,
        )
        with self.canvas.before:
            self._bg_color = Color(0.28, 0.30, 0.35, 1)
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)

        self.bind(pos=self._maj_rect, size=self._maj_rect)

    def _maj_rect(self, *_args):
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size

    def definir_etat(self, etat):
        self.text = f"Etat : {etat}"
        self._bg_color.rgba = COULEURS_ETAT.get(etat, (0.28, 0.30, 0.35, 1))


class SmartBatteryLayout(BoxLayout):
    def __init__(self, modele_soh, **kwargs):
        super().__init__(orientation="vertical", padding=12, spacing=10, **kwargs)
        self.modele_soh = modele_soh

        self.add_widget(
            Label(
                text="SmartBatteryAI — Diagnostic Batterie",
                size_hint_y=None,
                height=40,
                bold=True,
            )
        )

        grille = GridLayout(cols=2, spacing=8, size_hint_y=None)
        grille.bind(minimum_height=grille.setter("height"))

        champs_defaut = [
            ("chimie", "Chimie", "Lithium"),
            ("cycle", "Cycles", "200"),
            ("tension_v", "Tension (V)", "12.6"),
            ("resistance_mohm", "R interne (mOhm)", "10.0"),
            ("temp_c", "Temperature (C)", "30.0"),
            ("courant_a", "Courant (A)", "10.0"),
            ("capacite_ah", "Capacite (Ah)", "40.0"),
            ("capacite_nominale_ah", "Cap. nominale (Ah)", "50.0"),
            ("r_neuve_mohm", "R neuve (mOhm)", "6.0"),
        ]

        self.inputs = {}
        for cle, libelle, val_defaut in champs_defaut:
            grille.add_widget(Label(text=libelle, size_hint_y=None, height=36))
            saisie = TextInput(
                text=val_defaut,
                multiline=False,
                size_hint_y=None,
                height=36,
            )
            self.inputs[cle] = saisie
            grille.add_widget(saisie)

        scroll_champs = ScrollView(size_hint=(1, 0.52))
        scroll_champs.add_widget(grille)
        self.add_widget(scroll_champs)

        bouton = Button(
            text="Diagnostiquer",
            size_hint_y=None,
            height=44,
        )
        bouton.bind(on_press=self.lancer_diagnostic)
        self.add_widget(bouton)

        self.badge_etat = BadgeEtat()
        self.add_widget(self.badge_etat)

        self.resultat_label = Label(
            text="Resultat : renseigne les mesures puis appuie sur Diagnostiquer.",
            size_hint_y=None,
            halign="left",
            valign="top",
        )
        self.resultat_label.bind(
            size=lambda inst, val: setattr(inst, "text_size", (val[0], None)),
            texture_size=lambda inst, val: setattr(inst, "height", max(80, val[1] + 16)),
        )

        scroll_res = ScrollView(size_hint=(1, 0.30))
        scroll_res.add_widget(self.resultat_label)
        self.add_widget(scroll_res)

    def _lire_float(self, cle, defaut):
        texte = self.inputs[cle].text.strip().replace(",", ".")
        if not texte:
            return float(defaut)
        return float(texte)

    def lancer_diagnostic(self, _instance):
        try:
            chimie = self.inputs["chimie"].text.strip() or "Lithium"
            cycle = int(self._lire_float("cycle", 200))
            tension_v = self._lire_float("tension_v", 12.6)
            resistance_mohm = self._lire_float("resistance_mohm", 10.0)
            temp_c = self._lire_float("temp_c", 30.0)
            courant_a = self._lire_float("courant_a", 10.0)
            capacite_ah = self._lire_float("capacite_ah", 40.0)
            capacite_nominale_ah = self._lire_float("capacite_nominale_ah", 50.0)
            r_neuve_mohm = self._lire_float("r_neuve_mohm", 6.0)

            rapport = diagnostiquer_batterie(
                chimie=chimie,
                cycle=cycle,
                tension_v=tension_v,
                resistance_mohm=resistance_mohm,
                temp_c=temp_c,
                courant_a=courant_a,
                capacite_ah=capacite_ah,
                capacite_nominale_ah=capacite_nominale_ah,
                r_neuve_mohm=r_neuve_mohm,
                modele_soh=self.modele_soh,
            )

            self.badge_etat.definir_etat(rapport["etat"])
            alertes_str = ", ".join(rapport["alertes"]) if rapport["alertes"] else "Aucune"
            self.resultat_label.text = (
                f"RUL : {rapport['rul_cycles']} cycles\n"
                f"SoH Physique : {rapport['soh_physique_pct']}% | "
                f"SoH ML : {rapport['soh_ml_pct']}% "
                f"(ecart : {rapport['ecart_soh_pct']}%)\n"
                f"Alertes : {alertes_str}\n"
                f"Recommandation : {rapport['recommandation']}"
            )
        except ValueError:
            self.badge_etat.definir_etat("Erreur")
            self.resultat_label.text = (
                "Erreur : verifie que les valeurs numeriques sont valides."
            )


class SmartBatteryApp(App):
    def build(self):
        modele_soh = preparer_modele_soh()
        return SmartBatteryLayout(modele_soh=modele_soh)


if __name__ == "__main__":
    SmartBatteryApp().run()
