from kivy.app import App
from kivy.graphics import Color, Line, Point, Rectangle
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
            height=40,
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


class CourbeSoH(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(
            orientation="vertical",
            size_hint_y=None,
            height=195,
            **kwargs,
        )
        self.titre = Label(
            text="Courbe SoH (%) selon les cycles (historique + projection RUL)",
            size_hint_y=None,
            height=24,
            font_size="12sp",
        )
        self.add_widget(self.titre)

        self.zone_trace = BoxLayout(size_hint=(1, 1))
        self.add_widget(self.zone_trace)

        lbl_soh_100 = Label(text="100%", font_size="10sp", size_hint=(None, None), size=(42, 16))
        self.lbl_soh_70 = Label(
            text="70%",
            font_size="10sp",
            size_hint=(None, None),
            size=(42, 16),
            color=(0.95, 0.65, 0.15, 1),
        )
        self.lbl_soh_0 = Label(text="0%", font_size="10sp", size_hint=(None, None), size=(42, 16))

        self.lbl_cyc_0 = Label(text="0", font_size="10sp", size_hint=(None, None), size=(55, 16))
        self.lbl_cyc_act = Label(
            text="",
            font_size="10sp",
            size_hint=(None, None),
            size=(70, 16),
            color=(0.25, 0.85, 0.50, 1),
        )
        self.lbl_cyc_fin = Label(
            text="",
            font_size="10sp",
            size_hint=(None, None),
            size=(70, 16),
            color=(0.95, 0.65, 0.15, 1),
        )

        for lbl in (
            lbl_soh_100,
            self.lbl_soh_70,
            self.lbl_soh_0,
            self.lbl_cyc_0,
            self.lbl_cyc_act,
            self.lbl_cyc_fin,
        ):
            self.zone_trace.add_widget(lbl)

        self.lbl_soh_100 = lbl_soh_100

        with self.zone_trace.canvas.before:
            Color(0.10, 0.12, 0.15, 1)
            self._fond = Rectangle(pos=self.zone_trace.pos, size=self.zone_trace.size)

            Color(0.38, 0.42, 0.48, 1)
            self._cadre = Line(rectangle=(0, 0, 1, 1), width=1.1)

            Color(0.75, 0.55, 0.15, 0.45)
            self._ligne_seuil_70 = Line(points=[], width=1.0)

            Color(0.55, 0.60, 0.68, 1)
            self._graduations = Line(points=[], width=1.1)

            Color(0.20, 0.85, 0.45, 1)
            self._ligne_actuelle = Line(points=[], width=2.2)

            Color(0.95, 0.65, 0.15, 1)
            self._ligne_future = Line(points=[], width=2.0)

            Color(1.0, 0.90, 0.30, 1)
            self._marqueurs = Point(points=[], pointsize=4.5)

        self.zone_trace.bind(pos=self._redessiner, size=self._redessiner)

    def mettre_a_jour_courbe(self, cycle_actuel, soh_actuel, rul_cycles):
        cycle_actuel = max(0.0, float(cycle_actuel))
        soh_actuel = max(0.0, min(100.0, float(soh_actuel)))
        rul_cycles = max(0.0, float(rul_cycles))

        cycle_fin = max(cycle_actuel + rul_cycles, cycle_actuel + 1.0, 10.0)
        if rul_cycles > 0 and soh_actuel > 70.0:
            soh_fin = 70.0
        else:
            soh_fin = max(0.0, soh_actuel - min(20.0, soh_actuel * 0.25))

        self._donnees = {
            "cycle_actuel": cycle_actuel,
            "soh_actuel": soh_actuel,
            "cycle_fin": cycle_fin,
            "soh_fin": soh_fin,
        }
        self.lbl_cyc_act.text = f"c={int(cycle_actuel)}"
        self.lbl_cyc_fin.text = f"fin={int(cycle_fin)}"
        self.titre.text = (
            f"SoH actuel : {soh_actuel:.1f}% (cycle {int(cycle_actuel)})  |  "
            f"RUL : +{int(rul_cycles)} cycles -> Fin estimee : cycle {int(cycle_fin)}"
        )
        self._redessiner()

    def _redessiner(self, *_args):
        x0, y0 = self.zone_trace.pos
        w, h = self.zone_trace.size
        self._fond.pos = (x0, y0)
        self._fond.size = (w, h)

        marge_gauche = 46
        marge_droite = 16
        marge_bas = 24
        marge_haut = 12

        gx = x0 + marge_gauche
        gy = y0 + marge_bas
        gw = max(20, w - marge_gauche - marge_droite)
        gh = max(20, h - marge_bas - marge_haut)

        self._cadre.rectangle = (gx, gy, gw, gh)

        self.lbl_soh_100.pos = (x0 + 2, gy + gh - 8)
        self.lbl_soh_70.pos = (x0 + 2, gy + 0.70 * gh - 8)
        self.lbl_soh_0.pos = (x0 + 2, gy - 8)

        y70 = gy + 0.70 * gh
        self._ligne_seuil_70.points = [gx, y70, gx + gw, y70]

        ticks = [
            gx - 4, gy, gx, gy,
            gx - 4, y70, gx, y70,
            gx - 4, gy + gh, gx, gy + gh,
            gx, gy - 4, gx, gy,
            gx + gw, gy - 4, gx + gw, gy,
        ]
        self.lbl_cyc_0.pos = (gx - 4, y0 + 2)
        self.lbl_cyc_fin.pos = (gx + gw - 45, y0 + 2)

        if not hasattr(self, "_donnees") or gw <= 20 or gh <= 20:
            self.lbl_cyc_act.text = ""
            self._graduations.points = ticks
            self._ligne_actuelle.points = []
            self._ligne_future.points = []
            self._marqueurs.points = []
            return

        c_act = self._donnees["cycle_actuel"]
        s_act = self._donnees["soh_actuel"]
        c_fin = self._donnees["cycle_fin"]
        s_fin = self._donnees["soh_fin"]

        def vers_ecran(cycle, soh):
            px = gx + (max(0.0, min(1.0, cycle / c_fin))) * gw
            py = gy + (max(0.0, min(100.0, soh)) / 100.0) * gh
            return [px, py]

        p_debut = vers_ecran(0.0, 100.0)
        p_actuel = vers_ecran(c_act, s_act)
        p_fin = vers_ecran(c_fin, s_fin)

        px_act = p_actuel[0]
        ticks += [px_act, gy - 4, px_act, gy]
        self._graduations.points = ticks
        self.lbl_cyc_act.pos = (max(gx + 10, min(gx + gw - 70, px_act - 20)), y0 + 2)

        if c_act > 0:
            self._ligne_actuelle.points = p_debut + p_actuel
        else:
            self._ligne_actuelle.points = [p_debut[0], p_debut[1], p_debut[0] + 4, p_debut[1]]

        self._ligne_future.points = p_actuel + p_fin
        self._marqueurs.points = p_actuel + p_fin


class SmartBatteryLayout(BoxLayout):
    def __init__(self, modele_soh, **kwargs):
        super().__init__(orientation="vertical", padding=10, spacing=8, **kwargs)
        self.modele_soh = modele_soh

        self.add_widget(
            Label(
                text="SmartBatteryAI — Diagnostic & Trajectoire Batterie",
                size_hint_y=None,
                height=36,
                bold=True,
            )
        )

        grille = GridLayout(cols=2, spacing=6, size_hint_y=None)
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
            grille.add_widget(Label(text=libelle, size_hint_y=None, height=34))
            saisie = TextInput(
                text=val_defaut,
                multiline=False,
                size_hint_y=None,
                height=34,
            )
            self.inputs[cle] = saisie
            grille.add_widget(saisie)

        scroll_champs = ScrollView(size_hint=(1, 0.36))
        scroll_champs.add_widget(grille)
        self.add_widget(scroll_champs)

        bouton = Button(
            text="Diagnostiquer",
            size_hint_y=None,
            height=42,
        )
        bouton.bind(on_press=self.lancer_diagnostic)
        self.add_widget(bouton)

        self.badge_etat = BadgeEtat()
        self.add_widget(self.badge_etat)

        self.courbe_soh = CourbeSoH()
        self.add_widget(self.courbe_soh)

        self.resultat_label = Label(
            text="Resultat : renseigne les mesures puis appuie sur Diagnostiquer.",
            size_hint_y=None,
            halign="left",
            valign="top",
        )
        self.resultat_label.bind(
            size=lambda inst, val: setattr(inst, "text_size", (val[0], None)),
            texture_size=lambda inst, val: setattr(inst, "height", max(70, val[1] + 12)),
        )

        scroll_res = ScrollView(size_hint=(1, 0.32))
        scroll_res.add_widget(self.resultat_label)
        btn_export = Button(text="Exporter JSON / CSV", size_hint_y=None, height=42)
        btn_export.bind(on_press=self.exporter_rapport_ui)
        self.add_widget(btn_export)
        self.add_widget(scroll_res)

    def _lire_float(self, cle, defaut):
        texte = self.inputs[cle].text.strip().replace(",", ".")
        if not texte:
            return float(defaut)
        return float(texte)

    def exporter_rapport_ui(self, _instance):
        diag = getattr(self, "dernier_diagnostic", None)
        if not diag:
            self.resultat_label.text = "Lance d'abord un diagnostic avant d'exporter."
            return
        id_bat = "BAT-01"
        if hasattr(self, "inputs") and "id_batterie" in self.inputs:
            id_bat = self.inputs["id_batterie"].text.strip() or "BAT-01"
        msg = action_exporter_rapport(diag, id_bat)
        self.resultat_label.text = msg + "\n\n" + self.resultat_label.text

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
            soh_ref = rapport.get("soh_ml_pct", rapport.get("soh_physique_pct", 80.0))
            self.courbe_soh.mettre_a_jour_courbe(
                cycle_actuel=cycle,
                soh_actuel=soh_ref,
                rul_cycles=rapport.get("rul_cycles", 0),
            )

            alertes_str = ", ".join(rapport["alertes"]) if rapport["alertes"] else "Aucune"
            self.resultat_label.text = (
                f"RUL : {rapport['rul_cycles']} cycles\n"
                f"SoH Physique : {rapport['soh_physique_pct']}% | "
                f"SoH ML : {rapport['soh_ml_pct']}% "
                f"(ecart : {rapport['ecart_soh_pct']}%)\n"
                f"Alertes : {alertes_str}\n"
                f"Recommandation : {rapport['recommandation']}"
            )
            try:
                from telemetry_log import lire_historique_batterie, estimer_jours_restants, formater_recu
                bid = rapport.get("battery_id") or rapport.get("id_batterie") or "BAT-001"
                hist = lire_historique_batterie(str(bid))
                tendance = estimer_jours_restants(hist)
                recu_data = {
                    "battery_id": bid,
                    "timestamp_utc": rapport.get("timestamp_utc", "Maintenant"),
                    "chimie": chimie,
                    "tension_v": tension_v,
                    "resistance_mohm": resistance_mohm,
                    "temp_c": temp_c,
                    "soh_pct": soh_ref,
                    "rul_cycles": rapport.get("rul_cycles", "N/A"),
                    "etat": rapport.get("etat", "N/A"),
                    "alerte": alertes_str,
                }
                self.dernier_diagnostic = {
                    "chimie": chimie,
                    "cycles": cycle,
                    "tension_v": tension_v,
                    "r_int_mohm": resistance_mohm,
                    "temp_c": temp_c,
                    "courant_a": courant_a,
                    "capacite_ah": capacite_ah,
                    "tendance": tendance,
                    "recu": recu_data,
                }
                self.resultat_label.text = formater_recu(recu_data, tendance) + "\n\n" + self.resultat_label.text
            except Exception as e:
                self.resultat_label.text += f"\n(Recu non affiche : {e})"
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

from export_rapport import exporter_csv, exporter_json


def action_exporter_rapport(dernier_diagnostic: dict, id_batterie: str = "BAT-01") -> str:
    if not dernier_diagnostic:
        return "Aucun diagnostic à exporter."

    nom_base = f"rapport_{id_batterie.strip() or 'batterie'}"
    chemin_json = exporter_json(dernier_diagnostic, f"{nom_base}.json")
    chemin_csv = exporter_csv(dernier_diagnostic, "historique_batteries.csv")
    if '_log_diagnostic_telemetrie' in globals():
        _log_diagnostic_telemetrie(dernier_diagnostic, rapport=dernier_diagnostic, battery_id=id_batterie)
    return f"Export OK :\n- {chemin_json}\n- {chemin_csv}"

# --- HOOK TELEMETRIE APP_KIVY ---
try:
    from telemetry_log import enregistrer_telemetrie as _enregistrer_telemetrie
except Exception:
    _enregistrer_telemetrie = None

def _log_diagnostic_telemetrie(payload, rapport=None, battery_id="BAT-01"):
    if _enregistrer_telemetrie is None:
        return
    try:
        _enregistrer_telemetrie(mesures=payload, rapport=rapport, battery_id=battery_id)
    except Exception:
        pass

# --- ALERTES SEUILS APP_KIVY ---
def evaluer_seuils_alerte(mesures=None, rapport=None):
    src = {}
    if isinstance(rapport, dict):
        src.update(rapport)
    if isinstance(mesures, dict):
        src.update(mesures)

    def _num(keys):
        for k in keys:
            v = src.get(k)
            if isinstance(v, (int, float)):
                return float(v)
            if isinstance(v, str):
                try:
                    return float(v.replace("%", "").strip())
                except ValueError:
                    pass
        return None

    soh = _num(["soh_pct", "soh_physique", "soh_ml", "soh"])
    tension = _num(["tension_v", "voltage_v", "tension"])
    temp = _num(["temperature_c", "temp_c", "temperature"])

    alertes = []
    niveau = "OK"

    def _escaler(nouveau):
        nonlocal niveau
        ordre = {"OK": 0, "SURVEILLANCE": 1, "CRITIQUE": 2}
        if ordre[nouveau] > ordre[niveau]:
            niveau = nouveau

    if soh is not None:
        if soh < 70.0:
            alertes.append(f"SoH critique ({soh:.1f}% < 70%)")
            _escaler("CRITIQUE")
        elif soh < 80.0:
            alertes.append(f"SoH bas ({soh:.1f}% < 80%)")
            _escaler("SURVEILLANCE")

    if tension is not None:
        if tension < 10.5 or tension > 14.8:
            alertes.append(f"Tension hors plage ({tension:.2f} V)")
            _escaler("CRITIQUE")
        elif tension < 11.5 or tension > 14.4:
            alertes.append(f"Tension a surveiller ({tension:.2f} V)")
            _escaler("SURVEILLANCE")

    if temp is not None:
        if temp >= 50.0 or temp <= 0.0:
            alertes.append(f"Temperature critique ({temp:.1f} C)")
            _escaler("CRITIQUE")
        elif temp >= 40.0 or temp <= 5.0:
            alertes.append(f"Temperature elevee/basse ({temp:.1f} C)")
            _escaler("SURVEILLANCE")

    couleurs = {
        "OK": (0.15, 0.65, 0.30, 1.0),
        "SURVEILLANCE": (0.90, 0.55, 0.05, 1.0),
        "CRITIQUE": (0.85, 0.15, 0.15, 1.0),
    }
    texte = "Alertes : " + (" / ".join(alertes) if alertes else "Aucune")
    return {"niveau": niveau, "couleur": couleurs[niveau], "texte": texte, "alertes": alertes}
