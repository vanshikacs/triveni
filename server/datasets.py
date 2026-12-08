"""Offline fixture validator, transactional SQLite seed and read-only demo catalog."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import date, datetime
import json
import os
from pathlib import Path
import re
import sqlite3
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
LANGUAGES = {"hi", "hinglish", "en", "awa", "bho"}
INDICATORS = {"active_fire", "live_wire", "immediate_threat", "collapse", "breathing_distress", "trapped_flood"}
EVENT_ACTORS = {
    "complaint_saved": "system", "ai_failed": "system", "manual_review_queued": "system",
    "route_recommended": "ai", "incorrect_routing": "officer", "department_transferred": "officer",
    "resolution_submitted": "officer", "citizen_feedback": "citizen", "complaint_reopened": "officer",
    "link_suggested": "ai", "link_rejected": "officer", "urgency_suggested": "ai", "urgency_corrected": "officer",
}


from contextvars import ContextVar
channel_exercise = ContextVar("channel_exercise", default=False)

def database_path():
    primary=Path(os.getenv("TRIVENI_DATA_DB") or ROOT / "server/triveni-fixtures.sqlite3")
    return primary.with_name(primary.name+".channel-demo.sqlite3") if channel_exercise.get() else primary


def require(condition, message):
    if not condition:
        raise ValueError(message)


def indexed(rows):
    result = {row["id"]: row for row in rows}
    require(len(rows) == len(result), "Duplicate identifier")
    return result


def load_files(folder=DATA):
    def document(name):
        return json.loads((folder / name).read_text(encoding="utf-8"))
    splits = {}
    for split, file in (("demo", "grievances.jsonl"), ("evaluation", "evaluation.jsonl")):
        splits[split] = [json.loads(line) for line in (folder / file).read_text(encoding="utf-8").splitlines()]
    return document("lgd_up.json"), document("department_directory.json"), splits


def validate_events(row, departments):
    events, expected = row["scenario_events"], row["expected"]
    types = [event["type"] for event in events]
    for i, event in enumerate(events):
        kind = event["type"]
        require(event["actor"] == EVENT_ACTORS[kind], f"{row['id']} invalid event actor")
        for field in ("department_id", "from_department_id", "to_department_id"):
            require(field not in event or event[field] in departments, f"{row['id']} unknown event desk")
        if kind == "ai_failed":
            require("complaint_saved" in types[:i] and "manual_review_queued" in types[i+1:] and event["reason"],
                    "Failure must preserve the complaint and queue review")
        elif kind == "department_transferred":
            require(types[:i] == ["route_recommended", "incorrect_routing"] and
                    events[0]["department_id"] == events[1]["department_id"] == event["from_department_id"]
                    and event["from_department_id"] != event["to_department_id"]
                    and event["to_department_id"] in expected["department_ids"] and event["reason"], "Invalid transfer")
        elif kind == "citizen_feedback":
            require("resolution_submitted" in types[:i] and 1 <= event["rating"] <= 5 and event["note"] and
                    event["outcome"] in {"confirmed_resolved", "problem_persists"}, "Invalid resolution feedback")
        elif kind == "complaint_reopened":
            require(i and events[i-1]["type"] == "citizen_feedback" and events[i-1]["outcome"] == "problem_persists"
                    and event["reason"], "Reopening needs disputed feedback")
        elif kind == "link_rejected":
            require(i and events[i-1]["type"] == "link_suggested" and
                    events[i-1]["incident_id"] == event["incident_id"] in expected["distinct_from"] and event["reason"],
                    "Rejected link must identify a distinct fixture incident")
        elif kind == "urgency_corrected":
            require(i and events[i-1]["type"] == "urgency_suggested" and
                    events[i-1]["urgency"] == event["from_urgency"] != event["to_urgency"] == expected["urgency"]
                    and event["reason"], "Invalid urgency correction")


def validate(lgd, directory, splits):
    locations, departments = indexed(lgd["entities"]), indexed(directory["departments"])
    date.fromisoformat(lgd["retrieved_on"])
    require(lgd["version"] == directory["version"] == 1, "Unsupported reference version")
    parent_kinds = {"state": set(), "district": {"state"}, "block": {"district"}, "subdistrict": {"district"},
                    "municipal_corporation": {"state"}, "gram_panchayat": {"block"},
                    "village": {"subdistrict", "block", "gram_panchayat"}}
    for loc in locations.values():
        source = lgd["sources"][loc["source"]]
        require(source["url"].startswith("https://lgdirectory.gov.in/webservices/lgdws/") and source["method"] == "POST"
                and loc["name"] and type(loc["lgd_code"]) is int and loc["lgd_code"] > 0
                and loc["id"] == f"{loc['kind']}-{loc['lgd_code']}", f"Invalid LGD record {loc['id']}")
        require({locations[p]["kind"] for p in loc["parents"]} == parent_kinds[loc["kind"]], "Invalid LGD hierarchy")
        field = "localBodyCode" if loc["kind"] == "gram_panchayat" else source["selection_field"]
        name_field = field.removesuffix("Code") + "NameEnglish"
        evidence = [r for r in source["records"] if r[field] == loc["lgd_code"] and r[name_field] == loc["name"]]
        require(evidence and all(r[source["selection_field"]] in source["selected_codes"] for r in evidence),
                f"{loc['id']} has no matching source row")
        if loc["kind"] == "village":
            row = evidence[0]
            require({f"subdistrict-{row['subDistrictCode']}", f"block-{row['blockCode']}",
                     f"gram_panchayat-{row['localBodyCode']}"} == set(loc["parents"]), "Village coverage mismatch")
        elif loc["kind"] == "gram_panchayat":
            require(all(loc["parents"] == [f"block-{r['blockCode']}"] and r["localBodyTypeCode"] == 3 for r in evidence),
                    "Panchayat coverage mismatch")
        elif loc["parents"]:
            kind, code = loc["parents"][0].split("-")
            query = parse_qs(urlsplit(source["url"]).query)
            require(query.get(kind + "Code") == [code], "Parent differs from the source request")
    require({k for k, v in locations.items() if v["kind"] == "state"} == {"state-9"}, "Expected UP subset")
    require(all(row["lgd_code"] is None and row["status"] == "requires_verification" for row in lgd["unverified"]),
            "Unverified locations cannot have official codes")
    scopes = directory["jurisdictions"]
    for scope in scopes.values():
        require(scope and set(scope) <= locations.keys(), "Unknown jurisdiction")
    require(directory["sla_policy"]["label"] == "Demonstration SLA only", "Missing demonstration policy label")
    for desk in departments.values():
        require(re.fullmatch(r"TRV-[a-z-]+", desk["id"]) and desk["name"] and desk["escalation_authority"]
                and desk["issue_categories"] and desk["jurisdictions"] and set(desk["jurisdictions"]) <= scopes.keys()
                and type(desk["demo_first_review_hours"]) is int and desk["demo_first_review_hours"] > 0
                and desk["verification_status"] == "assumed_demo_mapping", f"Invalid desk {desk['id']}")
    categories = {c for desk in departments.values() for c in desk["issue_categories"]}
    seen_text = set()
    for split, rows in splits.items():
        prefix, count = ("D", 150) if split == "demo" else ("E", 30)
        require(len(indexed(rows)) == count and Counter(r["language"] for r in rows) ==
                {lang: count // 5 for lang in LANGUAGES}, f"Incorrect {split} count or language coverage")
        events = set()
        groups = {}
        for row in rows:
            key, gold, location = row["id"], row["expected"], row["location_id"]
            require(set(row) == {"id", "language", "text", "location_id", "reported_at", "expected", "scenario_events"}
                    and set(gold) == {"category", "urgency", "department_ids", "emergency_indicators", "disposition",
                                      "clarification", "incident_id", "distinct_from"}, f"{key} unexpected fixture fields")
            text = " ".join(row["text"].casefold().split())
            require(re.fullmatch(prefix + r"-\d{3}", key) and text and text not in seen_text, f"{key} repeated or empty")
            require(not re.search(r"\b\d(?:[ -]?\d){9,}\b|[\w.+-]+@[\w.-]+\.\w+", text), f"{key} contact-like text")
            seen_text.add(text)
            require(datetime.fromisoformat(row["reported_at"].replace("Z", "+00:00")).tzinfo is not None, "Unzoned time")
            require(location is None or location in locations, f"{key} unknown location")
            require(gold["category"] in categories and gold["urgency"] in {"P1", "P2", "P3", "P4"}, f"{key} taxonomy")
            indicators = set(gold["emergency_indicators"])
            require(indicators <= INDICATORS and bool(indicators) == (gold["urgency"] == "P1") ==
                    (gold["disposition"] == "urgent_human_review"), f"{key} inconsistent emergency labels")
            routes = gold["department_ids"]
            require(bool(routes) == (location is not None and gold["category"] != "other"), f"{key} routing abstention")
            for route in routes:
                desk = departments[route]
                require(gold["category"] in desk["issue_categories"] and
                        any(location in scopes[s] for s in desk["jurisdictions"]), f"{key} out-of-scope desk")
            disposition = ("urgent_human_review" if indicators else "invalid_input" if gold["urgency"] == "P4"
                           else "suggest_route" if routes else "clarify")
            require(gold["disposition"] == disposition and
                    (not (disposition == "clarify" or indicators and location is None) or gold["clarification"]),
                    f"{key} invalid disposition or clarification")
            group = gold["incident_id"]
            if group:
                require(re.fullmatch(prefix + r"-INC-\d{3}", group), f"{key} incident namespace")
                groups.setdefault(group, []).append(row)
            validate_events(row, departments)
            events.update(e["type"] for e in row["scenario_events"])
        for row in rows:
            gold = row["expected"]
            require(set(gold["distinct_from"]) <= groups.keys() and gold["incident_id"] not in gold["distinct_from"],
                    f"{row['id']} distinct incident references")
        for group, members in groups.items():
            require(len({(r["location_id"], r["expected"]["category"]) for r in members}) == 1, f"{group} inconsistent")
        require({"ai_failed", "department_transferred", "citizen_feedback", "complaint_reopened", "link_rejected"} <= events,
                f"{split} missing workflow coverage")
        require(any(len(v) > 1 for v in groups.values()) and any(r["expected"]["distinct_from"] for r in rows)
                and any(r["expected"]["disposition"] == "clarify" for r in rows)
                and any(r["expected"]["emergency_indicators"] for r in rows), f"{split} missing evaluation contrasts")
        if split == "demo":
            require(len(groups["D-INC-001"]) == 12 and rows[12]["expected"]["distinct_from"] == ["D-INC-001"],
                    "Pipeline fixture requires twelve reports and one hard negative")


SCHEMA = (
    "CREATE TABLE IF NOT EXISTS fixture_metadata (name TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS fixture_location (id TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS fixture_department (id TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS fixture_incident (split TEXT, id TEXT, PRIMARY KEY(split,id))",
    """CREATE TABLE IF NOT EXISTS fixture_report (
        id TEXT PRIMARY KEY, split TEXT NOT NULL CHECK(split IN ('demo','evaluation')),
        location_id TEXT REFERENCES fixture_location, incident_id TEXT, value TEXT NOT NULL,
        FOREIGN KEY(split,incident_id) REFERENCES fixture_incident(split,id))""",
    """CREATE TABLE IF NOT EXISTS fixture_candidate (report_id TEXT REFERENCES fixture_report,
        department_id TEXT REFERENCES fixture_department, PRIMARY KEY(report_id,department_id))""",
)


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def seed(path, data):
    validate(*data)
    lgd, directory, splits = data
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        for statement in SCHEMA:
            db.execute(statement)
        for table in ("candidate", "report", "incident", "department", "location", "metadata"):
            db.execute(f"DELETE FROM fixture_{table}")
        for table, doc, field in (("location", lgd, "entities"), ("department", directory, "departments")):
            db.execute("INSERT INTO fixture_metadata VALUES (?,?)", (table, encode({k:v for k,v in doc.items() if k != field})))
            db.executemany(f"INSERT INTO fixture_{table} VALUES (?,?)", [(r["id"], encode(r)) for r in doc[field]])
        for split, rows in splits.items():
            groups = sorted({r["expected"]["incident_id"] for r in rows if r["expected"]["incident_id"]})
            db.executemany("INSERT INTO fixture_incident VALUES (?,?)", [(split, group) for group in groups])
            db.executemany("INSERT INTO fixture_report VALUES (?,?,?,?,?)",
                           [(r["id"], split, r["location_id"], r["expected"]["incident_id"], encode(r)) for r in rows])
            db.executemany("INSERT INTO fixture_candidate VALUES (?,?)",
                           [(r["id"], d) for r in rows for d in r["expected"]["department_ids"]])


def read_demo(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        meta = {k: json.loads(v) for k, v in db.execute("SELECT name,value FROM fixture_metadata")}
        def records(query):
            return [json.loads(v) for v, in db.execute(query)]
        return {"lgd": {**meta["location"], "entities": records("SELECT value FROM fixture_location ORDER BY id")},
                "directory": {**meta["department"], "departments": records("SELECT value FROM fixture_department ORDER BY id")},
                "reports": records("SELECT value FROM fixture_report WHERE split='demo' ORDER BY id")}


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv(ROOT/".env",override=False)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=database_path())
    parser.add_argument("--check", action="store_true", help="Validate offline without writing a database")
    args = parser.parse_args()
    files = load_files()
    if args.check:
        validate(*files)
    else:
        seed(args.db, files)
        print(f"Seeded {args.db}")
    print(f"Validated {len(files[0]['entities'])} LGD entities, {len(files[1]['departments'])} demo desks, "
          f"{len(files[2]['demo'])} demo reports and {len(files[2]['evaluation'])} held-out reports.")
