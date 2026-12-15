"""python -m backend.replay match.dem.gz match.iter.json"""

import hashlib, gzip, bz2, json, os, sys, tempfile
from pathlib import Path
from collections import Counter


def ratio(a, b, scale=1):
    return round(scale * a / b, 2) if b else None


GUNS = set(
    "ak47 aug awp bizon cz75a deagle elite famas fiveseven g3sg1 galilar glock hkp2000 m249 m4a1 m4a1_silencer mac10 mag7 mp5sd mp7 mp9 negev nova p250 p90 revolver sawedoff scar20 sg556 ssg08 tec9 ump45 usp_silencer xm1014".split()
)


def analyze(events, ends, uid, teams, starts, equip, available):
    rounds = []
    weapons = Counter()
    for end in ends:
        i = int(end["total_rounds_played"])
        tick = starts.get(i, end["tick"])
        side = teams.get((tick, uid))
        if side not in (2, 3):
            continue
        rows = [
            e
            for e in events
            if i == e["total_rounds_played"] and not e["is_warmup_period"]
        ]
        kills = [
            e
            for e in rows
            if e["type"] == "player_death"
            and e["attacker_team_num"] in (2, 3)
            and e["user_team_num"] in (2, 3)
            and e["attacker_team_num"] != e["user_team_num"]
        ]
        mine = [e for e in kills if e["attacker_steamid"] == uid]
        hurt = [
            e
            for e in rows
            if e["type"] == "player_hurt"
            and e["attacker_steamid"] == uid
            and e["user_team_num"] in (2, 3)
            and e["user_team_num"] != side
        ]
        flash = [
            e
            for e in rows
            if e["type"] == "player_blind"
            and e["attacker_steamid"] == uid
            and e["user_steamid"] != uid
        ]
        weapons.update(e["weapon"] for e in mine)
        trades = [
            (a, b)
            for j, a in enumerate(kills)
            for b in kills[j + 1 :]
            if b["user_steamid"] == a["attacker_steamid"]
            and b["tick"] - a["tick"] <= 320
        ]
        k = len(mine)
        d = sum(e["type"] == "player_death" and e["user_steamid"] == uid for e in rows)
        a = sum(e["assister_steamid"] == uid for e in kills)
        traded = any(x["user_steamid"] == uid for x, y in trades)
        first = kills[0] if kills else {}
        fires = [
            e
            for e in rows
            if e["type"] == "weapon_fire"
            and e["user_steamid"] == uid
            and e["weapon"].removeprefix("weapon_") in GUNS
        ]
        hits = [e for e in hurt if e["weapon"] in GUNS]
        live = {
            steam: t
            for (moment, steam), t in teams.items()
            if moment == tick and t in (2, 3)
        }
        clutch = False
        for e in rows:
            if e["type"] == "player_death" and e["tick"] <= end["tick"]:
                live.pop(e["user_steamid"], None)
                if (
                    uid in live
                    and len(live) > 1
                    and sum(t == side for t in live.values()) == 1
                ):
                    clutch = True
        rounds.append(
            dict(
                shots=len(fires),
                hits=len(hits),
                clutch=int(clutch),
                clutchWon=int(clutch and side == end["winner"]),
                round=i + 1,
                side="T" if side == 2 else "CT",
                flashAssists=sum(
                    e.get("assistedflash") == True and e.get("assister_steamid") == uid
                    for e in kills
                ),
                K=k,
                D=d,
                A=a,
                damage=sum(e["dmg_health"] for e in hurt),
                HS=sum(e["headshot"] for e in mine),
                FK=int(first.get("attacker_steamid") == uid),
                FD=int(first.get("user_steamid") == uid),
                KAST=int(bool(k or a or not d or traded)),
                traded=int(traded),
                trades=len(
                    {
                        (y["tick"], y["user_steamid"])
                        for x, y in trades
                        if y["attacker_steamid"] == uid
                    }
                ),
                utility=sum(
                    e["dmg_health"]
                    for e in hurt
                    if e["weapon"] in ("hegrenade", "inferno", "molotov")
                ),
                blind=round(
                    sum(
                        e["blind_duration"] for e in flash if e["user_team_num"] != side
                    ),
                    2,
                ),
                friendly=sum(e["user_team_num"] == side for e in flash),
                won=int(side == end["winner"]),
            )
        )
    n = len(rounds)
    if not n:
        return None
    m = {
        key: sum(r[key] for r in rounds)
        for key in rounds[0]
        if key not in ("round", "side")
    }
    m.update(
        {
            "K/D": ratio(m["K"], m["D"]),
            "HS%": ratio(m["HS"], m["K"], 100),
            "KAST%": ratio(m["KAST"], n, 100),
            "ADR": ratio(m["damage"], n),
            "FD%": ratio(m["FD"], n, 100),
            "Opening%": ratio(m["FK"], m["FK"] + m["FD"], 100),
            "Survival%": ratio(n - m["D"], n, 100),
            "Utility/R": ratio(m["utility"], n),
            "Rounds": n,
        }
    )
    m["Kill assists"] = m["A"] - m["flashAssists"]
    for s in ["T", "CT"]:
        rs = [r for r in rounds if r["side"] == s]
        m[s + " ADR"] = ratio(sum(r["damage"] for r in rs), len(rs))
    for r in rounds:
        cost = equip.get((starts.get(r["round"] - 1), uid))
        if cost is not None:
            r["equipment"] = int(cost)
    for label, lo, hi in [
        ("Low ADR", 0, 2000),
        ("Mid ADR", 2000, 4000),
        ("Full ADR", 4000, 100000),
    ]:
        rs = [r for r in rounds if lo <= r.get("equipment", -1) < hi]
        m[label] = ratio(sum(r["damage"] for r in rs), len(rs))
    for event, keys in [
        ("weapon_fire", ["shots"]),
        ("player_blind", ["blind", "friendly"]),
        (
            "player_hurt",
            [
                "damage",
                "ADR",
                "hits",
                "utility",
                "Utility/R",
                "T ADR",
                "CT ADR",
                "Low ADR",
                "Mid ADR",
                "Full ADR",
            ],
        ),
    ]:
        if event not in available:
            for key in keys:
                m[key] = None
    return dict(
        metrics=m,
        rounds=rounds,
        weapons=dict(weapons),
        win=None if m["won"] * 2 == n else m["won"] * 2 > n,
    )


def parse(path):
    from demoparser2 import DemoParser

    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "game.dem"
        opener = (
            gzip.open
            if path.endswith(".gz")
            else bz2.open
            if path.endswith(".bz2")
            else open
        )
        digest = hashlib.sha256()
        with opener(path, "rb") as src, target.open("wb") as out:
            while chunk := src.read(1024 * 1024):
                if not out.tell() and not chunk.startswith(b"PBDEMS2\0"):
                    raise ValueError("CS2 only")
                if out.tell() + len(chunk) > 1024**3:
                    raise ValueError("1 GiB limit")
                digest.update(chunk)
                out.write(chunk)
        p = DemoParser(str(target))
        players = p.parse_player_info()
        frames = dict(
            p.parse_events(
                [
                    "player_death",
                    "player_hurt",
                    "round_end",
                    "begin_new_match",
                    "round_start",
                    "cs_win_panel_match",
                    "player_blind",
                    "round_freeze_end",
                    "weapon_fire",
                ],
                player=["team_num"],
                other=["total_rounds_played", "is_warmup_period"],
            )
        )
        available = set(frames)

        # Source 2 schemas differ: new round_end events expose the incremented
        # counter and T/CT strings. Match events by tick intervals instead.
        def records(name):
            return (
                frames.pop(name).sort_values("tick", kind="stable").to_dict("records")
                if name in frames
                else []
            )

        begin = max([r["tick"] for r in records("begin_new_match")] or [0])
        panel = records("cs_win_panel_match")
        boundaries = [r["tick"] for r in records("round_start") if r["tick"] >= begin]
        freezes = [
            r["tick"]
            for r in records("round_freeze_end")
            if r["tick"] >= begin and not r["is_warmup_period"]
        ]
        starts = {}
        windows = []
        ends = []
        previous = begin
        for r in records("round_end"):
            end = r["tick"]
            winner = {"T": 2, "CT": 3}.get(r["winner"], r["winner"])
            if winner not in (2, 3) or end <= previous or r["is_warmup_period"]:
                continue
            base = max([t for t in boundaries if previous <= t < end] or [previous])
            first = max([t for t in freezes if base <= t <= end] or [base])
            if first in freezes:
                starts[len(ends)] = first
            windows.append(
                (
                    first,
                    min(
                        [t for t in boundaries if t > end]
                        or [max(end + 1, panel[-1]["tick"] + 1) if panel else end + 1]
                    ),
                )
            )
            ends.append(dict(r, total_rounds_played=len(ends), winner=winner))
            previous = end + 1
        if not ends or len(ends) > 100 or len(players) > 64:
            raise ValueError()
        events = []
        for kind, frame in frames.items():
            for e in frame.to_dict("records"):
                if e["is_warmup_period"]:
                    continue
                for index, (lo, hi) in enumerate(windows):
                    if lo <= e["tick"] < hi:
                        events.append(dict(e, type=kind, total_rounds_played=index))
                        break
        events.sort(key=lambda e: e["tick"])
        hp = {}
        for e in events:
            if e["type"] == "player_hurt" and not e["is_warmup_period"]:
                key = e["total_rounds_played"], e["user_steamid"]
                e["dmg_health"] = max(
                    0, min(hp.get(key, 100) - e["health"], e["dmg_health"])
                )
                hp[key] = e["health"]
        snap = p.parse_ticks(
            ["team_num", "current_equip_value"],
            ticks=sorted(set(starts.values()) | {e["tick"] for e in ends}),
        )
        teams = {(r.tick, str(r.steamid)): r.team_num for r in snap.itertuples()}
        equip = {
            (r.tick, str(r.steamid)): r.current_equip_value
            for r in snap.dropna().itertuples()
        }
        result = {}
        for r in players.itertuples():
            uid = str(r.steamid)
            if uid.isdecimal() and (
                data := analyze(events, ends, uid, teams, starts, equip, available)
            ):
                result[uid] = dict(
                    name=r.name,
                    **data,
                    minutes=round((ends[-1]["tick"] - windows[0][0]) / 3840, 1),
                    complete=bool(panel) if panel else None,
                )
        if not result:
            raise ValueError()
        return dict(
            version=1,
            id=digest.hexdigest(),
            map=p.parse_header()["map_name"],
            players=result,
        )


if __name__ == "__main__":
    if os.getenv("ITER_WORKER") and sys.platform == "linux":
        import resource

        for key, limit in [
            (resource.RLIMIT_CPU, 120),
            (resource.RLIMIT_AS, int(os.environ.get("MEM_MB", "4096")) * 1024**2),
            (resource.RLIMIT_FSIZE, 1024**3),
            (resource.RLIMIT_CORE, 0),
        ]:
            resource.setrlimit(key, (limit, limit))
    result = parse(sys.argv[1])
    Path(sys.argv[2]).write_text(json.dumps(result, allow_nan=False))
    if sys.platform == "linux":
        import resource

        print("Peak KiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
