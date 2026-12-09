"""Fetch real recruiting clinical studies from ClinicalTrials.gov API v2."""
import json, time
from pathlib import Path
import requests

API_URL = "https://clinicaltrials.gov/api/v2/studies"
OUT = Path("data/trials.json")
PAGE_SIZE, TARGET_TRIALS, MAX_RETRIES = 100, 500, 5

def get_json(params):
    for attempt in range(MAX_RETRIES):
        try:
            response = requests.get(API_URL, params=params, timeout=60)
            if response.status_code == 429:
                time.sleep(min(int(response.headers.get("Retry-After", 2**attempt)),60))
                continue
            response.raise_for_status()
            return response.json()
        except requests.RequestException:
            if attempt == MAX_RETRIES-1: raise
            time.sleep(min(2**attempt,30))
    raise RuntimeError("ClinicalTrials.gov request failed after retries")

def clean_list(value):
    return [str(x).strip() for x in (value or []) if x is not None and str(x).strip()]

def parse_study(study):
    p=study.get("protocolSection",{})
    ident=p.get("identificationModule",{}); status=p.get("statusModule",{})
    design=p.get("designModule",{}); desc=p.get("descriptionModule",{})
    cond=p.get("conditionsModule",{}); arms=p.get("armsInterventionsModule",{})
    sponsor=p.get("sponsorCollaboratorsModule",{}); elig=p.get("eligibilityModule",{})
    locmod=p.get("contactsLocationsModule",{})
    locations=[]
    for loc in locmod.get("locations",[]) or []:
        parts=[loc.get(k) for k in ("facility","city","state","country")]
        value=", ".join(str(x) for x in parts if x)
        if value: locations.append(value)
    interventions=[x.get("name") for x in arms.get("interventions",[]) or [] if x.get("name")]
    return {
      "nct_id":ident.get("nctId"),
      "title":ident.get("briefTitle") or ident.get("officialTitle") or "Untitled study",
      "brief_summary":desc.get("briefSummary",""),
      "detailed_description":desc.get("detailedDescription",""),
      "status":status.get("overallStatus",""),
      "conditions":clean_list(cond.get("conditions")),
      "interventions":clean_list(interventions),
      "locations":clean_list(locations),
      "sponsor":(sponsor.get("leadSponsor") or {}).get("name",""),
      "phase":clean_list(design.get("phases")),
      "eligibility_criteria":elig.get("eligibilityCriteria",""),
      "minimum_age":elig.get("minimumAge",""),
      "maximum_age":elig.get("maximumAge",""),
      "sex":elig.get("sex",""),
      "healthy_volunteers":str(elig.get("healthyVolunteers",""))
    }

def main():
    OUT.parent.mkdir(parents=True,exist_ok=True)
    studies,token,seen=[],None,set()
    while len(studies)<TARGET_TRIALS:
        params={"format":"json","pageSize":PAGE_SIZE,"filter.overallStatus":"RECRUITING"}
        if token: params["pageToken"]=token
        payload=get_json(params)
        for raw in payload.get("studies",[]):
            item=parse_study(raw)
            if item["nct_id"] and item["nct_id"] not in seen:
                seen.add(item["nct_id"]); studies.append(item)
        print(f"Fetched {len(studies)} unique recruiting trials...")
        token=payload.get("nextPageToken")
        if not token or not payload.get("studies"): break
        time.sleep(.25)
    OUT.write_text(json.dumps(studies,ensure_ascii=False,indent=2),encoding="utf-8")
    count=sum(bool(x["eligibility_criteria"].strip()) for x in studies)
    print(f"Saved {len(studies)} studies to {OUT}; {count} have eligibility criteria.")
    if len(studies)<TARGET_TRIALS: print("Notice: fewer than 500 records were returned by the API.")
if __name__=="__main__": main()
