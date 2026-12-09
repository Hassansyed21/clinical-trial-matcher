"""OpenAI-based rule-by-rule eligibility assessment with conservative fallback."""
import json, os, re
from concurrent.futures import ThreadPoolExecutor,as_completed
from dotenv import load_dotenv
load_dotenv()

SYSTEM_PROMPT="""You are a careful clinical trial eligibility assistant. Do NOT give medical advice.
Evaluate only the supplied patient profile against the supplied trial criteria. Do not infer missing facts.
Split inclusion and exclusion criteria into atomic testable rules. Mark unknown facts UNKNOWN.
Return only valid JSON:
{"rules":[{"rule_text":"...","status":"MET|FAIL|UNKNOWN","reason":"one concise sentence"}],
"total_met":0,"total_failed":0,"total_unknown":0,
"overall_verdict":"LIKELY ELIGIBLE|POSSIBLE MATCH|UNLIKELY","summary":"Two concise sentences."}
Use FAIL for a known contradiction or exclusion. LIKELY ELIGIBLE only if all material criteria are MET.
POSSIBLE MATCH if no known disqualifier but at least one material rule is UNKNOWN.
UNLIKELY if any material rule FAILS. Counts must match rules. Never invent criteria."""

def summarize(rules,summary=None):
    met=sum(r["status"]=="MET" for r in rules)
    failed=sum(r["status"]=="FAIL" for r in rules)
    unknown=sum(r["status"]=="UNKNOWN" for r in rules)
    verdict="UNLIKELY" if failed else ("POSSIBLE MATCH" if unknown else "LIKELY ELIGIBLE")
    return {"rules":rules,"total_met":met,"total_failed":failed,"total_unknown":unknown,
      "overall_verdict":verdict,
      "summary":summary or f"{met} criteria MET, {failed} FAIL and {unknown} UNKNOWN. Confirm with the study team."}

def fallback_assessment(profile,criteria):
    p=profile.lower(); rules=[]
    for raw in re.split(r"[\n;]+",criteria):
        line=re.sub(r"^[\s•*\-\d.)]+","",raw).strip()
        if len(line)<8: continue
        lower=line.lower(); status="UNKNOWN"
        reason="Manual review needed; the profile does not establish this criterion reliably."
        age=re.search(r"(?:age|aged?)\s*(?:between|from)?\s*(\d{1,3})\s*(?:to|and|-)\s*(\d{1,3})",lower)
        patient_age=re.search(r"\b(\d{1,3})\s*[- ]?(?:year|yr)",p)
        if age and patient_age:
            n=int(patient_age.group(1)); lo,hi=map(int,age.groups())
            status="MET" if lo<=n<=hi else "FAIL"; reason=f"Reported age is {n}; criterion requires {lo}–{hi} years."
        elif any(x in lower for x in ["male only","men only","female only","women only"]):
            if "male" in lower and re.search(r"\b(man|male|boy)\b",p): status,reason="MET","Profile describes a male patient."
            elif "female" in lower and re.search(r"\b(woman|female|girl)\b",p): status,reason="MET","Profile describes a female patient."
            elif "male" in lower or "female" in lower: status,reason="FAIL","Reported sex appears inconsistent with criterion."
        rules.append({"rule_text":line,"status":status,"reason":reason})
    if not rules: rules=[{"rule_text":"Eligibility criteria could not be split into readable rules.","status":"UNKNOWN","reason":"Review the official criteria manually."}]
    return summarize(rules,"Keyword fallback used because OPENAI_API_KEY is not configured.")

class EligibilityEvaluator:
    def __init__(self):
        self.api_key=os.getenv("OPENAI_API_KEY","").strip()
        self.model_name=os.getenv("OPENAI_MODEL","gpt-4.1-mini").strip()
        self.client=None
        if self.api_key:
            try:
                from openai import OpenAI
                self.client=OpenAI(api_key=self.api_key)
            except Exception as exc: print(f"OpenAI client unavailable; fallback enabled: {exc}")

    def evaluate_one(self,profile,item):
        trial=item["trial"]; criteria=(trial.get("eligibility_criteria") or "").strip()
        if not criteria: result=fallback_assessment(profile,"")
        elif not self.client: result=fallback_assessment(profile,criteria)
        else:
            prompt=("PATIENT PROFILE:\n"+profile[:12000]+"\n\nTRIAL ELIGIBILITY CRITERIA:\n"+
                    criteria[:18000]+"\n\nAssess criteria and return strict JSON only.")
            try:
                response=self.client.chat.completions.create(
                  model=self.model_name,temperature=0,response_format={"type":"json_object"},
                  messages=[{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":prompt}])
                raw=response.choices[0].message.content.strip()
                raw=re.sub(r"^\u0060\u0060\u0060(?:json)?\s*|\s*\u0060\u0060\u0060$","",raw,flags=re.I)
                data=json.loads(raw); rules=[]
                for rule in data.get("rules",[]):
                    status=str(rule.get("status","UNKNOWN")).upper()
                    if status not in {"MET","FAIL","UNKNOWN"}: status="UNKNOWN"
                    rules.append({"rule_text":str(rule.get("rule_text",""))[:1500],
                      "status":status,"reason":str(rule.get("reason",""))[:1000]})
                if not rules: raise ValueError("No rules returned")
                result=summarize(rules,str(data.get("summary",""))[:1000])
            except Exception as exc:
                result=fallback_assessment(profile,criteria)
                result["summary"]="OpenAI assessment failed; conservative fallback shown. "+str(exc)[:160]
        return {"trial":trial,"similarity":item["similarity"],"eligibility":result}

    def evaluate_many(self,profile,candidates,progress_callback=None,max_workers=5):
        results=[]
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures=[pool.submit(self.evaluate_one,profile,item) for item in candidates]
            done=0
            for future in as_completed(futures):
                results.append(future.result()); done+=1
                if progress_callback: progress_callback(done,len(futures))
        return results
