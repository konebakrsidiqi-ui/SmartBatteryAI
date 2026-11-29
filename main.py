from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from soh_model import estimer_soh


def diagnostic_soh(soh):
    if soh >= 85.0:
        return "Bon etat"
    if soh >= 60.0:
        return "A surveiller"
    return "Faible / A verifier"


class BatterieLayout(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=16, spacing=10, **kwargs)
        self.tension_input = TextInput(hint_text="Tension (V), ex: 12.2", multiline=False)
        self.res_input = TextInput(hint_text="Resistance interne (mOhm), ex: 12.5", multiline=False)
        self.resultat_label = Label(text="SmartBatteryAI - Entrez tension et resistance")
        btn = Button(text="Calculer SoH")
        btn.bind(on_press=self.calculer)

        self.add_widget(self.tension_input)
        self.add_widget(self.res_input)
        self.add_widget(btn)
        self.add_widget(self.resultat_label)

    def calculer(self, _instance):
        try:
            v = float(self.tension_input.text.strip())
            r = float(self.res_input.text.strip())
            soh = estimer_soh(v, r)
            etat = diagnostic_soh(soh)
            self.resultat_label.text = f"SoH estime : {soh:.1f} % ({etat})"
        except ValueError:
            self.resultat_label.text = "Erreur : saisissez deux nombres valides."


class SmartBatteryAI(App):
    def build(self):
        return BatterieLayout()


if __name__ == "__main__":
    SmartBatteryAI().run()
