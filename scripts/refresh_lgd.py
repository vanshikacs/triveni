"""Rebuild the small reference snapshot from public Ministry of Panchayati Raj LGD services."""
import argparse
import json
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen

OUTPUT = Path(__file__).resolve().parents[1] / "data/lgd_up.json"
BASE = "https://lgdirectory.gov.in/webservices/lgdws/"


def snapshot():
    entities, sources = {}, {}

    def select(source, path, key, codes):
        url = BASE + path
        with urlopen(Request(url, data=b"", headers={"Accept": "application/json"}), timeout=30) as response:
            selected = [row for row in json.load(response) if row[key] in codes]
        if {r[key] for r in selected} != set(codes) or len(selected) != len(codes):
            raise ValueError(f"LGD selection changed in {path}. Review before updating.")
        sources[source] = {"url": url, "method": "POST", "selection_field": key, "selected_codes": codes}
        # Preserve only the published fields needed to audit a name, code or hierarchy.
        fields = [key, key.removesuffix("Code") + "NameEnglish"]
        if source == "village_hierarchy":
            fields += ["stateCode", "districtCode", "subDistrictCode", "blockCode",
                       "localBodyTypeCode", "localBodyCode", "localBodyNameEnglish"]
        sources[source]["records"] = [{f: row[f] for f in fields} for row in sorted(selected, key=lambda r: r[key])]
        return selected

    def add(kind, code, name, parents, source):
        entity = {"id": f"{kind}-{code}", "kind": kind, "lgd_code": code, "name": name,
                  "parents": parents, "source": source}
        prior = entities.setdefault(entity["id"], entity)
        if prior != entity:
            raise ValueError(f"Conflicting hierarchy for {entity['id']}")

    state, = select("states", "stateList", "stateCode", [9])
    add("state", state["stateCode"], state["stateNameEnglish"], [], "states")
    for row in select("districts", "districtList?stateCode=9", "districtCode", [129, 162, 183]):
        add("district", row["districtCode"], row["districtNameEnglish"], ["state-9"], "districts")
    for row in select("blocks", "blockList?districtCode=129", "blockCode", [944, 947]):
        add("block", row["blockCode"], row["blockNameEnglish"], ["district-129"], "blocks")
    sub, = select("subdistricts", "subdistrictList?districtCode=129", "subdistrictCode", [901])
    add("subdistrict", sub["subdistrictCode"], sub["subdistrictNameEnglish"], ["district-129"], "subdistricts")
    city, = select("municipal", "localBodyList?stateCode=9&localbodyTypeCode=4", "localBodyCode", [249234])
    # The state-level response establishes only the state relationship.
    add("municipal_corporation", city["localBodyCode"], city["localBodyNameEnglish"], ["state-9"], "municipal")
    for row in select("village_hierarchy", "villageListWithHierarchy?subDistrictCode=901", "villageCode",
                      [165613, 165576, 165654, 165655]):
        if (row["stateCode"], row["districtCode"], row["subDistrictCode"], row["localBodyTypeCode"]) != (9, 129, 901, 3):
            raise ValueError("Review changed village coverage before updating")
        block = f"block-{row['blockCode']}"
        gp = f"gram_panchayat-{row['localBodyCode']}"
        if block not in entities:
            raise ValueError(f"Missing published block {block}")
        add("gram_panchayat", row["localBodyCode"], row["localBodyNameEnglish"], [block], "village_hierarchy")
        add("village", row["villageCode"], row["villageNameEnglish"],
            ["subdistrict-901", block, gp], "village_hierarchy")
    return {"version": 1, "publisher": "Ministry of Panchayati Raj, Government of India",
            "directory_url": "https://lgdirectory.gov.in/", "retrieved_on": date.today().isoformat(),
            "sources": sources, "entities": list(entities.values()),
            "unverified": [{"kind": "ward", "demo_place_id": place, "lgd_code": None,
                            "status": "requires_verification"} for place in ("lko-ward-9", "lko-ward-14")]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    path = parser.parse_args().output
    data = snapshot()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(data['entities'])} official LGD entities to {path}")
