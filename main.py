from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from soh_model import evaluer_batterie
from telemetry_log import compter_alertes_en_attente, enregistrer_diagnostic


class BatterieLayout(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=16, spacing=10, **kwargs)
        self.id_input = TextInput(text="BAT-001", hint_text="ID batterie (ex: BAT-001)", multiline=False)
        self.tension_input = TextInput(hint_text="Tension (V), ex: 12.5", multiline=False)
        self.res_input = TextInput(hint_text="Resistance interne (mOhm), ex: 12.0", multiline=False)
        self.temp_input = TextInput(text="25.0", hint_text="Temperature (C), defaut: 25.0", multiline=False)
        self.resultat_label = Label(text="SmartBatteryAI - Entrez tension et resistance")

        btn = Button(text="Evaluer Batterie")
        btn.bind(on_press=self.calculer)

        self.add_widget(self.id_input)
        self.add_widget(self.tension_input)
        self.add_widget(self.res_input)
        self.add_widget(self.temp_input)
        self.add_widget(btn)
        self.add_widget(self.resultat_label)

    def calculer(self, _instance):
        try:
            bat_id = self.id_input.text.strip() or "BAT-001"
            v = float(self.tension_input.text.strip())
            r = float(self.res_input.text.strip())
            temp_txt = self.temp_input.text.strip()
            temp_c = float(temp_txt) if temp_txt else 25.0

            res = evaluer_batterie(v, r, temp_c=temp_c, battery_id=bat_id)
            enregistrer_diagnostic(res)
            attente = compter_alertes_en_attente()

            self.resultat_label.text = (
                f"[{res['battery_id']}] Chimie : {res['chimie']} ({res['confiance_pct']:.0f}%)\n"
                f"SoH : {res['soh_pct']:.1f}% | Etat : {res['etat']}\n"
                f"Alerte : {res['alerte']} -> {res['action']}\n"
                f"Journal local : enregistre ({attente} alerte(s) en attente d'envoi)"
            )
        except ValueError:
            self.resultat_label.text = "Erreur : verifiez les valeurs numeriques (tension, resistance, temp)."


class SmartBatteryAI(App):
    def build(self):
        return BatterieLayout()


if __name__ == "__main__":
    SmartBatteryAI().run()
