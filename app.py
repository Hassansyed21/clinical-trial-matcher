import streamlit as st
from dotenv import load_dotenv
from matcher import TrialMatcher
from eligibility import EligibilityEvaluator

load_dotenv()
st.set_page_config(page_title="AI Clinical Trial Matcher", page_icon="🧬", layout="wide")
st.markdown("""
<style>
.block-container{max-width:1180px;padding-top:2rem;padding-bottom:2rem}
.hero{padding:1.35rem 1.5rem;border-radius:18px;background:linear-gradient(120deg,#eaf5f4,#eef3ff);border:1px solid #dce9ed;margin-bottom:1.2rem}
.hero h1{margin:0;color:#143b4a;font-size:2rem}.hero p{margin:.45rem 0 0;color:#42616d}
.trial-card{border:1px solid #dfe7eb;border-radius:15px;padding:1.1rem 1.2rem;margin:.6rem 0 1rem;background:var(--secondary-background-color)}
.small-muted{color:#71818a;font-size:.88rem}.verdict{font-weight:700;letter-spacing:.02em}
</style>
""", unsafe_allow_html=True)
st.markdown('<div class="hero"><h1>🧬 AI Clinical Trial Matcher</h1><p>Discover recruiting studies and review patient-specific eligibility criteria.</p></div>', unsafe_allow_html=True)

@st.cache_resource(show_spinner=False)
def get_matcher():
    return TrialMatcher()

@st.cache_resource(show_spinner=False)
def get_evaluator():
    return EligibilityEvaluator()

EXAMPLE = ("42-year-old man with type 2 diabetes for 6 years, taking metformin 2000 mg/day. "
           "HbA1c is 8.9%. No known history of heart failure. No known drug allergies.")

with st.sidebar:
    st.subheader("Patient profile")
    if st.button("Use example profile", use_container_width=True):
        st.session_state["patient_profile"] = EXAMPLE
    profile = st.text_area("Describe the patient in plain English", key="patient_profile", height=230,
        placeholder="Include age, sex, diagnosis, disease duration, medications, lab values, relevant history...")
    st.caption("Only include information you are authorized to use. Avoid names, contact details and direct identifiers.")
    find = st.button("🔎 Find Matching Trials", type="primary", use_container_width=True)
    st.divider()
    st.caption("Data source: ClinicalTrials.gov API v2")
    st.caption("Research aid only; not a clinical eligibility determination.")

if find:
    if not profile.strip():
        st.warning("Enter a patient profile to start.")
    else:
        try:
            with st.spinner("Embedding patient profile and searching the vector database..."):
                candidates = get_matcher().find_matches(profile, top_k=20)
            if not candidates:
                st.error("No indexed trials found. Run python fetch_trials.py and python embed_trials.py.")
            else:
                progress = st.progress(0, text=f"Checking eligibility for {len(candidates)} trials...")
                evaluated = get_evaluator().evaluate_many(
                    profile, candidates,
                    progress_callback=lambda done,total: progress.progress(done/total, text=f"Checking eligibility: {done}/{total}")
                )
                progress.empty()
                evaluated.sort(key=lambda x: (
                    {"LIKELY ELIGIBLE":0,"POSSIBLE MATCH":1,"UNLIKELY":2}.get(x["eligibility"]["overall_verdict"],3),
                    -x["eligibility"]["total_met"], -x["similarity"]))
                likely = sum(x["eligibility"]["overall_verdict"]=="LIKELY ELIGIBLE" for x in evaluated)
                possible = sum(x["eligibility"]["overall_verdict"]=="POSSIBLE MATCH" for x in evaluated)
                unlikely = sum(x["eligibility"]["overall_verdict"]=="UNLIKELY" for x in evaluated)
                st.session_state["results"] = evaluated
                st.session_state["stats"] = (len(evaluated),likely,possible,unlikely)
        except Exception as exc:
            st.error(f"Could not complete matching: {exc}")
            st.info("Check dependencies and ensure trial ingestion and embedding have completed.")

if "results" in st.session_state:
    total,likely,possible,unlikely = st.session_state["stats"]
    cols = st.columns(4)
    for col,label,value in zip(cols,["Trials screened","Likely eligible","Possible match","Unlikely"],[total,likely,possible,unlikely]):
        col.metric(label,value)
    st.markdown("### Matching recruiting trials")
    st.caption("Ranked by eligibility assessment, then semantic similarity. Similarity is not an eligibility probability.")
    for item in st.session_state["results"]:
        trial,result = item["trial"],item["eligibility"]
        verdict = result["overall_verdict"]
        color = {"LIKELY ELIGIBLE":"#16835d","POSSIBLE MATCH":"#a87509","UNLIKELY":"#b54747"}.get(verdict,"#657580")
        met,failed,unknown = result["total_met"],result["total_failed"],result["total_unknown"]
        total_rules = met+failed+unknown
        pct = met/total_rules*100 if total_rules else 0
        nct = trial.get("nct_id","")
        url = f"https://clinicaltrials.gov/study/{nct}"
        conditions = ", ".join(trial.get("conditions") or []) or "Not reported"
        locations = trial.get("locations") or []
        location_text = "; ".join(locations[:4]) if locations else "Locations not listed"
        phase = ", ".join(trial.get("phase") or []) or "Not specified"
        st.markdown(f"""
        <div class="trial-card">
          <div style="display:flex;justify-content:space-between;gap:1rem;align-items:flex-start;flex-wrap:wrap">
            <div style="flex:1;min-width:240px"><h3 style="margin:0 0 .35rem">{trial.get('title','Untitled trial')}</h3>
            <div class="small-muted"><a href="{url}" target="_blank">{nct}</a> · {trial.get('status','Status not reported')}</div></div>
            <span class="verdict" style="color:{color}">{verdict}</span>
          </div>
          <p style="margin:.8rem 0 .35rem"><b>Conditions:</b> {conditions}</p>
          <p style="margin:.2rem 0 .35rem"><b>Phase:</b> {phase} &nbsp; <b>Semantic similarity:</b> {item['similarity']:.3f}</p>
          <p style="margin:.2rem 0 .7rem"><b>Locations:</b> {location_text}</p>
          <div style="display:flex;justify-content:space-between"><b>Criteria assessment</b><span>{met}/{total_rules} met · {failed} failed · {unknown} unknown</span></div>
          <div style="height:9px;background:#dfe7eb;border-radius:9px;overflow:hidden;margin-top:6px"><div style="height:9px;width:{pct:.1f}%;background:#239b78;border-radius:9px"></div></div>
        </div>""", unsafe_allow_html=True)
        with st.expander("View eligibility reasoning"):
            st.write(result.get("summary",""))
            for rule in result.get("rules",[]):
                status = rule.get("status","UNKNOWN")
                icon = {"MET":"🟢","FAIL":"🔴","UNKNOWN":"🟡"}.get(status,"⚪")
                st.markdown(f"{icon} **{status}** — {rule.get('rule_text','')}")
                st.caption(rule.get("reason",""))
            with st.expander("Trial record details"):
                st.write("**Brief summary**")
                st.write(trial.get("brief_summary") or "Not provided.")
                st.write("**Sponsor:** "+(trial.get("sponsor") or "Not reported"))
                st.write("**Interventions:** "+(", ".join(trial.get("interventions") or []) or "Not reported"))
                st.write("**Age range:** "+f"{trial.get('minimum_age') or 'Not specified'} – {trial.get('maximum_age') or 'Not specified'}")
                st.write("**Sex:** "+(trial.get("sex") or "Not specified"))
                st.write("**Healthy volunteers:** "+(trial.get("healthy_volunteers") or "Not specified"))
                st.write("**Eligibility criteria**")
                st.text(trial.get("eligibility_criteria") or "Not provided.")

st.divider()
st.caption("For informational purposes only. Not medical advice. Always consult a doctor. Trial status and eligibility can change; verify details with the study team and official ClinicalTrials.gov record.")
