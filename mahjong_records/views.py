from django.db import transaction
from django.db.models import Prefetch
from datetime import timedelta
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .analysis import ranking, profile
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
    return render(request, "mahjong_records/record_match.html", {"form": MatchForm()})


@require_POST
def resister_match(request):
    form = MatchForm(request.POST)
    if not form.is_valid():
        return render(request, "mahjong_records/record_match.html", {"form": form})

    scores = form.cleaned_data["scores"]
    with transaction.atomic():
        game = Game.objects.create(playing_date=timezone.now())
        for player, score, (rank, point) in zip(
            form.cleaned_data["players"], scores, calculate_results(scores)
        ):
            Record.objects.create(game=game, user_id=player, score=score, rank=rank, point=point)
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
