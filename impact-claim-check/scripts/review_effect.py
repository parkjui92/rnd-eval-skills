"""Build a reviewer worksheet from policy-did records. Never approve causality."""
import argparse
import json
import math
from pathlib import Path
import re


def worksheet(record):
    if record.get("schema") != "policy-did/evaluation@1":
        raise ValueError("policy-did/evaluation@1 형식 필요")
    state, gate = record["state"], record["gate_status"]
    if not all(re.fullmatch("[0-9a-f]{16}", record[k]) for k in ("design_sha","data_sha")):
        raise ValueError("설계·자료 해시 누락")
    if state not in ("blocked","design_only","incomplete","estimated") or gate not in ("PASS","WARN","FAIL"):
        raise ValueError("판정 코드 확인 필요")
    if (state == "blocked") != (gate == "FAIL"):
        raise ValueError("설계 판정 불일치")
    reasons = record["reasons"]
    if (any(x["severity"] == "FAIL" for x in reasons) != (gate == "FAIL") or
            (gate != "FAIL" and any(x["severity"] == "WARN" for x in reasons) != (gate == "WARN"))):
        raise ValueError("제한 사유와 설계 판정 불일치")
    estimate = record["estimate"]
    expected = "hold"
    if state == "estimated":
        if not all(type(estimate[k]) in (int,float) and math.isfinite(estimate[k])
                   for k in ("att","se")) or estimate["se"] < 0:
            raise ValueError("추정치·표준오차 확인 필요")
        expected = "review_with_limits" if gate == "WARN" else "review"
    elif estimate is not None:
        raise ValueError("설계 보류 또는 미추정 상태에 수치가 남아 있음")
    if record["causal_claim"] != expected:
        raise ValueError("인과 표현 판정 불일치")
    fields = ("design_sha","data_sha","method","outcome","log_outcome","comparison","gate_status",
              "state","reasons","estimate")
    return {**{k:record[k] for k in fields}, "인과 표현": "보류" if expected == "hold" else "연구자 검토 필요",
            "확인할 사항": ["대상·시점·결과변수와 단위", "비교군 선정과 식별 가정", "경고·대안 설명과 민감도"],
            "검토자": None, "인과 표현 채택 또는 보류 사유": None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evaluation",type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.evaluation.read_text(encoding="utf-8"))
        rows = [worksheet(r) for r in (data if isinstance(data,list) else [data])]
        if not rows:
            raise ValueError("빈 입력")
        print(json.dumps(rows,ensure_ascii=False,indent=2,allow_nan=False))
    except (ValueError,KeyError,TypeError,AttributeError,OSError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
