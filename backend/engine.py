from dataclasses import dataclass
from statistics import mean, median, pstdev, quantiles
from random import Random
from .replay import ratio

VERSION = "2.0"


def mad(xs):
    center = median(xs)
    return median(abs(x - center) for x in xs)


def comparable(rows, key):
    last = rows[-1]
    ctx = dict(
        context=last["title"] if key not in ("FD%", "D/10") else None,
        mode=last.get("mode"),
        lane=last.get("lane") or None,
    )
    return [r for r in rows if matches_context(r, ctx)], ctx


def matches_context(r, ctx):
    return (
        (not ctx.get("context") or r["title"] == ctx["context"])
        and (not ctx.get("mode") or r.get("mode") == ctx["mode"])
        and (not ctx.get("lane") or r.get("lane") == ctx["lane"])
        and ("mode" not in ctx or (r["metrics"].get("Rounds", 8) or 0) >= 8)
    )


@dataclass
class GameAdapter:
    source: str
    keys: list
    drills: dict
    guard: str

    def report(self, rows):
        findings = []
        dna = []
        for key in self.keys:
            valid = [r for r in rows if r["metrics"].get(key) is not None]
            values = [r["metrics"][key] for r in valid]
            if not values:
                continue
            n = min(5, max(1, len(values) // 2))
            now = mean(values[-n:])
            before = mean(values[-2 * n : -n]) if len(values) >= 2 * n else None
            sign = -1 if key in ["FD%", "D/10"] else 1
            dna.append(
                dict(
                    key=key,
                    now=round(now, 2),
                    before=round(before, 2) if before is not None else None,
                    median=round(median(values), 2),
                    spread=round(pstdev(values), 2) if len(values) >= 3 else None,
                    quartiles=[
                        round(v, 2) for v in quantiles(values, n=4, method="inclusive")
                    ]
                    if len(values) >= 10
                    else [],
                    n=n,
                    sign=sign,
                )
            )
            if key not in self.drills:
                continue
            pool, ctx = comparable(rows, key)
            pool = [r for r in pool if r["metrics"].get(key) is not None]
            n = min(5, len(pool) // 2)
            if n < 3:
                continue
            base = [r["metrics"][key] for r in pool[-2 * n : -n]]
            current = pool[-n:]
            ref = median(base)
            if not ref:
                continue
            delta = (ref - median(r["metrics"][key] for r in current)) * sign
            threshold = max(abs(ref) * 0.06, 1.4826 * mad(base), 0.01) * (5 / n) ** 0.5
            bad = [
                r["id"] for r in current if (ref - r["metrics"][key]) * sign > threshold
            ]
            if delta > threshold and len(bad) * 2 > n:
                findings.append(
                    dict(
                        dna[-1],
                        **ctx,
                        n=n,
                        before=ref,
                        now=median(r["metrics"][key] for r in current),
                        threshold=round(threshold, 2),
                        priority=round(delta / threshold, 2),
                        examples=bad,
                        baseline=[r["id"] for r in pool[-2 * n : -n]],
                        exercise=self.drills[key],
                        confidence="средняя" if n == 5 and ctx["context"] else "низкая",
                    )
                )
        findings.sort(key=lambda f: -f["priority"])
        return dict(version=VERSION, dna=dna, errors=findings, drills=self.drills)

    def start(self, rows, key, stamp):
        if not rows:
            raise StopIteration
        after = max(r["time"] for r in rows)
        rows, ctx = comparable(rows, key)
        if not rows:
            raise StopIteration
        d = next(
            x
            for x in self.report(rows)["dna"]
            if x["key"] == key and key in self.drills
        )
        values = [r["metrics"][key] for r in rows if r["metrics"].get(key) is not None][
            -10:
        ]
        noise = mad(values) / max(0.01, d["now"])
        length = 7 if len(values) < 6 or noise > 0.55 else 4 if noise < 0.1 else 5
        step = min(0.12, max(0.025, 0.18 * noise))
        target = d["now"] * (1 + step * d["sign"])
        guard = [
            r["metrics"][self.guard]
            for r in rows[-5:]
            if r["metrics"].get(self.guard) is not None
        ]
        return dict(
            **d,
            exercise=self.drills[key],
            started=stamp,
            after=after,
            **ctx,
            length=length,
            version=VERSION,
            target=round(min(100, target) if "%" in key else target, 2),
            guard=mean(guard) if guard else None,
            count=0,
            status="В работе",
            result=None,
        )

    def progress(self, p, rows):
        future = [
            r["metrics"]
            for r in rows
            if r["time"] > p["after"]
            and matches_context(r, p)
            and r["metrics"].get(p["key"]) is not None
        ][: p.get("length", 5)]
        if not future:
            return p
        result = round(mean(m[p["key"]] for m in future), 2)
        status = "В работе"
        if len(future) == p.get("length", 5):
            guard = [m[self.guard] for m in future if m.get(self.guard) is not None]
            status = (
                "Закрепить результат"
                if (result - p["target"]) * p["sign"] >= 0
                else "Повторить тренировку"
            )
            if not guard or p["guard"] is None:
                status = "Предварительно · проверь вклад"
            elif mean(guard) < 0.9 * p["guard"]:
                status = "Изменить подход · снизился командный вклад"
        return dict(p, count=len(future), result=result, status=status)


games = {
    "cs2": GameAdapter(
        "dem",
        ["ADR", "K/D", "KAST%", "HS%", "FD%", "Opening%", "Survival%", "Utility/R"],
        {
            "FD%": "Перед первым контактом проверь, сможет ли напарник тебя разменять. Отметь первые смерти после игры.",
            "KAST%": "Согласуй выход с напарником и проверь по раундам, где ты остался без участия в размене.",
            "ADR": "Перед матчем проведи короткую разминку на точность. После игры сравни вклад на обеих сторонах.",
            "Opening%": "Обсуди с командой поддержку первого контакта и разбери его после игры.",
            "Utility/R": "После каждого матча отметь раунды с неиспользованными гранатами.",
        },
        "KAST%",
    ),
    "dota": GameAdapter(
        "OpenDota",
        [
            "KDA",
            "GPM",
            "XPM",
            "LH/min",
            "D/10",
            "KP%",
            "Hero/min",
            "Tower/min",
            "Heal/min",
        ],
        {
            "D/10": "Перед переходом на другую линию проверь видимость и положение союзников. После игры разбери смерти.",
            "KP%": "До командных событий сверяй доступность телепорта и заранее обсуждай сбор.",
            "XPM": "Отмечай длинные перемещения без получения опыта. Сверяй их с задачами своей роли.",
            "GPM": "Сравни маршруты между командными событиями на одном герое. Оставляй приоритетный фарм основной позиции.",
        },
        "KP%",
    ),
}


def dota(r, hero, detail=None):
    m = dict(
        K=r.get("kills"),
        D=r.get("deaths"),
        A=r.get("assists"),
        GPM=r.get("gold_per_min"),
        XPM=r.get("xp_per_min"),
    )
    minutes = r["duration"] / 60
    radiant = r["player_slot"] < 128
    if r.get("gold_t"):
        for lo, hi, label in [
            (0, 10, "Early"),
            (10, 25, "Mid"),
            (25, len(r["gold_t"]) - 1, "Late"),
        ]:
            gold = r["gold_t"]
            if (
                len(gold) > hi
                and hi > lo
                and gold[hi] is not None
                and gold[lo] is not None
            ):
                m[label + " gold/min"] = ratio(gold[hi] - gold[lo], hi - lo)
    lh = r.get("lh_t") or []
    for lo, hi, label in [(0, 10, "Early"), (10, 25, "Mid"), (25, len(lh) - 1, "Late")]:
        if hi > lo and len(lh) > hi and lh[hi] is not None and lh[lo] is not None:
            m[label + " LH/min"] = ratio(lh[hi] - lh[lo], hi - lo)
    if None not in [m["K"], m["D"], m["A"]]:
        m["KDA"] = ratio(m["K"] + m["A"], max(1, m["D"]))
        m["D/10"] = ratio(m["D"], minutes, 10)
        if detail:
            m["KP%"] = ratio(
                m["K"] + m["A"],
                detail.get("radiant_score" if radiant else "dire_score"),
                100,
            )
    for label, field in [
        ("LH", "last_hits"),
        ("Tower", "tower_damage"),
        ("Hero", "hero_damage"),
        ("Heal", "hero_healing"),
    ]:
        m[label] = r.get(field)
        if m[label] is not None:
            m[label + "/min"] = ratio(m[label], minutes)
    for key in ["denies", "net_worth", "obs_placed", "sen_placed"]:
        m[key] = r.get(key)
    return dict(
        id=str(r["match_id"]),
        time=r["start_time"],
        title=hero,
        mode=str(r.get("game_mode", "")),
        win=radiant == r["radiant_win"] if r.get("radiant_win") is not None else None,
        metrics=m,
        minutes=round(minutes),
        lane=r.get("lane_role"),
        advanced=bool(detail and r.get("gold_t")),
        gold=r.get("gold_t") or [],
        items=[
            (v["time"], v["key"])
            for v in (r.get("purchase_log") or [])
            if v["time"] >= 0
        ][:60],
    )


def demo(game, i, t):
    rng = Random(i)
    low = 5 <= i < 10
    if game == "dota":
        d = rng.randint(7, 10) if low else rng.randint(2, 5)
        return dota(
            dict(
                match_id=1000 + i,
                player_slot=1,
                radiant_win=i % 3 != 0,
                game_mode=22,
                start_time=t,
                duration=2100,
                kills=8,
                assists=12,
                deaths=d,
                gold_per_min=rng.randint(480, 600),
                xp_per_min=rng.randint(530, 710),
                last_hits=220,
                hero_damage=22000,
                tower_damage=2500,
                hero_healing=0,
            ),
            ["Lina", "Invoker", "Zeus"][i % 3],
            {"radiant_score": 35},
        )
    k = rng.randint(12, 21)
    d = rng.randint(11, 17)
    fd = rng.randint(4, 6) if low else rng.randint(1, 2)
    fk = rng.randint(1, 4)
    hs = k // 2
    damage = rng.randint(1250, 1960)
    m = {
        "K": k,
        "D": d,
        "A": 6,
        "ADR": damage / 22,
        "K/D": ratio(k, d),
        "KAST%": ratio(rng.randint(14, 18), 22, 100),
        "HS%": ratio(hs, k, 100),
        "FD%": ratio(fd, 22, 100),
        "Opening%": ratio(fk, fd + fk, 100),
        "Survival%": ratio(22 - d, 22, 100),
        "Rounds": 22,
        "FD": fd,
        "FK": fk,
        "Utility/R": rng.randint(2, 9),
    }
    return dict(
        id=str(2000 + i),
        time=t,
        title=["Mirage", "Inferno", "Dust II", "Ancient"][i % 4],
        mode="CS2",
        metrics={a: round(b, 2) for a, b in m.items()},
        win=i % 3 != 0,
    )
