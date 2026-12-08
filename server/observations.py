"""Conservative source excerpts and citizen-selected positions for human review."""
import math
import re

PEOPLE=re.compile(r"\b(?:[0-9०-९]{1,3}|one|two|three|four|five|एक|दो|तीन|चार|पाँच)\s+(?:people|passengers?|persons?|residents?|children|workers?|लोग|यात्री|बच्चे|मजदूर)\b",re.I)
INJURY=re.compile(r"bleed\w*|injur\w*|wound\w*|unconscious|breath\w*|चोट|घायल|खून|बेहोश|सांस|साँस|saans|behosh",re.I)
CLAUSE=re.compile(r"[^.!?।;\n]+")

def reports(text):
    counts=[]
    injuries=[]
    for clause in CLAUSE.findall(text):
        quote=clause.strip()
        if not quote:continue
        if PEOPLE.search(quote):counts.append(quote[:400])
        if INJURY.search(quote):injuries.append(quote[:400])
    return {"people_affected_evidence":counts[:5],"injury_observations":injuries[:5]}

def pin(label):
    m=re.search(r"GPS\s+(-?\d{1,3}(?:\.\d+)?),\s*(-?\d{1,3}(?:\.\d+)?)(?: \(reported accuracy ±(\d+) m\))?",label)
    if not m:return None
    lat,lon=map(float,m.group(1,2))
    if abs(lat)>90 or abs(lon)>180:return None
    return {"lat":lat,"lon":lon,"accuracy_m":int(m[3]) if m[3] else None}

def distance(a,b):
    lat1,lon1,lat2,lon2=map(math.radians,(a["lat"],a["lon"],b["lat"],b["lon"]))
    x=math.sin((lat2-lat1)/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return round(12742000*math.asin(math.sqrt(min(1,x))))
