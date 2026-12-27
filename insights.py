"""Aggregate-only local analysis and a portable audit sheet."""
import json
import os
from io import BytesIO
from urllib.request import Request, urlopen

from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4


def score(audit):
    return round(100 * (1 - audit.review.mean()), 1)


def summary(audit):
    return dict(rows=len(audit.df), columns=len(audit.df.columns),
                flagged_rows=int(audit.review.sum()), score=score(audit), **audit.counts())


def ask(audit, model="qwen3.5:4b-q4_K_M"):
    prompt = ("Give three brief, practical data quality recommendations in plain English. "
              "Use only these aggregate counts. Flags overlap. Never assume causes. "
              "Outliers need review, not automatic deletion. Score is percent of unflagged rows. "
              + json.dumps(summary(audit)))
    payload = dict(model=model, stream=False, think=False, options=dict(num_predict=300,temperature=0.1),
                   messages=[dict(role="user",content=prompt)])
    host = "host.docker.internal" if os.getenv("CLINIC_DOCKER") else "127.0.0.1"
    req = Request(f"http://{host}:11434/api/chat", json.dumps(payload).encode(),
                  {"Content-Type":"application/json"})
    with urlopen(req, timeout=120) as response:
        answer = json.loads(response.read())["message"]["content"].strip()
    if not answer:
        raise ValueError("Empty response")
    return answer


def pdf_report(a,b,rules):
    buf = BytesIO()
    c = Canvas(buf, pagesize=A4)
    c.setTitle("DataClinic | Quality report")
    ink,green,light = "#102e38","#006b59","#e4f3ee"

    def text(x,y,s,size=11,color=ink,bold=False):
        c.setFillColor(color)
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(x,y,str(s))

    def bar(x,y,w,h,color):
        c.setFillColor(color)
        c.rect(x,y,w,h,fill=1,stroke=0)

    bar(0,665,596,177,ink)
    text(40,797,"+  DataClinic    /    02",14,"#a0ecd2",True)
    text(39,740,"Data quality report",32,"white",True)
    text(40,701,f"{len(a.df):,} input rows     /     {len(a.df.columns)} fields     /     {len(b.df):,} output rows",12,"white")
    for x,t,audit in [(40,"ORIGINAL",a),(310,"PREVIEW",b)]:
        text(x,628,t,10,green,True)
        text(x,586,f"{score(audit):.1f} / 100",26,ink,True)
        bar(x,564,236,7,light)
        bar(x,564,2.36*score(audit),7,green)
    text(40,535,"Score measures the percentage of rows with no flags. A row can have multiple flags.",11)
    text(40,483,"Check",13,ink,True)
    text(347,483,"Before",12,ink,True)
    text(473,483,"After",12,ink,True)
    for i,(k,v) in enumerate(a.counts().items()):
        y=440-i*40
        bar(40,y+24,505,1,light)
        text(40,y,k,12)
        text(350,y,v,12)
        text(475,y,b.counts()[k],12,green,True)
    text(40,261,"Cleanup rules",16,ink,True)
    text(40,235,"  /  ".join(rules) if rules else "No edits selected. The preview matches the input.")
    text(40,185,"Review before using this dataset",15,ink,True)
    text(40,159,f"{int(b.review.sum())} rows still have flags. Check unusual values against their source.")
    text(40,138,"Median fills can change distributions. Validate them before fitting a model.")
    text(40,117,"Outliers use the 1.5 IQR rule. Numeric fields require 80% parseable values.")
    bar(40,77,505,1,light)
    text(40,52,"DATACLINIC     /     AGGREGATE REPORT",9,green,True)
    text(505,52,"1 / 1",9)
    c.save()
    return buf.getvalue()
