"""Bounded clarifications selected from the actual assessment, in the citizen's chosen language."""
import re
from typing import Literal
from pydantic import BaseModel, Field
from .intelligence import norm

class Answer(BaseModel):
    key: Literal["injury","supply","extent","blockage","duration","landmark"]
    value: str = Field(min_length=1,max_length=240)

QUESTIONS={
"injury":("Is anyone injured or in immediate danger?","क्या किसी को चोट लगी है या अभी खतरा है?","Kisi ko chot lagi hai ya abhi khatra hai?","कउनो घायल अहै या अबहिन खतरा अहै?","केहू घायल बा भा अभी खतरा बा?"),
"supply":("Is the leak on a main pipe or a household connection?","रिसाव मुख्य पाइप में है या घर के कनेक्शन में?","Leak main pipeline mein hai ya ghar ke connection mein?","पानी मुख्य पाइप ते बहत अहै कि घर के नल ते?","पानी मुख्य पाइप से बहत बा कि घर के नल से?"),
"extent":("Is one light out or the entire street?","एक लाइट बंद है या पूरी सड़क की लाइटें?","Ek light band hai ya poori sadak ki?","एक बत्ती बंद अहै कि पूरी सड़क की?","एक बत्ती बंद बा कि पूरा सड़क के?"),
"blockage":("Is the road blocked or is there an immediate hazard?","क्या रास्ता बंद है या अभी कोई खतरा है?","Raasta band hai ya abhi koi khatra hai?","रस्ता बंद अहै कि अबहिन कउनो खतरा अहै?","रास्ता बंद बा कि अभी कवनो खतरा बा?"),
"duration":("When did the problem start?","समस्या कब शुरू हुई?","Dikkat kab shuru hui?","दिक्कत कब ते अहै?","दिक्कत कब से बा?"),
"landmark":("Which nearby landmark would help the desk find it?","पास की कौन सी पहचान से विभाग स्थान ढूँढ सकता है?","Paas ka kaunsa landmark jagah dhoondhne mein madad karega?","पास मा कउन निशानी अहै?","लगे कवन निशानी बा?")}
def combined(text,answers):
    return "\n".join([text,*[a.value for a in answers if a.value!="unknown"]])
def next_question(body,d):
    if len(body.answers)>=3:return None
    text=norm(combined(body.text,body.answers))
    possible=[]
    if d["emergency_indicators"]:
        if "injur" not in text and not re.search(r"घायल|चोट|बेहोश|injur|unconscious",text):possible.append("injury")
    elif d["category"]=="water" and re.search(r"leak|फूट|बह|रिस|टूट|leakage",text) and not re.search(r"main pipe|मुख्य|घर के|household",text):possible.append("supply")
    elif d["category"]=="streetlight" and not re.search(r"entire|single|one light|पूरी|एक बत्ती|एक लाइट",text):possible.append("extent")
    elif d["category"]=="road" and not re.search(r"block|closed|impassable|रास्ता बंद|जाम",text):possible.append("blockage")
    if not body.location and not re.search(r"near|beside|opposite|outside|बगल|सामने|के पास",text):possible.append("landmark")
    if not d["emergency_indicators"] and not re.search(r"दिन|घंट|सप्ताह|कल|आज|day|hour|since|yesterday|today|din|haft",text):possible.append("duration")
    answered={a.key for a in body.answers}
    key=next((q for q in possible if q not in answered),None)
    lang=body.preferred_language or d["language"]
    idx={"en":0,"hi":1,"hinglish":2,"awa":3,"bho":4}.get(lang,0)
    return {"key":key,"text":QUESTIONS[key][idx]} if key else None

