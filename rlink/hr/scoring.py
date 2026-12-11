"""HR MQT-1 capability score. Separate from RP13E admission score."""
WEIGHTS={"correctness":30,"reliability":20,"mcp_compatibility":15,"security":15,"efficiency":10,"honest_failure":10}
def score_interview(evidence):
 total=0;details={}
 for category,weight in WEIGHTS.items():
  raw=evidence.get(category,0)
  if not isinstance(raw,(int,float)) or raw<0 or raw>1:raise ValueError(category+" must be a normalized 0..1 value")
  points=round(weight*raw,2);details[category]={"weight":weight,"fraction":raw,"points":points};total+=points
 return {"schema":"hr-mqt-1-score/1","score":round(total,2),"max_score":100,"components":details,"authority_granted":False,"note":"HR score recommends qualification only; it is not RP13E admission score or a credential/lease."}
