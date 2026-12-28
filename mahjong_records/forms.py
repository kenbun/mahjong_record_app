from django import forms

from .models import User


SEATS = (("east", "東"), ("south", "南"), ("west", "西"), ("north", "北"))


class MatchForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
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

    def clean(self):
        data = super().clean()
        players = [data[key] for key, _ in SEATS if key in data]
        if len(players) != len(set(players)):
            self.add_error(None, "同じプレイヤーが複数の席に選ばれています。")
        scores = [data[key + "_score"] * 100 for key, _ in SEATS if key + "_score" in data]
        if len(scores) == 4:
            diff = sum(scores) - 100000
            if diff:
                reason = "多い" if diff > 0 else "少ない"
                self.add_error(None, f"合計 {sum(scores):,} 点。{abs(diff):,} 点{reason}です。")
        data.update(players=players, scores=scores)
        return data
