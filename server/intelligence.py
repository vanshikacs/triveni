"""Safety-first triage. The only labelled retrieval corpus is the public synthetic demo split."""
from collections import Counter
from functools import lru_cache
import json
import math
import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from .datasets import DATA

VERSION = "up-triage-2.5"
Category = Literal["power", "water", "road", "sanitation", "streetlight", "anganwadi", "health",
                   "education", "municipal", "police", "fire", "disaster", "other"]
Urgency = Literal["P1", "P2", "P3", "P4"]
Indicator = Literal["road_collision","active_fire", "live_wire", "immediate_threat", "collapse", "breathing_distress",
                    "trapped_flood", "other_immediate_danger"]
Language = Literal["hi", "en", "hinglish", "awa", "bho", "unknown"]


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    category: Category
    summary: str = Field(min_length=1, max_length=500)
    urgency: Urgency
    language: Language
    emergency_indicators: list[Indicator] = Field(max_length=7)
    location: str | None
    suggested_department: str | None
    evidence: list[str] = Field(min_length=1, max_length=6)
    missing_information: list[str] = Field(max_length=5)
    uncertainty: list[str] = Field(max_length=6)


def norm(text):
    s = unicodedata.normalize("NFKC", text).casefold().replace("\u200d", "").replace("\u200c", "")
    return " ".join(s.replace("’", "'").replace("ँ", "ं").split())


@lru_cache(maxsize=1)
def directory():
    return json.loads((DATA / "department_directory.json").read_text(encoding="utf8"))


@lru_cache(maxsize=1)
def locations():
    return {p["id"]: p for p in json.loads((DATA / "lgd_up.json").read_text(encoding="utf8"))["entities"]}


def resolve(place_id, label):
    if place_id in locations():
        return place_id
    matches = [key for key, p in locations().items() if norm(p["name"]) == norm(label)]
    return matches[0] if len(matches) == 1 else None


def desks(category, place_id):
    if not place_id or category == "other":
        return []
    config = directory()
    return [d["id"] for d in config["departments"] if category in d["issue_categories"]
            and any(place_id in config["jurisdictions"][j] for j in d["jurisdictions"])]


def language(s):
    if re.search(r"बा[ड़ढ]|रहल|नइख|गइल|भइल|खातिर|रउआ|बिया", s):
        return "bho"
    if re.search(r"अहै|हमका|जाइ|गवा|अबहिन|बइठ|कउन|फंसि|रहिन|किहिस|बतावै|हमरे गांव मा|नाहीं आवत", s):
        return "awa"
    dev, latin = bool(re.search("[ऀ-ॿ]", s)), bool(re.search("[a-z]", s))
    if (dev and latin) or re.search(r"\b(hai[n]?|nahi[n]?|wala|wali|hamar[ei]|chahiye|raha|rahi|karna|gaya|paani)\b", s):
        return "hinglish"
    return "hi" if dev else "en" if latin else "unknown"


# Patterns describe observable danger. Absence of breathing/response is positive evidence.
DANGER = {
    "breathing_distress": ("health", r"can(?:not|'t) breathe|unable to breathe|not breathing|struggl\w* to breathe|gasping|choking|suffocating|breathless|सां?स.{0,35}(?:अटक|रुक|बंद|नहीं|नइख|मुश्किल|फूल|दिक्कत)|दम घुट|saa?ns.{0,32}(?:nahi|ruk|atak|mushkil)|saans phool"),
    "collapse": ("health", r"unconscious|unresponsive|not responding|won't wake|collaps(?:e|ed)|बेहोश|बेसुध|अचेत|होश.{0,8}नहीं|(?:जवाब|जबाब).{0,12}(?:नइख|नहीं|नाहीं)|बेह[ोॉ]स|behosh|behush|hosh.{0,12}nahi"),
    "live_wire": ("power", r"live wire|downed (?:power )?line|electrocut|sparks?|sparking|electric shock|(?:चिंगार|चिनगार)(?:ी|ियां)?|करंट|(?:बिजली|करेंट).{0,20}तार.{0,16}(?:टूट|गिर|झूल|लटक)|(?:bijli|current).{0,18}taar.{0,20}(?:gir|toot)|chingari"),
    "active_fire": ("fire", r"\b(?:fire|flames?|smoke|burning|aag|laptein|dhua[n]?)\b|लपट|लपक|धुआं?|धुंआ|आग(?:ी)?(?!(?:े|मन))|जल रहा|जल रही|धधक"),
    "immediate_threat": ("police", r"attack(?:ing|ed)|assault|being (?:hit|beaten|threatened)|threatening|beating|forc(?:e|ing).{0,35}(?:passenger|person|child)|मारपीट|पीट[तनेर]|मार(?:त|पीट| रहा| रही)|धमकी|जबरदस्ती|हमला|maar(?:peet| raha| rahe)|peet rah|chhe[dṛ]chha[dṛ]"),
    "trapped_flood": ("disaster", r"flood(?:water|ing|ed)?|बाढ़|बाढ|baadh|baad[h]?\b|(?:नदी|पानी|नाला).{0,30}(?:उफन|चढ़|घेर|डूब|भरत)|(?:rising|rushing) water|(?:paani|pani).{0,24}(?:badh|chadh|doob)|(?:फंसे|फंसल|फँसल|trapped|stranded).{0,35}(?:छत|roof|water)"),
    "road_collision": ("police", r"\bcollision (?:is blocking|has blocked|blocked) (?:the |a |an )?(?:[a-z-]+ ){0,2}(?:road|lane|junction|highway|traffic)\b|\b(?:road|traffic|car|bus|bike|truck) (?:accident|collision|crash)\b|\b(?:crashed into|collided with|hit by a (?:bus|car|truck))\b|सड़क दुर्घटना|गाड़ी.{0,12}टक्कर|एक्सीडेंट हुआ|accident (?:hua|ho gaya|bhail)"),
    "other_immediate_danger": ("other", r"trapped under|heavy bleeding|bleeding heavily|someone is trapped|person.{0,12}trapped|seriously injured|खून.{0,12}(?:बह|रुक नहीं)|मलबे.{0,12}(?:दब|फंस)|बचाओ|bachao|help.{0,5}urgently"),
}
ADMIN = re.compile(r"\b(?:fire|flood|emergency)[- ](?:drill|training|safety|notice|permit|inspection|shelter|sign|map|exercise|preparedness)|\bmock drill|fire station|अग्निशमन.{0,15}प्रशिक्षण|मॉक ड्रिल|अभ्यास|बाढ़.{0,16}(?:आसरा|आश्रय|तख्ती|राहत केंद्र)|before (?:the )?monsoon")
NEG = r"(?:नहीं|नही|नइखे|नाहीं|नाय|नइख|nai\b|nahi\w*)"
DOUBT = re.compile(r"maybe|possibly|unsure|not sure|can't tell|might be|may be injured|cannot confirm|शायद|पता (?:नहीं|नाहीं|नइखे)|कह नहीं|लगता है|shayad|not clear")
STRONG = re.compile(r"trapped|stranded|rising|फंस|फँस|बढ़|चढ़|डूब|घिर|छत|roof|laptein|flames?|लपट|चिंगार|unresponsive")
SPLIT = re.compile(r"[।.!?;\n]+|,\s*|\b(?:but|however|lekin|magar)\b|लेकिन|मगर|बाकिर|पर अब")

def safety(text):
    hits, flags, denied = [], set(), set()
    for clause in SPLIT.split(text):
        s = re.sub(r"([a-z])\1{2,}",r"\1\1",norm(clause))
        s = re.sub(r"\b(?:sa+ns|saa+ns)\b","saans",s)
        if not s:
            continue
        for tag, (category, pattern) in DANGER.items():
            for m in re.finditer(pattern, s):
                before, after = s[max(0, m.start()-28):m.start()], s[m.end():m.end()+35]
                absence_is_danger = tag in {"collapse", "breathing_distress"}
                negative = (re.search(r"\b(?:no|not|without|no sign of|no signs of|no visible)(?:\s+\w+){0,2}\s+$", before)
                            or re.match(r"(?:[\s-]+(?:अभी|लगी|है|बा|भी|दिख|बिल्कुल|बिलकुल|लगल|हुई|अब|तो)){0,3}\s*" + NEG, after))
                # A negation attached to the actual danger ("no one is unconscious") still counts.
                clinical_absence = absence_is_danger and (m.group().startswith(("not ", "can", "जवाब", "जबाब", "सांस", "होश")))
                historical = (re.match(r"\s+(?:(?:is|was|has been)\s+)?(?:extinguished|put out|out|बुझ (?:गई|गयी|गइल))\b",after)
                              or re.search(r"\b(?:extinguished|put out)\s+(?:the\s+)?$",before))
                administrative = tag in {"active_fire", "trapped_flood"} and ADMIN.search(s) and not STRONG.search(s)
                if tag == "trapped_flood" and re.search(r"drain|grate|नाली|जाली", norm(text)) and not re.search(
                        r"flood|बाढ़|baadh|फंस|trapped|stranded|छत|roof|उफन|बहा ले|घर|डूब|bridge|people|नदी", norm(text)):
                    continue
                if tag=="trapped_flood" and re.search(NEG+r"\s*(?:चढ़|बढ़|chadh|badh)",m.group()) and not DOUBT.search(s):
                    denied.add(tag)
                    continue
                if (negative and not clinical_absence and not DOUBT.search(s)) or administrative or (historical and tag == "active_fire" and not DOUBT.search(s)):
                    denied.add(tag)
                    continue
                if DOUBT.search(s) or tag == "trapped_flood" and not STRONG.search(s):
                    flags.add("possible_immediate_danger")
                if tag not in [h[0] for h in hits]:
                    hits.append((tag, category, clause.strip()))
    if denied.intersection(h[0] for h in hits):
        flags.add("conflicting_safety_evidence")
    return hits, sorted(flags)


TERMS = {
    "health": "clinic|hospital|vaccine|patient|health centre|दवाखाना|अस्पताल|स्वास्थ्य|टीका|दवाई|मरीज़|ambulance".split("|"),
    "education": "school|classroom|teacher|primary school|स्कूल|विद्यालय|पाठशाला|अभिभावक|कक्षा".split("|"),
    "anganwadi": ["anganwadi", "आंगनबाड़ी", "आँगनबाड़ी", "आंगनवाड़ी"],
    "sanitation": "garbage|drain|grate|sewage|rubbish|waste|कूड़|कचरा|नाली|सफाई|naali|kachra|kooda".split("|"),
    "water": "water supply|tap|pipeline|water main|pipe|handpump|नल|टोंटी|टंकी|हैंडपंप|पाइप|standpost|paani ki supply".split("|"),
    "power": "electricity|power cut|meter|transformer|बिजली|मीटर|ट्रांसफ|वोल्टेज|bijli|feeder".split("|"),
    "streetlight": "streetlight|street light|public lamp|street lamp|lighting|स्ट्रीट|खंभा पर बत्ती|सड़क बत्ती|सार्वजनिक बत्ती|गली की बत्ती|lamp|बत्ती|lamp post".split("|"),
    "road": "road|pothole|culvert|सड़क|पटरी|पुलिया|खड़ंजा|गड्ढ|sadak".split("|"),
    "fire": "fire|अग्निशमन|दमकल|आग|drill|aag".split("|"),
    "disaster": "flood|बाढ़|बाढ|baadh|आपदा|राहत शिविर".split("|"),
    "municipal": "municipal|town hall|नगर निगम|नगरपालिका|निगम|community park".split("|"),
    "police": "police|lost property|lost-property|went missing|stolen|थाना|चौकी|चोरी|गुमशुद|खोया".split("|"),
}


def grams(s):
    return Counter(s[i:i+3] for i in range(len(s)-2))


@lru_cache(maxsize=1)
def exemplars():
    rows = (json.loads(line) for line in (DATA / "grievances.jsonl").read_text(encoding="utf8").splitlines())
    return [(r["expected"]["category"], grams(norm(r["text"]))) for r in rows]


def classify(s):
    # Character n-grams tolerate spelling and inflection. Nearest-demo similarity alone may abstain.
    counts = grams(s)
    length = math.sqrt(sum(v*v for v in counts.values())) or 1
    scores = Counter()
    for cat, terms in TERMS.items():
        scores[cat] = sum(1.4 if len(t) > 5 else 1 for t in terms if norm(t) in s)
    # Absence of a water supply in regional narratives, distinct from rising floodwater.
    if re.search(r"(?:पानी|जलापूर्ति).{0,18}(?:नहीं|नाहीं|नइखे|नाय).{0,12}(?:आ|आव|मिल)|(?:पानी|जलापूर्ति).{0,12}(?:बंद|बन्द)",s):
        scores["water"]+=2
    neighbors = []
    for cat, vector in exemplars():
        dot = sum(n * counts.get(g, 0) for g, n in vector.items())
        neighbors.append((dot/(length * (math.sqrt(sum(v*v for v in vector.values())) or 1)), cat))
    for similarity, cat in sorted(neighbors, reverse=True)[:3]:
        if similarity >= .24:
            scores[cat] += similarity * 1.4
    ranked = scores.most_common(2)
    if ranked[0][1] < .95 or ranked[0][1] - ranked[1][1] < .20:
        return "other", ["ambiguous_category"]
    return ranked[0][0], []


def deterministic(text, location_id, label=""):
    hits, flags = safety(text)
    s = norm(text)
    if hits:
        cat = hits[0][1]
        if len({h[1] for h in hits}) > 1:
            flags.append("multiple_hazards")
    else:
        cat, uncertainty = classify(s)
        flags.extend(uncertainty)
    loc = resolve(location_id, label)
    routes = desks(cat, loc)
    missing = [] if loc else ["verified_location"]
    if not routes:
        flags.append("jurisdiction_or_category_unresolved")
    disruption = re.search(r"two days|three days|[23] days|[23] din|दो दिन|तीन दिन|दू दिन|तीन दिन|teen din|do din|टोला भर|पूरी बस्ती", s)
    return Extraction(category=cat, summary=text[:350], language=language(s), urgency="P1" if hits else
                      "P2" if disruption and cat in {"power", "water"} else "P3",
                      emergency_indicators=[h[0] for h in hits], location=loc,
                      suggested_department=routes[0] if len(routes)==1 else None,
                      evidence=[h[2][:240] for h in hits][:6] or [text[:200]],
                      missing_information=missing, uncertainty=flags)


# Distinctive asset/landmark combinations, independent of any case or incident IDs.
LANDMARKS = {
    "post_office": r"post[ -]?office|डाकघर", "depot": r"depot|डिपो",
    "library": r"library|पुस्तकालय", "school": r"school|स्कूल|पाठशाला",
    "bridge": r"bridge|पुलिया", "market": r"market|बाजार|बाज़ार|हाट",
    "clinic": r"clinic|अस्पताल", "station": r"station|स्टेशन",
}
ASSETS = {
    "pipe": r"पाइप|pipe|main line|मेन लाइन", "grate": r"grate|जाली",
    "transformer": r"transformer|ट्रांसफ", "lamp": r"streetlight|lamp|बत्ती",
    "pump": r"handpump|हैंडपंप|pump", "gate": r"gate|फाटक|गेट",
}
MARKERS = {"blue": r"blue|नील", "red": r"\bred\b|लाल", "yellow": r"yellow|पी[लय]",
           "north": r"north|उत्तर", "south": r"south|दक्षिण", "east": r"east|पूरब", "west": r"west|पश्चिम"}


def features(text, patterns):
    return {name for name, pat in patterns.items() if re.search(pat, norm(text))}


def incident_candidates(text, category, location, received, earlier):
    if not location or category == "other":
        return []
    result = {}
    report_grams = set(grams(norm(text)))
    landmarks, assets, markers = (features(text, p) for p in (LANDMARKS, ASSETS, MARKERS))
    for row in earlier:
        if row["location_id"] != location or row["category"] != category or abs(received-row["received"]) > 72*3600:
            continue
        prior = row["text"]
        common_land = landmarks & features(prior, LANDMARKS)
        common_assets = assets & features(prior, ASSETS)
        prior_markers = features(prior, MARKERS)
        if not common_land or not (common_assets - {"gate"}) or not markers.intersection(prior_markers) or markers != prior_markers:
            continue
        prior_grams = set(grams(norm(prior)))
        similarity = len(report_grams & prior_grams) / max(1, len(report_grams | prior_grams))
        candidate = {"incident_id":row["incident_id"],"evidence_ref":"report:"+row["id"],
                     "shared_features":sorted(common_land | common_assets | markers),"text_similarity":round(similarity,4)}
        best=result.get(row["incident_id"])
        if best is None or candidate["text_similarity"]>best["text_similarity"]:
            result[row["incident_id"]]=candidate
    return sorted(result.values(),key=lambda c:(-c["text_similarity"],c["incident_id"]))[:5]
