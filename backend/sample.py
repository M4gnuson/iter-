"""Generate the landing page's public, deterministic five-game example."""

import json
from pathlib import Path
from .engine import games, demo


def example(game):
    adapter = games[game]
    rows = [demo(game, i, i) for i in range(15)]
    report = adapter.report(rows[:10])
    key = report["errors"][0]["key"]
    plan = adapter.start(rows[:10], key, 10)
    return dict(
        dna=report["dna"][:3],
        plan=adapter.progress(plan, rows),
        rounds=[
            dict(title=r["title"], win=r["win"], value=r["metrics"][key])
            for r in rows[5:]
        ],
    )


if __name__ == "__main__":
    Path("src/sample.json").write_text(
        json.dumps({g: example(g) for g in games}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
