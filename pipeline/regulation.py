"""Resolve regulation and final results separately at the data boundary."""

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .download_data import normalize_team_name

HISTORICAL_NAMES = {
    "Zaire": "DR Congo", "Dutch East Indies": "Indonesia",
    "East Germany": "German DR", "West Germany": "Germany",
    "Soviet Union": "Russia", "Serbia and Montenegro": "Serbia",
}


def team(name):
    return HISTORICAL_NAMES.get(name, normalize_team_name(name))


WC = "FIFA World Cup"
CONMEBOL = {"Argentina", "Bolivia", "Brazil", "Chile", "Colombia", "Ecuador",
            "Paraguay", "Peru", "Uruguay", "Venezuela"}
LEAGUE_WINDOWS = [("2018-09", "2018-11"), ("2020-09", "2020-11"),
                  ("2022-06", "2022-09"), ("2024-09", "2024-11")]
COLUMNS = {
    "stage": "TEXT", "regulation_outcome": "TEXT",
    "regulation_home_score": "INTEGER", "regulation_away_score": "INTEGER",
    "final_outcome": "TEXT", "result_provenance": "TEXT",
    "result_reason": "TEXT", "result_source": "TEXT", "result_ref": "TEXT",
    "participated": "INTEGER",
}


def outcome(h, a):
    return "home_win" if h > a else "away_win" if a > h else "draw"


@dataclass
class Match:
    day: str
    home: str
    away: str
    score: tuple[int, int]
    ref: str
    stage: str = "unknown"
    extra: bool = False
    regulation: tuple[int, int] | None = None
    method: str = "direct"
    source: str = "martj42"

    @property
    def pair(self):
        return frozenset((self.home, self.away))

    def orient(self, score, home):
        return score if score is None or home == self.home else score[::-1]


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def fjelstul(raw):
    goals = defaultdict(list)
    for g in read_csv(raw / "goals.csv"):
        goals[g["match_id"]].append(g)
    for r in read_csv(raw / "matches.csv"):
        if "FIFA Men's World Cup" not in r["tournament_name"]:
            continue
        m = Match(r["match_date"], team(r["home_team_name"]), team(r["away_team_name"]),
                  (int(r["home_team_score"]), int(r["away_team_score"])), r["match_id"],
                  "knockout" if r["knockout_stage"] == "1" else "group",
                  r["extra_time"] == "1", source="Fjelstul")
        if m.day.startswith("1998"):
            if m.home == "Yugoslavia":
                m.home = "Serbia"
            if m.away == "Yugoslavia":
                m.away = "Serbia"
        if not m.extra:
            m.regulation = m.score
        else:
            m.method = "reconstructed"
            m.regulation = reconstruct(goals[m.ref], m.score)
        yield m


def reconstruct(events, score):
    seen = set()
    totals = [0, 0]
    regulation = [0, 0]
    for g in events:
        side = int(g["away_team"])
        period = g["match_period"].removesuffix(", stoppage time")
        if (side not in (0, 1) or int(g["home_team"]) != 1 - side
                or not g["goal_id"] or g["goal_id"] in seen):
            return None
        seen.add(g["goal_id"])
        totals[side] += 1
        if period in ("first half", "second half"):
            regulation[side] += 1
        elif period not in ("extra time, first half", "extra time, second half"):
            return None
    return tuple(regulation) if tuple(totals) == score else None


def candidates(m, index):
    return [s for s in index[m.pair]
            if abs((date.fromisoformat(m.day) - date.fromisoformat(s.day)).days) <= 1]


def openfootball(raw):
    """Only accept the explicit score grammar of the 2026 finals file."""
    import re

    path = raw / "cup_finals.txt"
    if not path.exists():
        return
    day = None
    for line in path.read_text().splitlines():
        stamp = re.match(r"\w+ (Jun|Jul) (\d+)", line)
        if stamp:
            day = date(2026, 6 if stamp[1] == "Jun" else 7, int(stamp[2])).isoformat()
        match = re.match(
            r"\s*\((\d+)\)\s+\d+:\d+ UTC-\d+\s+(.+?)\s+(\d+)-(\d+)"
            r"(?: a\.e\.t\. \((\d+)-(\d+), | \()\d+-\d+\)"
            r"(?:, \d+-\d+ pen\.)?\s+(.+?)\s+@", line)
        if not match or not day:
            continue
        number, home, h, a, rh, ra, away = match.groups()
        yield Match(day, team(home), team(away), (int(h), int(a)),
                    f"cup_finals.txt:{number}", "knockout", rh is not None,
                    (int(rh or h), int(ra or a)), source="openfootball")


def resolve(m, tournament, winner, records):
    h, a = m.score
    final = outcome(h, a)
    source, ref = m.source, m.ref
    stage, score, result = m.stage, None, None
    method, reason = "unresolved", "unknown_duration"
    if stage == "unknown" and tournament == WC and "2026-06-11" <= m.day <= "2026-07-19":
        stage = "group" if m.day < "2026-06-28" else "knockout"
    elif (tournament == "FIFA World Cup qualification" and m.pair <= CONMEBOL
          and "1996-04" <= m.day[:7] <= "2025-09"):
        stage, ref = "group", ref + "|CONMEBOL-league"
    elif tournament == "UEFA Nations League" and any(
            start <= m.day[:7] <= end for start, end in LEAGUE_WINDOWS):
        stage, ref = "group", ref + "|UEFA-league"
    if records:
        source = records[0].source
        ref = "|".join([ref] + [s.ref for s in records])
        if stage == "unknown" and len(records) == 1:
            stage = records[0].stage
    if winner and (stage == "group" or (stage == "knockout" and h != a)):
        return (stage, None, None, None, None, method, "conflict", source, ref, 1)
    if h == a:
        if winner:
            final = "home_win" if winner == m.home else "away_win"
        elif stage != "group":
            final = None

    if len(records) > 1:
        reason = "ambiguous"
    elif records:
        s, = records
        score = s.orient(s.regulation, m.home)
        if (s.orient(s.score, m.home) != m.score or s.stage != stage
                or (s.extra and score and score[0] != score[1])
                or (score and (score[0] > h or score[1] > a))):
            score, reason = None, "conflict"
        elif score is not None:
            result = outcome(*score)
            method, reason = s.method, "verified"
        elif s.extra and stage == "knockout":
            result, method, reason = "draw", "rules", "incomplete_events"
        else:
            reason = "incomplete_events"
    elif stage == "group":
        result, score, method, reason = outcome(h, a), m.score, "rules", "group_stage"
    elif stage == "knockout" and h == a:
        result, method, reason = "draw", "rules", "level_knockout"
    return (stage, result, *(score or (None, None)), final, method, reason, source, ref, 1)


def import_history(conn, raw: Path):
    supplements = defaultdict(list)
    for record in fjelstul(raw):
        supplements[record.pair].append(record)
    for record in openfootball(raw):
        supplements[record.pair].append(record)
    shootouts = defaultdict(list)
    for i, r in enumerate(read_csv(raw / "shootouts.csv"), 2):
        key = r["date"], frozenset((team(r["home_team"]), team(r["away_team"])))
        shootouts[key].append((team(r["winner"]), f"shootouts.csv:{i}"))
    rows = []
    fixtures = defaultdict(list)
    for i, r in enumerate(read_csv(raw / "results.csv"), 2):
        if not r["home_score"] or not r["away_score"]:
            continue
        m = Match(r["date"], team(r["home_team"]), team(r["away_team"]),
                  (int(r["home_score"]), int(r["away_score"])), f"results.csv:{i}")
        fixtures[m.day, m.pair].append((m, r))
    for group in fixtures.values():
        m, r = group[0]
        tournament = r["tournament"]
        records = candidates(m, supplements) if tournament == WC else []
        links = shootouts[m.day, m.pair]
        winner = None
        if len(links) == 1 and links[0][0] in m.pair:
            winner, link = links[0]
            m.ref += "|" + link
        evidence = resolve(m, tournament, winner, records)
        if len(group) > 1 or len(links) > 1 or (links and winner is None):
            refs = "|".join([entry.ref for entry, _ in group] + [ref for _, ref in links])
            evidence = (evidence[0], None, None, None, None, "unresolved",
                        "ambiguous", "martj42", refs, 1)
            winner = None
            if len(group) > 1:
                m.score = (None, None)
        rows.append((m.day, m.home, m.away, *m.score, tournament,
                     int(r["neutral"].upper() == "TRUE"), "martj42", winner,
                     *evidence))
    schema = ", ".join(f"{name} {kind}" for name, kind in COLUMNS.items())
    with conn:
        conn.execute("DROP TABLE IF EXISTS matches")
        conn.execute(f"""CREATE TABLE matches (
            id INTEGER PRIMARY KEY, date TEXT, home_team TEXT, away_team TEXT,
            home_score INTEGER, away_score INTEGER, tournament TEXT, neutral INTEGER,
            source TEXT, shootout_winner TEXT, {schema})""")
        conn.executemany("INSERT INTO matches VALUES(NULL," +
                         ",".join("?" * (9 + len(COLUMNS))) + ")", rows)


def enrich_schedule(conn):
    """Carry evidence to the UTC schedule without modifying source scores."""
    import sqlite3

    columns = {r[1] for r in conn.execute("PRAGMA table_info(schedule)")}
    if not columns:
        return
    for name, kind in COLUMNS.items():
        if name not in columns:
            conn.execute(f"ALTER TABLE schedule ADD COLUMN {name} {kind}")
    cur = conn.cursor()
    cur.row_factory = sqlite3.Row
    history = defaultdict(list)
    if set(COLUMNS).issubset(r[1] for r in conn.execute("PRAGMA table_info(matches)")):
        for r in cur.execute("SELECT * FROM matches WHERE tournament=? AND date LIKE '2026-%'", (WC,)):
            history[frozenset((r["home_team"], r["away_team"]))].append(r)
    for r in cur.execute("SELECT * FROM schedule").fetchall():
        number = r["match_number"]
        m = Match(r["date"], team(r["home_team"]), team(r["away_team"]),
                  (r["home_score"], r["away_score"]), f"schedule:{number}",
                  "group" if number <= 72 else "knockout", source="schedule")
        if None in m.score:
            values = (m.stage, None, None, None, None, "unresolved",
                      "upcoming", "schedule", m.ref, 0)
        else:
            rows = [s for s in history[m.pair] if abs(
                (date.fromisoformat(m.day) - date.fromisoformat(s["date"])).days) <= 1]
            values = schedule_result(m, rows)
        updates = ", ".join(f"{key}=?" for key in COLUMNS)
        conn.execute(f"UPDATE schedule SET {updates} WHERE match_number=?", (*values, number))


def schedule_result(m, rows):
    if not rows:
        return resolve(m, WC, None, [])
    ref = "|".join([m.ref] + [s["result_ref"] for s in rows])
    r = rows[0]
    reverse = m.home != r["home_team"]
    score = (r["home_score"], r["away_score"])
    if len(rows) > 1 or r["stage"] != m.stage or (score[::-1] if reverse else score) != m.score:
        return (m.stage, None, None, None, None, "unresolved",
                "ambiguous" if len(rows) > 1 else "conflict", "schedule+history", ref, 1)
    values = dict(r)
    if reverse:
        swap = {"home_win": "away_win", "away_win": "home_win"}
        for key in ("regulation_outcome", "final_outcome"):
            values[key] = swap.get(r[key], r[key])
        values["regulation_home_score"] = r["regulation_away_score"]
        values["regulation_away_score"] = r["regulation_home_score"]
    values["result_ref"] = ref
    return tuple(values[key] for key in COLUMNS)
