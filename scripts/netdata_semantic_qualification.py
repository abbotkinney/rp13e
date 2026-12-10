"""Build a machine-class and triple-index interview report from Netdata MCP evidence."""
import argparse, json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from rp13e_semantic_registry import interview_report

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input",required=True,type=Path)
    p.add_argument("--receiver-report",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    source=json.loads(a.input.read_text())
    receiver=json.loads(a.receiver_report.read_text())
    report=interview_report(source,receiver)
    a.output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:report[k] for k in ("machine_class","service_class","tool_count",
      "observation_count","capability_status_counts","reverse_lookup_examples")},indent=2))
if __name__=="__main__": main()
