from collections import defaultdict
from math import fsum

from django.utils import timezone

from .models import Record


GROUPS = {
    "basic": ("基本成績", ["sum_point", "mean", "ave_rank", "top_rate", "pair", "count_match"]),
    "detail": ("詳細成績", ["max_score", "ave_score", "last", "avoid", "fly", "plus"]),
    "recent": ("直近5戦", ["recent_sum", "recent_rank", "recent_count"]),
}
LABELS = dict(sum_point="総合Pt", mean="平均Pt", ave_rank="平均着順", top_rate="トップ率",
              pair="連対率", count_match="対局数", max_score="最高素点", ave_score="平均素点",
              last="ラス率", avoid="ラス回避率", fly="飛び率", plus="プラス率",
              recent_sum="合計Pt", recent_rank="平均着順", recent_count="対象戦数")
LOW_FIRST = {"ave_rank", "last", "fly", "recent_rank"}


def display(key, value):
    if key in ("sum_point", "mean", "recent_sum"):
        return {"text": f"{value:+.1f}", "tone": "gain" if value > 0 else "loss" if value < 0 else ""}
    if key in ("top_rate", "pair", "last", "avoid", "fly", "plus"):
        return {"text": f"{value:.1%}"}
    if key in ("ave_rank", "recent_rank"):
        return {"text": f"{value:.2f}"}
    return {"text": f"{value:,.1f}" if key == "ave_score" else f"{value:,}"}


def statistics(rows):
    n = len(rows)
    if not n:
        return {"count_match": 0}
    total = round(fsum(r.point for r in rows), 9)
    recent = rows[-5:]
    return dict(count_match=n, sum_point=total, mean=total/n,
                ave_rank=sum(r.rank for r in rows)/n,
                top_rate=sum(r.rank == 1 for r in rows)/n,
                pair=sum(r.rank <= 2 for r in rows)/n,
                last=sum(r.rank == 4 for r in rows)/n,
                avoid=sum(r.rank != 4 for r in rows)/n,
                fly=sum(r.score < 0 for r in rows)/n,
                plus=sum(r.point > 0 for r in rows)/n,
                max_score=max(r.score for r in rows),
                ave_score=sum(r.score for r in rows)/n,
                recent_sum=round(fsum(r.point for r in recent), 9),
                recent_rank=sum(r.rank for r in recent)/len(recent), recent_count=len(recent))


def ranking(users, records, params, daily, extra=()):
    groups = {k: v[0] for k, v in GROUPS.items() if not daily or k != "recent"}
    group = params.get("group", "basic")
    if group not in groups:
        group = "basic"
    keys = GROUPS[group][1]
    key = params.get("sort")
    if key not in keys:
        key = keys[0]
    order = params.get("order")
    if order not in ("asc", "desc"):
        order = "asc" if key in LOW_FIRST else "desc"
    columns = []
    for field in keys:
        ascending = order == "desc" if key == field else field in LOW_FIRST
        columns.append(dict(label=LABELS[field], field=field, order="asc" if ascending else "desc"))

    grouped = defaultdict(list)
    for r in records.only("user_id", "rank", "score", "point").order_by("game__playing_date", "game_id"):
        grouped[r.user_id].append(r)
    for r in extra:
        grouped[r.user_id].append(r)
    rows, idle = [], []
    for user in users:
        if user.pk not in grouped:
            if not daily:
                idle.append(user)
            continue
        stats = statistics(grouped[user.pk])
        stats.update(user=user, cells=[display(k, stats[k]) for k in keys])
        rows.append(stats)
    rows.sort(key=lambda row: row[key], reverse=order == "desc")
    for i, row in enumerate(rows):
        row["position"] = i + 1 if not i or row[key] != rows[i-1][key] else rows[i-1]["position"]
    return dict(groups=groups, group=group, columns=columns, sort=key, order=order,
                stats=rows, idle=idle, daily=daily)


def opponents(user, rows):
    mine = {r.game_id: r.rank for r in rows}
    others = Record.objects.filter(game__record__user=user).exclude(user=user).select_related("user")
    results = {}
    for r in others:
        if r.game_id not in mine:
            continue
        item = results.setdefault(r.user_id, dict(user=r.user, wins=0, losses=0, ties=0, diff=0))
        delta = r.rank - mine[r.game_id]
        item["wins" if delta > 0 else "losses" if delta < 0 else "ties"] += 1
        item["diff"] += delta
    for item in results.values():
        decided = item["wins"] + item["losses"]
        item["count"] = decided + item["ties"]
        item["rate"] = "{:.1%}".format(item["wins"]/decided) if decided else "―"
        item["gap"] = "{:+.2f}".format(item["diff"]/item["count"])
    return sorted(results.values(), key=lambda o: (-o["count"], o["user"].pk))


def personal_records(rows):
    awards = []
    for label, field, pick in [("最高素点", "score", max), ("最低素点", "score", min),
                               ("最高ポイント", "point", max), ("最低ポイント", "point", min)]:
        r = pick(rows, key=lambda row: getattr(row, field))
        value = f"{r.score:,} 点" if field == "score" else f"{r.point:+.1f} pt"
        awards.append((label, value, r))
    for label, ranks in [("連続トップ", {1}), ("連続連対", {1, 2}),
                         ("連続ラス回避", {1, 2, 3}), ("連続ラス", {4})]:
        run = best = 0
        end = None
        for r in rows:
            run = run + 1 if r.rank in ranks else 0
            if run > best:
                best, end = run, r
        awards.append((label, f"{best} 戦", end))
    days = defaultdict(list)
    for r in rows:
        days[timezone.localdate(r.game.playing_date)].append(r)
    for label, pick in [("1日最高収支", max), ("1日最低収支", min)]:
        group = pick(days.values(), key=lambda day: round(fsum(r.point for r in day), 9))
        awards.append((label, "{:+.1f} pt".format(fsum(r.point for r in group)), group[-1]))
    return awards


def profile(user, rows):
    stats = statistics(rows)
    context = dict(user=user, stats=stats, records=rows[::-1])
    if not rows:
        return context
    recent = statistics(rows[-5:])
    compare = [(LABELS[k], display(k, stats[k]), display(k, recent[k]))
               for k in GROUPS["basic"][1] + GROUPS["detail"][1]]
    distribution = []
    for rank in range(1, 5):
        n = sum(r.rank == rank for r in rows)
        distribution.append((rank, n, f"{100*n/len(rows):.1f}"))
    series = []
    total = 0
    for r in rows:
        total += r.point
        series.append([timezone.localtime(r.game.playing_date).strftime("%Y/%m/%d %H:%M"),
                       r.rank, round(r.point, 1), round(total, 1)])
    context.update(recent=rows[-5:], compare=compare, highlights=compare[:5],
                   distribution=distribution, series=series, opponents=opponents(user, rows),
                   awards=personal_records(rows))
    return context
