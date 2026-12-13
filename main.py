from kivy.app import App
from kivy.core.clipboard import Clipboard
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput

from soh_model import evaluer_batterie
from telemetry_log import compter_alertes_en_attente, enregistrer_diagnostic, synchroniser_alertes


def _parse_float_fr(texte: str) -> float:
    valeur_nettoyee = texte.strip().replace(",", ".")
    if not valeur_nettoyee:
        raise ValueError("Valeur vide")
    return float(valeur_nettoyee)


class BatterieLayout(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=12, spacing=8, **kwargs)

        self.bat_id_input = TextInput(
            text="BAT-01",
            hint_text="Identifiant batterie",
            multiline=False,
        )
        self.tension_input = TextInput(
            text="12.6",
            hint_text="Tension (V), ex: 12,6 ou 12.6",
            multiline=False,
        )
        self.res_input = TextInput(
            text="20.0",
            hint_text="Resistance interne (mOhm)",
            multiline=False,
        )
        self.temp_input = TextInput(
            text="25.0",
            hint_text="Temperature (°C, defaut 25.0)",
            multiline=False,
        )
        self.url_input = TextInput(
            text="",
            hint_text="URL endpoint (vide = simulation locale)",
            multiline=False,
        )

        self.add_widget(Label(text="SmartBatteryAI - Diagnostic & Telemetrie"))
        self.add_widget(self.bat_id_input)
        self.add_widget(self.tension_input)
        self.add_widget(self.res_input)
        self.add_widget(self.temp_input)
        self.add_widget(self.url_input)

        boutons = BoxLayout(size_hint_y=None, height=44, spacing=8)
        btn_diag = Button(text="Diagnostiquer")
        btn_diag.bind(on_press=self.lancer_diagnostic)
        btn_sync = Button(text="Synchroniser alertes")
        btn_sync.bind(on_press=self.envoyer_alertes)
        boutons.add_widget(btn_diag)
        boutons.add_widget(btn_sync)
        self.add_widget(boutons)

        self.resultat_label = Label(text="Pret pour le diagnostic.")
        self.add_widget(self.resultat_label)

    def lancer_diagnostic(self, _instance):
        try:
            bat_id = self.bat_id_input.text.strip() or "BAT-INCONNU"
            v = _parse_float_fr(self.tension_input.text)
            r = _parse_float_fr(self.res_input.text)

            temp_txt = self.temp_input.text.strip().replace(",", ".")
            temp_c = float(temp_txt) if temp_txt else 25.0

            res = evaluer_batterie(v, r, temp_c=temp_c, battery_id=bat_id)
            enregistrer_diagnostic(res)
            attente = compter_alertes_en_attente()

            resume_whatsapp = (
                f"Diagnostic Batterie : {res['battery_id']}\n"
                f"- Chimie : {res['chimie']} ({res['confidence_pct']:.0f}%)\n"
                f"- SoH : {res['soh_pct']:.1f}% | Etat : {res['etat']}\n"
                f"- Decision : {res['recuperable']}\n"
                f"- Motif : {res['motif_recuperation']}\n"
                f"- Alerte : {res['alerte']} -> {res['action']}\n"
                f"- Journal : {attente} alerte(s) en attente\n"
                f"Copie presse-papiers : OK"
            )
            self.resultat_label.text = resume_whatsapp
            Clipboard.copy(resume_whatsapp)
        except ValueError:
            self.resultat_label.text = (
                "Erreur : verifiez les valeurs numeriques (tension, resistance, temp)."
            )
        except Exception as exc:
            self.resultat_label.text = f"Erreur inattendue lors du diagnostic : {exc}"

    def envoyer_alertes(self, _instance):
        url = self.url_input.text.strip()
        try:
            _, restant, msg = synchroniser_alertes(endpoint_url=url)
            self.resultat_label.text = f"{msg}\nAlertes restantes en attente : {restant}"
        except Exception as exc:
            self.resultat_label.text = f"Erreur lors de la synchronisation : {exc}"


class SmartBatteryAI(App):
    def build(self):
        return BatterieLayout()


if __name__ == "__main__":
    SmartBatteryAI().run()
