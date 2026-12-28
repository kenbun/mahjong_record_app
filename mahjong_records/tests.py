from datetime import datetime, timedelta, timezone as tz
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import include, path
from django.utils import timezone

from .models import User, Game, Record
from .scoring import calculate_results


urlpatterns = [path("", include("mahjong_records.urls"))]


@override_settings(ROOT_URLCONF=__name__)
class MatchTests(TestCase):
    def setUp(self):
        self.data = {}
        for wind in ("east", "south", "west", "north"):
            user = User.objects.create(name=wind, created_at=timezone.now())
            self.data[wind] = str(user.pk)
            self.data[wind + "_score"] = "250"

    def test_points(self):
        cases = [
            ([40000, 30000, 20000, 10000], [60, 10, -20, -50]),
            ([35000, 35000, 20000, 10000], [35, 35, -20, -50]),
            ([40000, 25000, 25000, 10000], [60, -5, -5, -50]),
            ([40000, 30000, 15000, 15000], [60, 10, -35, -35]),
            ([25000] * 4, [0] * 4),
            ([30100, 9700, 30100, 30100], [16.1, -50.3, 16.1, 16.1]),
            ([70000, 20000, 20000, -10000], [90, -10, -10, -70]),
        ]
        for scores, expected in cases:
            self.assertEqual([p for _, p in calculate_results(scores)], expected)

    def test_invalid(self):
        for change in (dict(east_score="251"), dict(north_score="abc"),
                       dict(east=self.data["west"]), dict(north=""), dict(south_score="")):
            data = dict(self.data, **change)
            result = self.client.post("/resister_match/", data)
            self.assertContains(result, 'role="alert"')
            for field, value in data.items():
                self.assertEqual(result.context["form"][field].value(), value)
            if "east_score" in change:
                self.assertContains(result, 'value="251"')
                self.assertContains(result, 'selected', count=4)
        self.assertFalse(Game.objects.exists())

    def test_registration(self):
        self.data.update(east_score="350", south_score="350", west_score="200", north_score="100")
        result = self.client.post("/resister_match/", self.data, follow=True)
        self.assertContains(result, "35.0")
        self.assertEqual(sorted(Record.objects.values_list("rank", flat=True)), [1, 1, 3, 4])
        for url in ("/", "/career/", "/total/", "/record_match/", "/record_user/"):
            self.assertEqual(self.client.get(url).status_code, 200)
        for wind in ("east", "south"):
            result = self.client.get("/{}/user_detail/".format(self.data[wind]))
            self.assertEqual(result.context["stats"]["ave_rank"], 1)

    def test_half_rounding(self):
        scores = [40100, 30100, 19900, 9900]
        self.assertEqual([p for _, p in calculate_results(scores, "half")],
                         [30.1, 5.1, -10.1, -25.1])

    def test_simulation(self):
        self.game(timezone.now(), points=(-10, 10, 10, -10))
        data = dict(self.data, east_score="400", south_score="300",
                    west_score="200", north_score="100", mode="half")
        for _ in range(2):
            response = self.client.post("/simulate/", data)
            self.assertContains(response, "この結果を登録画面へ")
            self.assertContains(response, "↑")
            self.assertContains(response, "↓")
        preview = response.context["preview"]
        self.assertEqual([r["sum_point"] for r in preview], [20, 15, 0, -35])
        self.assertEqual(Game.objects.count(), 1)
        self.assertEqual(Record.objects.count(), 4)
        self.client.post("/resister_match/", data)
        actual = self.client.get("/total/").context["stats"]
        self.assertEqual([(r["user"], r["position"], r["sum_point"]) for r in preview],
                         [(r["user"], r["position"], r["sum_point"]) for r in actual])

    def test_deposit_and_custom_transfer(self):
        data = dict(self.data, east_score="350", south_score="350", west_score="190",
                    north_score="100", mode="custom", uma_small="5", uma_large="15", oka="10")
        for recipient in ("", "west"):
            self.assertContains(self.client.post("/simulate/", dict(data, recipient=recipient)),
                                "供託なら受取人")
        response = self.client.post("/simulate/", dict(data, recipient="south"))
        transfer = {field.name: field.value() for field in response.context["transfer"]}
        self.assertEqual(transfer["south_score"], 360)
        self.assertEqual(response.context["preview"][0]["sum_point"], 33.5)
        self.assertFalse(self.client.post("/record_match/", transfer).context["form"].errors)
        self.assertFalse(Game.objects.exists())
        detail = self.client.post("/resister_match/", transfer, follow=True)
        self.assertContains(detail, "33.5")
        game = Game.objects.get()
        self.assertEqual(game.record_set.get(rank=1).point, 33.5)

    def test_nonparticipants_and_invalid_rules(self):
        self.game(timezone.now())
        new = User.objects.create(name="new", created_at=timezone.now())
        data = dict(self.data, east=str(new.pk))
        rows = self.client.post("/simulate/", data).context["preview"]
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["change"], "―")
        self.assertIsNone(next(r for r in rows if r["user"] == new)["previous"])
        for mode in ("custom", "invalid"):
            invalid = dict(data, mode=mode, uma_small="20", uma_large="10", oka="0")
            self.assertContains(self.client.post("/resister_match/", invalid), 'role="alert"')
        self.assertEqual(Game.objects.count(), 1)

    def test_atomic(self):
        with patch.object(Record.objects, "create", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.client.post("/resister_match/", self.data)
        self.assertFalse(Game.objects.exists())

    def game(self, when, ranks=(1, 2, 3, 4), points=(60, 10, -20, -50)):
        game = Game.objects.create(playing_date=when)
        for user, rank, point in zip(User.objects.order_by("pk"), ranks, points):
            Record.objects.create(game=game, user=user, score=25000, point=point, rank=rank)
        return game.pk

    def test_registration_visible(self):
        self.client.post("/resister_match/", self.data)
        self.assertContains(self.client.get("/"), "east")
        self.assertContains(self.client.get("/total/"), "east")
        self.assertEqual(len(self.client.get("/total/").context["stats"]), 4)

    def test_jst_boundary(self):
        midnight = datetime(2026, 12, 31, 15, tzinfo=tz.utc)
        tick = timedelta(microseconds=1)
        self.game(midnight - tick)
        first = self.game(midnight)
        last = self.game(midnight + timedelta(days=1) - tick)
        self.game(midnight + timedelta(days=1))
        with patch("django.utils.timezone.now", return_value=midnight):
            result = self.client.get("/")
            self.assertEqual([g.pk for g in result.context["game"]], [last, first])
            stats = self.client.get("/total/").context["stats"]
            self.assertEqual(stats[0]["count_match"], 2)
            self.assertEqual(stats[0]["sum_point"], 120)

    def test_sort_and_ties(self):
        self.game(timezone.now(), (1, 1, 3, 4), (35, 35, -20, -50))
        idle = User.objects.create(name="unused", created_at=timezone.now())
        with self.assertNumQueries(2):
            result = self.client.get("/career/")
        self.assertEqual([r["position"] for r in result.context["stats"]], [1, 1, 3, 4])
        self.assertEqual(result.context["idle"], [idle])
        for group in ("basic", "detail", "recent"):
            columns = self.client.get("/career/", {"group": group}).context["columns"]
            for col in columns:
                k = col["field"]
                for order in ("asc", "desc"):
                    res = self.client.get("/career/", dict(group=group, sort=k, order=order))
                    values = [r[k] for r in res.context["stats"]]
                    self.assertEqual(values, sorted(values, reverse=order == "desc"))
        self.assertEqual(self.client.get("/career/?sort=invalid").context["sort"], "sum_point")

    def profile(self):
        return self.client.get("/{}/user_detail/".format(self.data["east"])).context

    def test_recent_and_profile(self):
        self.assertEqual(self.profile()["stats"]["count_match"], 0)
        now = timezone.now()
        self.game(now, (4, 1, 2, 3), (-50, 60, 10, -20))
        self.assertEqual(self.profile()["stats"]["recent_count"], 1)
        for i in range(1, 6):
            self.game(now + timedelta(days=i))
            if i == 4:
                self.assertEqual(self.profile()["stats"]["recent_sum"], 190)
        ctx = self.profile()
        self.assertEqual(ctx["stats"]["recent_sum"], 300)
        self.assertEqual(ctx["stats"]["recent_rank"], 1)
        self.assertEqual(ctx["series"][-1][-1], 250)
        self.assertEqual([b[1] for b in ctx["distribution"]], [5, 0, 0, 1])
        self.assertEqual(ctx["awards"][4][1], "5 戦")
        self.assertEqual(ctx["awards"][-1][1], "-50.0 pt")
        self.assertEqual(ctx["opponents"][0]["rate"], "83.3%")

    def test_ties(self):
        self.game(timezone.now(), (1, 1, 1, 1), (0, 0, 0, 0))
        ctx = self.profile()
        self.assertEqual(ctx["opponents"][0]["rate"], "―")
        self.assertEqual(ctx["opponents"][0]["ties"], 1)
        self.assertEqual(ctx["stats"]["plus"], 0)
