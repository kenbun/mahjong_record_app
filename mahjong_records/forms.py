from django import forms

from .models import User


MODES = (("normal", "通常"), ("half", "半分"), ("custom", "カスタム"))
DEFAULT_RULES = {"uma_small": 10, "uma_large": 30, "oka": 20}


SEATS = (("east", "東"), ("south", "南"), ("west", "西"), ("north", "北"))


class MatchForm(forms.Form):
    mode = forms.ChoiceField(label="精算方法", choices=MODES, initial="normal",
                             widget=forms.RadioSelect, required=False)

    def __init__(self, *args, simulation=False, **kwargs):
        self.simulation = simulation
        super().__init__(*args, **kwargs)
        if self.is_bound and not self.data.get("mode"):
            self.data = self.data.copy()
            self.data["mode"] = "normal"
        choices = [("", "プレイヤー選択")] + list(User.objects.values_list("pk", "name"))
        self.rows = []
        for key, wind in SEATS:
            self.fields[key] = forms.ChoiceField(
                choices=choices, label=wind + "家のプレイヤー",
                error_messages={"required": "選択してください", "invalid_choice": "選び直してください"})
            self.fields[key + "_score"] = forms.IntegerField(
                initial=250, label=wind + "家の点数", min_value=-21474836, max_value=21474836,
                widget=forms.TextInput(attrs={"autocomplete": "off"}),
                error_messages={"required": "点数を入力してください", "invalid": "整数で入力してください"})
            self.rows.append((wind, self[key], self[key + "_score"]))

        if self.is_bound and self.data.get("mode") != "custom":
            self.data = self.data.copy()
            for key, value in DEFAULT_RULES.items():
                self.data[key] = value
        self.rules = []
        for key, label in (("uma_small", "ウマ（小）"), ("uma_large", "ウマ（大）"), ("oka", "オカ")):
            self.fields[key] = forms.IntegerField(label=label, min_value=0, max_value=2147483647,
                                                  initial=DEFAULT_RULES[key],
                                                  required=False)
            self.rules.append(self[key])

    def clean(self):
        data = super().clean()
        mode = data.get("mode") or "normal"
        rules = {"mode": mode}
        if mode == "custom":
            for field in self.rules:
                key = field.name
                if data.get(key) is None and key not in self.errors:
                    self.add_error(key, "整数を入力してください。")
                elif key in data:
                    rules[key] = data[key]
            if rules.get("uma_small", 0) > rules.get("uma_large", 2147483647):
                self.add_error("uma_large", "ウマ（小）以上にしてください。")
        data["rules"] = rules
        players = [data[key] for key, _ in SEATS if key in data]
        if len(players) != len(set(players)):
            self.add_error(None, "同じプレイヤーが複数の席に選ばれています。")
        scores = [data[key + "_score"] * 100 for key, _ in SEATS if key + "_score" in data]
        if len(scores) == 4:
            diff = sum(scores) - 100000
            if self.simulation and diff < 0 and diff % 1000 == 0:
                self.deposit = -diff
                self.leaders = [(key, wind) for (key, wind), score in zip(SEATS, scores)
                                if score == max(scores)]
                recipient = self.data.get("recipient")
                if recipient not in dict(self.leaders):
                    self.add_error(None, f"{-diff:,} 点不足しています。供託なら受取人を選んでください。")
                else:
                    scores[list(dict(SEATS)).index(recipient)] -= diff
            elif diff:
                reason = "多い" if diff > 0 else "少ない"
                self.add_error(None, f"合計 {sum(scores):,} 点。{abs(diff):,} 点{reason}です。")
        data.update(players=players, scores=scores)
        return data
