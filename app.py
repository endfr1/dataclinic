import csv
import hashlib
import json
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from clinic import Audit, read_csv

from html import escape
from insights import ask, pdf_report, score

st.set_page_config(page_title="DataClinic · Quality report", page_icon="✚", layout="wide")
st.html("""
<style>
.stMainBlockContainer{max-width:1150px;padding:3rem 4vw}
[data-testid="stHeader"]{height:2rem;background:transparent}
[data-testid="stMetric"]{padding:12px 18px;border:1px solid #dbe5e5;border-radius:12px;background:white}
[data-testid="stMetricValue"]{font-weight:630;letter-spacing:-1px}
.dc{display:flex;align-items:center;gap:10px;font:bold 22px Arial;letter-spacing:-.8px}
.dc i{background:#006858;color:white;font:700 27px Arial;border-radius:10px;width:37px;text-align:center;line-height:37px}
.dc small{margin-left:auto;font:600 11px monospace;letter-spacing:1px;color:#006858}
.band{background:#102e38;color:white;border-radius:18px;display:flex;align-items:center;gap:24px;padding:24px 30px;flex-wrap:wrap}
.band strong{font:600 30px Arial;display:block;overflow-wrap:anywhere;margin:9px 0}
.band small{font:600 11px monospace;color:#9dead3;letter-spacing:1px}
.ring{border-radius:50%;width:112px;height:112px;display:grid;place-items:center}
.ring b{display:grid;place-items:center;background:#102e38;width:94px;height:94px;border-radius:50%;font:600 30px Arial}
.band aside{margin-left:auto;font:14px Arial;max-width:210px;line-height:1.5}
@media(max-width:680px){.band{padding:18px;gap:12px}.band aside{margin:0}.ring{zoom:.75}.band strong{font-size:21px}}
</style>
<div class="dc"><i>+</i> DataClinic <small>QUALITY LAB &nbsp; / &nbsp; 2.0</small></div>
""")
with st.expander("Open a CSV file", icon=":material/upload_file:"):
    file = st.file_uploader("Choose a CSV", type=["csv","tsv"], label_visibility="collapsed")
    a,b = st.columns(2)
    sep = a.selectbox("Delimiter", ["Auto","Comma","Semicolon","Tab","Pipe"])
    enc = b.selectbox("Encoding", ["utf-8-sig", "cp1251", "cp1252"])
    st.caption("Local processing · 10 MB · 150 columns · 500,000 cells. Remove your upload to restore the sample.")
data = file.getvalue() if file else Path(__file__).with_name("orders.csv").read_bytes()
name = file.name if file else "orders.csv"
key = hashlib.sha256(data).hexdigest()+sep+enc
try:
    df = read_csv(data, dict(Comma=",", Semicolon=";", Tab="\t", Pipe="|").get(sep) if file else None,
                  enc if file else "utf-8-sig")
except (ValueError, csv.Error) as error:
    st.error(f"Could not read this file. {error} Try another delimiter or encoding.")
    st.stop()
audit = Audit(df)
st.html(f"""<div class="band">
<div class="ring" style="background:conic-gradient(#7de4be {score(audit)}%,#37535a 0)"><b>{score(audit):g}</b></div>
<div style="min-width:0;flex:1"><small>{"YOUR DATA" if file else "SAMPLE DATA"} / QUALITY SCORE</small>
<strong>{escape(name)}</strong>{len(df):,} rows &nbsp; &middot; &nbsp; {len(df.columns)} columns</div>
<aside><small>{audit.review.sum():,} ROWS TO REVIEW</small><br>Score = percentage of rows with no flags. Each row counts once.</aside></div>""")
for container,(label,n) in zip(st.columns(4),audit.counts().items()):
    container.metric(label, f"{n:,}")

summary, inspect, relations, ai, fixes = st.tabs(["Overview","Flagged rows","Correlations","AI insights","Clean & export"])
with summary:
    st.subheader("Issues by column", anchor=False)
    bars = audit.profile[["Missing","Type conflicts","Outliers"]]
    bars = bars.loc[bars.sum(axis=1).sort_values(ascending=False).index]
    bars = bars[bars.sum(axis=1)>0].head(12)
    if bars.empty:
        st.success("No missing cells, numeric conflicts or outliers detected.")
    else:
        fig = go.Figure()
        for field,color in zip(bars,["#008774","#ef9951","#7863bb"]):
            fig.add_bar(y=bars.index, x=bars[field], orientation="h", name=field, marker_color=color,
                        hovertemplate="%{y} · %{x}<extra>"+field+"</extra>")
        fig.update_layout(barmode="stack", height=110+36*len(bars), bargap=.47,
                          margin=dict(t=5,b=15,l=0,r=20), legend=dict(orientation="h", y=1.24),
                          yaxis=dict(autorange="reversed",type="category"),xaxis=dict(gridcolor="#e6efed"))
        st.plotly_chart(fig,config={"displayModeBar":False})
    st.caption("Up to 12 most affected columns. Duplicate rows are counted separately.")
    st.dataframe(audit.profile, width="stretch")
    with st.expander("How checks work"):
        st.write("Blank or whitespace-only cells count as missing. Duplicate counts exclude the first occurrence. "
                 "A field is numeric if at least 80% of nonblank values parse as finite numbers. Leading-zero codes stay text. "
                 "Outliers fall beyond Q1 − 1.5 × IQR or Q3 + 1.5 × IQR with at least four numbers. Flags are signals for review.")
with inspect:
    options = {"All flagged":audit.review, "Missing":audit.blank.any(axis=1), "Duplicates":audit.duplicates,
               "Type conflicts":audit.invalid.any(axis=1), "Outliers":audit.outliers.any(axis=1)}
    choice = st.selectbox("Show rows",list(options))
    subset = df.loc[options[choice]].copy()
    subset.index += 1
    st.caption(f"{len(subset):,} matches · original row numbers start at 1 after the header.")
    st.dataframe(subset,width="stretch")
    st.download_button("Download flagged rows",subset.to_csv(index=False).encode("utf-8-sig"),"flagged.csv","text/csv")
with relations:
    fields = list(audit.numbers)
    if len(fields)<2:
        st.info("At least two numeric fields are needed.")
    else:
        selected = st.multiselect("Numeric fields",fields,fields[:8],max_selections=12,key="corr"+key)
        if len(selected)>=2:
            matrix = audit.corr.loc[selected,selected]
            fig = go.Figure(go.Heatmap(z=matrix.values,x=selected,y=selected,zmin=-1,zmax=1,
                colorscale=["#7b58ae","#f6f7f7","#007765"],texttemplate="%{z:.2f}",xgap=2,ygap=2))
            fig.update_layout(height=450,margin=dict(t=10,b=5,l=0,r=10),yaxis_autorange="reversed")
            st.plotly_chart(fig)
            st.caption("Pearson correlation · at least three paired numbers. Constant columns have undefined correlations.")
with ai:
    st.subheader("Local review with Qwen")
    st.caption("Only aggregate counts and the score go to Ollama. The prompt excludes cell values, file names and column names.")
    model = st.selectbox("Ollama model",["qwen3.5:4b-q4_K_M","qwen3.5:9b-q4_K_M"])
    if st.button("Generate recommendations",type="primary"):
        with st.spinner("Asking Qwen locally…"):
            try:
                st.session_state.review_text = (key,model,ask(audit,model))
            except (OSError,ValueError,KeyError,TypeError):
                st.error("Start Ollama with the selected model installed and try again. The audit and exports work offline.")
    if st.session_state.get("review_text",())[:2] == (key,model):
        st.text(st.session_state.review_text[2])
        st.caption("AI-generated suggestions. Verify them before making edits.")
with fixes:
    st.subheader("Preview changes",anchor=False)
    trim = st.checkbox("Trim surrounding spaces",key="trim"+key)
    drop = st.checkbox("Remove duplicate rows, keeping the first",key="drop"+key)
    fill = st.multiselect("Fill missing numbers with the column median", list(audit.numbers),key="fill"+key)
    cleaned = audit.clean(drop,trim,fill)
    after = Audit(cleaned)
    st.subheader(f"Before {score(audit):g} → After {score(after):g} / 100")
    chart = go.Figure()
    for label, obj, color in [("Before",audit,"#596b89"),("After",after,"#007765")]:
        chart.add_bar(name=label,x=list(obj.counts()),y=list(obj.counts().values()),marker_color=color,text=list(obj.counts().values()),textposition="outside",cliponaxis=False)
    chart.update_layout(barmode="group",height=270,margin=dict(t=32,b=0,l=5,r=5))
    st.plotly_chart(chart)
    rules = (["Trim spaces"] if trim else []) + (["Remove duplicates"] if drop else []) + ([f"Median fill ({len(fill)} fields)"] if fill else [])
    st.download_button("Download PDF report",pdf_report(audit,after,rules),"DataClinic-report.pdf","application/pdf")
    before = df.loc[cleaned.index]
    changed = (before.fillna("") != cleaned.fillna(""))
    st.write(f"**{len(df)-len(cleaned)}** rows removed   ·   **{changed.sum().sum()}** cells edited   ·   **{len(cleaned)}** rows remaining")
    if changed.any().any():
        edits = changed.stack()
        edits = edits[edits].index[:100]
        st.dataframe([{"Row":int(i)+1,"Field":c,"Before":before.at[i,c],"After":cleaned.at[i,c]} for i,c in edits],
                     hide_index=True,width="stretch")
        st.caption("First 100 cell edits. Outliers and type conflicts are never automatically replaced.")
    if len(df)>len(cleaned):
        with st.expander("Removed rows"):
            removed = df.drop(cleaned.index)
            removed.index += 1
            st.dataframe(removed)
    st.dataframe(cleaned.head(100), hide_index=True,width="stretch")
    report = dict(original_score=score(audit), preview_score=score(after),file=name, original_rows=len(df), remaining_rows=len(cleaned),before=audit.counts(),
                  after=after.counts(), rules=dict(trim=trim,deduplicate=drop,median=fill),
                  profile=json.loads(audit.profile.to_json(orient="index")),
                  correlations=json.loads(audit.corr.to_json()))
    a,b=st.columns(2)
    a.download_button("Download cleaned CSV",cleaned.to_csv(index=False).encode("utf-8-sig"),"cleaned.csv","text/csv",type="primary")
    b.download_button("Download audit report",json.dumps(report,indent=2,ensure_ascii=False),"report.json","application/json")
    st.caption("CSV exports preserve input text, including formulas. Only open trusted files in spreadsheet software.")
