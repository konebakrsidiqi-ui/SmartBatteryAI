from kivy.app import App
from kivy.core.clipboard import Clipboard
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from soh_model import evaluer_batterie
from telemetry_log import (
    compter_alertes_en_attente,
    enregistrer_diagnostic,
    synchroniser_alertes,
)


class BatterieLayout(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=16, spacing=8, **kwargs)
        self.id_input = TextInput(text="BAT-001", hint_text="ID batterie (ex: BAT-001)", multiline=False)
        self.tension_input = TextInput(hint_text="Tension (V), ex: 12.5", multiline=False)
        self.res_input = TextInput(hint_text="Resistance interne (mOhm), ex: 12.0", multiline=False)
        self.temp_input = TextInput(text="25.0", hint_text="Temperature (C), defaut: 25.0", multiline=False)
        self.url_input = TextInput(
            text="",
            hint_text="URL point distant (optionnel, vide = simulation locale)",
            multiline=False,
        )
        self.resultat_label = Label(text="SmartBatteryAI - Entrez tension et resistance")

        btn_eval = Button(text="Evaluer Batterie")
        btn_eval.bind(on_press=self.calculer)

        btn_sync = Button(text="Envoyer Alertes")
        btn_sync.bind(on_press=self.envoyer_alertes)

        self.add_widget(self.id_input)
        self.add_widget(self.tension_input)
        self.add_widget(self.res_input)
        self.add_widget(self.temp_input)
        self.add_widget(self.url_input)
        self.add_widget(btn_eval)
        self.add_widget(btn_sync)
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

            resume_whatsapp = (
                f"*Diagnostic Batterie : {res['battery_id']}*\n"
                f"- Chimie : {res['chimie']} ({res['confidence_pct']:.0f}%)\n"
                f"- SoH : {res['soh_pct']:.1f}% | Etat : {res['etat']}\n"
                f"- Decision : *{res['recuperable']}*\n"
                f"- Motif : {res['motif_recuperation']}\n"
                f"- Alerte : {res['alerte']} -> {res['action']}\n"
                f"- Journal : {attente} alerte(s) en attente\n"
                f"✅ Copie presse-papiers : OK"
            )
            self.resultat_label.text = resume_whatsapp
            Clipboard.copy(resume_whatsapp)
        except ValueError:
            self.resultat_label.text = "Erreur : verifiez les valeurs numeriques (tension, resistance, temp)."

    def envoyer_alertes(self, _instance):
        url = self.url_input.text.strip()
        _, restant, msg = synchroniser_alertes(endpoint_url=url)
        self.resultat_label.text = f"{msg}\nAlertes restantes en attente : {restant}"


class SmartBatteryAI(App):
    def build(self):
        return BatterieLayout()


if __name__ == "__main__":
    SmartBatteryAI().run()
