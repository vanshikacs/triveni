"""Read PyPI advisories for the exact installed server dependency versions."""
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import distribution
import json
from pathlib import Path
from urllib.request import urlopen

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def installed():
    pending = [Requirement(line) for line in Path("server/requirements.txt").read_text().splitlines()
               if line.strip() and not line.lstrip().startswith("#")]
    seen, versions = set(), {}
    while pending:
        req = pending.pop()
        name = canonicalize_name(req.name)
        key = name, frozenset(req.extras)
        if key in seen:
            continue
        seen.add(key)
        dist = distribution(name)
        versions[name] = dist.version
        for value in dist.requires or ():
            dep = Requirement(value)
            if not dep.marker or any(dep.marker.evaluate({"extra": extra}) for extra in req.extras | {""}):
                pending.append(dep)
    return sorted(versions.items())


def advisory(item):
    name, version = item
    with urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=15) as response:
        info = json.load(response)
    return name, version, [(v["id"], v.get("fixed_in")) for v in info.get("vulnerabilities", []) if not v.get("withdrawn")]


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(advisory, installed()))
    print(json.dumps(results, indent=2))
    raise SystemExit(int(any(row[2] for row in results)))
