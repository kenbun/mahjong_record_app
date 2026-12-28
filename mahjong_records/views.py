from django.db import transaction
from django.db.models import Prefetch
from datetime import timedelta
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .analysis import ranking, profile, display
from .forms import MatchForm
from .models import User, Record, Game
from .scoring import calculate_results


def today_games():
    # Compare instants directly, even on MySQL without timezone tables.
    start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return Game.objects.filter(playing_date__gte=start, playing_date__lt=start + timedelta(days=1))


def index(request):
    results = Record.objects.select_related("user").order_by("rank", "pk")
    games = today_games().order_by("-playing_date", "-pk").prefetch_related(
        Prefetch("record_set", queryset=results, to_attr="results"))
    return render(request, "mahjong_records/index.html", {"game": games})


def leaderboard(request, daily):
    records = Record.objects.all()
    if daily:
        records = records.filter(game__in=today_games())
    context = ranking(User.objects.order_by("pk"), records, request.GET, daily)
    return render(request, "mahjong_records/career.html", context)


def total(request):
    return leaderboard(request, True)


def career(request):
    return leaderboard(request, False)


def record_match(request):
    return render(request, "mahjong_records/record_match.html", {"form": MatchForm(request.POST if request.method == "POST" else None)})


def match_records(form):
    data = form.cleaned_data
    scores = data["scores"]
    return [Record(user_id=int(player), score=score, rank=rank, point=point)
            for player, score, (rank, point) in zip(
                data["players"], scores, calculate_results(scores, **data["rules"]))]


def simulate(request):
    form = MatchForm(request.POST if request.method == "POST" else None, simulation=True)
    context = {"form": form, "simulation": True}
    if form.is_valid():
        extra = match_records(form)
        users = User.objects.order_by("pk")
        records = Record.objects.filter(game__in=today_games())
        current = ranking(users, records, {}, True)["stats"]
        before = {row["user"].pk: row for row in current}
        changes = {r.user_id: r.point for r in extra}
        rows = ranking(users, records, {}, True, extra)["stats"]
        for row in rows:
            pk = row["user"].pk
            old = before.get(pk, {})
            position = old.get("position")
            row.update(previous=position, movement=position - row["position"] if position else 0,
                       prior=display("sum_point", old.get("sum_point", 0))["text"],
                       change=display("sum_point", changes[pk])["text"] if pk in changes else "―",
                       projected=display("sum_point", row["sum_point"])["text"])
        context.update(preview=rows, transfer=MatchForm(
            auto_id=False, initial={field.name: field.value() for field in form}))
        for (_, _, field), record in zip(context["transfer"].rows, extra):
            context["transfer"].initial[field.name] = record.score // 100
    return render(request, "mahjong_records/record_match.html", context)


@require_POST
def resister_match(request):
    form = MatchForm(request.POST)
    if not form.is_valid():
        return render(request, "mahjong_records/record_match.html", {"form": form})

    with transaction.atomic():
        game = Game.objects.create(playing_date=timezone.now())
        for record in match_records(form):
            Record.objects.create(game=game, user_id=record.user_id, score=record.score,
                                  rank=record.rank, point=record.point)
    return redirect("mahjong_records:game_detail", game_id=game.pk)


def record_user(request):
    return render(request, "mahjong_records/record_user.html")


@require_POST
def resister_user(request):
    name = request.POST.get("name", "").strip()
    if not 1 <= len(name) <= 32:
        return render(request, "mahjong_records/record_user.html", {"error": True, "name": name})
    User.objects.create(name=name, created_at=timezone.now())
    return redirect("mahjong_records:career")


def user_detail(request, user_id):
    user = get_object_or_404(User, pk=user_id)
    records = list(user.record_set.select_related("game").order_by("game__playing_date", "game_id"))
    return render(request, "mahjong_records/user_detail.html", profile(user, records))


def game_detail(request, game_id):
    game = get_object_or_404(Game, pk=game_id)
    records = game.record_set.select_related("user").order_by("rank")
    return render(request, "mahjong_records/game_detail.html", {"records": records})
