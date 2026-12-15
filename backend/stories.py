"""Small, reproducible highlights from normalized events only."""


def stories(row):
    events = []
    rounds = row.get("rounds") or []
    score = [0, 0]
    best = max(
        (x["K"] for x in rounds if isinstance(x.get("K"), (int, float))), default=0
    )
    for r in rounds:
        if r.get("won") not in (0, 1) or not isinstance(r.get("round"), int):
            continue
        lead = score[0] - score[1]
        score[1 - int(r["won"])] += 1
        labels = []
        if r.get("FK") == 1:
            labels.append("Первое убийство")
        if r.get("FD") == 1:
            labels.append("Первая смерть")
        if r.get("clutchWon") == 1:
            labels.append("Выигранный клатч")
        if r.get("K") == best and best > 0:
            labels.append("Максимум убийств за раунд")
        elif isinstance(r.get("K"), (int, float)) and r["K"] >= 3:
            labels.append("Три убийства или больше")
        if lead and score[0] == score[1]:
            labels.append("Счёт сравнялся")
        if labels:
            events.append(
                dict(
                    at=r["round"],
                    title=" · ".join(labels),
                    detail=f"{r.get('side', '—')}  /  K {r.get('K', '—')}  /  Счёт по учтённым раундам {score[0]}:{score[1]}",
                )
            )
    if rounds:
        return events
    gold = row.get("gold") or []
    changes = [
        (v - gold[i - 1], i)
        for i, v in enumerate(gold)
        if i and v is not None and gold[i - 1] is not None
    ]
    if changes:
        amount, minute = max(changes)
        if amount > 0:
            events.append(
                dict(
                    at=minute * 60,
                    title="Максимальный прирост золота за минуту",
                    detail=f"{gold[minute - 1]} → {gold[minute]} (+{amount})",
                )
            )
    by_period = {}
    for time, name in row.get("items") or []:
        if time >= 0:
            period = 0 if time < 600 else 1 if time < 1500 else 2
            by_period.setdefault(period, (time, name))
    for stage, (time, name) in by_period.items():
        events.append(
            dict(
                at=time,
                title="Первая покупка · "
                + ["до 10 минут", "10–25 минут", "после 25 минут"][stage],
                detail=name,
            )
        )
    return sorted(events, key=lambda e: e["at"])
