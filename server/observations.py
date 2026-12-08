"""Conservative source excerpts and citizen-selected positions for human review."""
import math
import re

PEOPLE=re.compile(r"\b(?:[0-9०-९]{1,3}|one|two|three|four|five|एक|दो|तीन|चार|पाँच)\s+(?:people|passengers?|persons?|residents?|children|workers?|लोग|यात्री|बच्चे|मजदूर)(?![\w\u0900-\u097f])",re.I)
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

def affected_count(text):
    """One conservative reported count; avoid summing overlapping witness observations."""
    values=[]
    words={"one":1,"two":2,"three":3,"four":4,"five":5,"एक":1,"दो":2,"तीन":3,"चार":4,"पाँच":5}
    for clause in CLAUSE.findall(text):
        if re.search(r"unknown|unclear|not sure|no evidence|did not|unconfirmed|शायद|पता नहीं",clause,re.I):continue
        for match in PEOPLE.finditer(clause):
            number=match.group(0).split()[0].lower()
            if number.isdecimal():values.append(int(number))
            elif number in words:values.append(words[number])
    return values[0] if values and len(set(values))==1 else None

DURATION=re.compile(r"(?:[\d०-९]+|one|two|three|four|five|एक|दो|तीन|चार|पाँच|teen|do|char)\s*(?:days?|hours?|weeks?|months?|दिन|घंटे|सप्ताह|महीने|din|hafte)|yesterday|since morning|कल से|सुबह से",re.I)

def duration(text):
    match=DURATION.search(text)
    return match.group() if match else None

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
