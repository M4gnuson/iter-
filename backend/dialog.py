"""Chat evidence is computed locally. The model can contribute a drill, never a score."""

import re
from statistics import mean

from .engine import allowed
from .timeline import dated

DEFINITIONS = {
    "D/10": "Смерти за 10 минут = смерти × 600 / длительность в секундах. Сверь с KP%, чтобы не потерять участие в боях.",
    "KP%": "Доля убийств команды с твоим участием. При нулевом счёте доля не определена.",
    "KDA": "Убийства и помощь в сумме, делённые на число смертей (минимум 1).",
    "GPM": "Золото в минуту. Сравнивай одинаковые роли и героев.",
    "XPM": "Опыт в минуту. На него влияет распределение опыта внутри команды.",
    "Wards/10": "Установленные Observer Ward за 10 минут. Количество не показывает качество обзора.",
    "ADR": "Урон противникам в среднем за раунд. Учитывай сторону и закупку.",
    "KAST%": "Доля раундов с убийством, помощью, выживанием или разменом твоей смерти.",
    "FD%": "Доля раундов, в которых ты погиб первым. Сверь роль на выходе и возможность размена.",
}


def intent(q):
    q = q.casefold()
    if re.search(r"\b(пят[ьи]|5)\s+(?:последн\w+\s+)?(?:матч|игр)", q):
        return "five"
    if "прошлую" in q:
        return "prior"
    if "тренир" in q or "упражнен" in q or "цель" in q:
        return "exercise"
    if "сильн" in q or "слаб" in q or "улучшилось" in q:
        return "balance"
    if "ошиб" in q or "проблем" in q or "улучшить" in q or "над чем" in q:
        return "issue"
    if "период" in q or "dna" in q:
        return "period"
    return "match" if "матч" in q or "разбери" in q else "metric"


def recent(rows, proof, game):
    """Use exactly the requested interval, even when individual metrics are missing."""
    sample = dated(rows)[-5:]
    if not sample:
        return "Нет датированных матчей для сравнения."
    key = proof["key"] if proof else ("D/10" if game == "dota" else "ADR")
    keys = list(
        dict.fromkeys(
            (["GPM", "XPM", "D/10"] if game == "dota" else ["ADR", "KAST%", "FD%"])
            + [key]
        )
    )
    points = []
    lines = [
        "**Последние матчи · от старого к новому**",
        "",
        "| Матч | K/D/A | " + " | ".join(keys) + " |",
        "|---|---|" + "---|" * len(keys),
    ]
    for row in sample:
        m = row["metrics"]

        def value(k):
            return str(m[k]) if m.get(k) is not None else "—"

        title = re.sub(r"[^\w .'-]", "", row["title"])[:44]
        lines.append(
            "| "
            + title
            + " | "
            + "/".join(map(value, "KDA"))
            + " | "
            + " | ".join(map(value, keys))
            + " |"
        )
        if m.get(key) is not None:
            points.append(dict(mid=row["id"], value=m[key]))
    lines.append("")
    if len(sample) < 5:
        lines.append(f"Доступно матчей с датой — {len(sample)} из 5.")
    if points:
        values = [x["value"] for x in points]
        avg = round(mean(values), 2)
        lines.append(
            f"{key} · среднее {avg}, диапазон {min(values)}–{max(values)}. Наблюдений — {len(values)}."
        )
        if proof:
            proof.update(
                kind="window", points=points, now=avg, before=None, n=len(points)
            )
            proof.pop("round", None)
    if len({(r["title"], r.get("mode"), r.get("role")) for r in sample}) > 1:
        lines.append(
            "Условия различаются. По этой серии нельзя установить причину изменения."
        )
    return "\n".join(lines)


def evidence(game, q, rows, row, state, report, proof):
    if not row:
        return ""
    topic = intent(q)
    parts = []
    if topic == "five":
        parts.append(recent(rows, proof, game))
    elif topic == "prior":
        p = next(
            (
                p
                for p in state["plans"]
                if not p.get("cancelled") and p["count"] >= p.get("length", 5)
            ),
            None,
        )
        parts.append(
            f"{p['key']} · {p['now']} → {p['result']}. {p['status']}. Причинная связь с тренировкой не доказана."
            if p
            else "Пока нет завершённых тренировок."
        )
    elif topic in ("balance", "period"):
        for direction, title in ((1, "Улучшение"), (-1, "Зона внимания")):
            changes = [
                f"{x['key']} {x['before']} → {x['now']} (игр в серии — {x['n']})"
                for x in state["dna"]
                if x["n"] >= 3
                and x["before"] is not None
                and allowed(x["key"], row.get("role"))
                and (x["now"] - x["before"]) * x["sign"] * direction > 0
            ]
            if changes:
                parts.append(
                    f"**{title} по средним Player DNA**\n\n" + "  \n".join(changes[:3])
                )
        parts.append(
            "Серии учитывают только игры с доступным показателем. Герои, карты и составы могли меняться."
            if parts
            else "Недостаточно данных или нет изменений в двух сериях по три игры и более."
        )
    elif topic in ("issue", "exercise") and row.get("time"):
        findings = state["errors"]
        if not findings:
            parts.append(
                "Повторяющееся отклонение не подтверждено. Для проверки нужно минимум шесть сопоставимых игр."
            )
        for f in findings[:2]:
            parts.append(
                f"**{f['key']}** · медиана {f['before']} → {f['now']}. Порог отклонения {f['threshold']}. За порогом игр — {len(f['examples'])} из {f['n']}. Это сигнал для разбора, причина неизвестна."
            )
    if proof:
        key = proof["key"]
        if proof["kind"] == "match":
            prev = (
                f"Среднее за предыдущие похожие игры ({proof['n']}) — {proof['before']}."
                if proof["before"] is not None
                else "Для сравнения нужно минимум три похожих матча с этим показателем."
            )
            parts.append(f"{row['title']} · {key} = {proof['now']}. {prev}")
            if proof.get("round"):
                parts.append(f"Максимум убийств — раунд {proof['round']}.")
        elif proof["kind"] == "series" and topic not in ("prior", "period", "balance"):
            delta = (
                f" Ранее — {proof['before']}." if proof["before"] is not None else ""
            )
            parts.append(
                f"Среднее Player DNA · {key} {proof['now']} (игр — {proof['n']}).{delta}"
            )
        if key in DEFINITIONS and topic not in ("prior", "period", "balance"):
            parts.append(DEFINITIONS[key])
        target = proof.get("goal") or report.get("target")
        if topic == "exercise" and target and target.get("key", key) == key:
            parts.append(
                f"Цель по {key} — {'не выше' if proof['sign'] < 0 else 'не ниже'} {target['target']}. Матчей в программе — {target['length']}."
            )
    if not parts and report.get("facts"):
        parts.append(report["summary"])
    if not row.get("time"):
        parts.append("Укажи дату игры в отчёте, чтобы учитывать матч в динамике.")
    if game == "dota" and not row.get("role"):
        parts.append("Роль в выбранном матче не подтверждена.")
    return "\n\n".join(parts) + "\n\n" if parts else ""


def validate(text):
    # Reject arithmetic in words as well as digits. Never render partial, unverified chunks.
    plain = re.sub(r"\b(CS2|Dota 2|D/10|Wards/10)\b|(?<=[A-Z])%", "", text)
    if (
        not text.strip()
        or len(text) > 800
        or re.search(r"D/10\s*(?:[=—–-]|говорит|показывает|означает)", text, re.I)
        or re.search(
            r"\d|%|https?://|[<>|#\[\]{}]|\b(?:вдвое|втрое|вчетверо|раз[ауы]?|процент\w*|ты (?:умер|погиб|потерял|выиграл|пропустил)\w*|из-за|потому что|выше|ниже|вырос\w*|снизил\w*)\b",
            plain,
            flags=re.I,
        )
    ):
        raise ValueError("unverified advice")
    return text.strip()
