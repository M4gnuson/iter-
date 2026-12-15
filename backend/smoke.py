"""Opt-in live model test. No databases, no credentials in output."""

import argparse, asyncio, os
from dotenv import load_dotenv
from . import coach, remote


async def run():
    load_dotenv()
    p = argparse.ArgumentParser()
    p.add_argument("--dota", default="70388657", type=int)
    p.add_argument("--dem", help="Optional trusted CS2 file. Uses first participant.")
    args = p.parse_args()
    if not os.getenv("GROQ_API_KEY") and not os.getenv("LLM_API_KEY"):
        raise SystemExit("Set GROQ_API_KEY in the server environment.")
    print(remote.diagnostics()["status"])
    matches = [("dota", list(reversed(remote.page(str(args.dota), 0)[1])))]
    if args.dem:
        from .replay import parse

        data = parse(args.dem)
        matches.append(
            (
                "cs2",
                [
                    dict(
                        next(iter(data["players"].values())),
                        id=data["id"],
                        title=data["map"],
                        time=0,
                        mode="CS2",
                    )
                ],
            )
        )
    for g, rows in matches:
        report = coach.build(g, rows, rows[-1]["id"], [])
        if not report["facts"]:
            raise SystemExit("No evidence")
        result = await coach.generate(report, g)
        if result["facts"] != report["facts"] or result["evidence"] != "F1":
            raise SystemExit("Evidence mismatch")
        print(g, result["mode"], result["key"], "OK")


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except coach.ProviderError as e:
        raise SystemExit(str(e))
    except Exception as e:
        raise SystemExit(type(e).__name__)
