"""요약과 근거 표에서 전사한 같은 지표 두 값을 비교한다. Python 3.10+."""
import argparse
import csv
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

FIELDS = ("사업", "지표", "요약위치", "근거위치", "요약기간", "근거기간", "요약대상", "근거대상")
MONEY = {"원": 1, "천원": 1000, "만원": 10000, "백만원": 10**6,
         "천만원": 10**7, "억원": 10**8, "조원": 10**12}
VALUE = re.compile(r"([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)\s*(조원|억원|천만원|백만원|만원|천원|원|건|명|개|편|곳|개사|%p|%)")
UNKNOWN = {"", "-", "—", "미상", "미확인", "확인 필요", "없음", "N/A"}
BASES = {"계약", "수령", "지출", "누적", "연간", "비율", "변화", "관측", "인과"}


def parse(raw):
    normalized = re.sub(r"(?<=[천만억조])\s+원$", "원", raw.strip())
    m = VALUE.fullmatch(normalized)
    if not m:
        return None
    raw_value, unit = m.groups()
    value = Decimal(raw_value.replace(",", ""))
    if len(value.as_tuple().digits) > 15:
        return None
    if unit in MONEY:
        return value * MONEY[unit], "원"
    return value, unit


def compare(row):
    """판정은 전사된 값에 한정한다. 원문 해석과 사업 성과의 판단은 별도다."""
    missing = [f for f in FIELDS if row.get(f, "") in UNKNOWN]
    if missing:
        return "유보", "확인 필요 · " + ", ".join(missing)
    left, right = row.get("요약기준"), row.get("근거기준")
    if left not in BASES or right not in BASES:
        return "유보", "집계 기준 확인 필요"
    if "인과" in {left, right}:
        return "유보", "인과 해석은 policy-did의 비교군·설계 기록 확인 필요"
    a, b = (parse(row.get(side + "값", "")) for side in ("요약", "근거"))
    if a is None or b is None or a[1] != b[1]:
        return "유보", "수치 또는 단위 확인 필요"
    if {left, right} == {"계약", "수령"}:
        return "불일치", "계약액과 실제 수령액을 구분할 것"
    if left != right:
        return "유보", f"{left}·{right}의 산식과 기간을 먼저 대조할 것"
    if (left in {"계약", "수령", "지출"} and a[1] != "원") or (left == "비율" and a[1] != "%"):
        return "유보", "집계 기준과 단위가 맞는지 확인 필요"
    diffs = [k for k in ("기간", "대상") if row["요약"+k] != row["근거"+k]]
    denom = [row.get(side + "분모", "") for side in ("요약", "근거")]
    if a[1] in {"%", "%p"} or any(denom):
        if any(v in UNKNOWN or re.fullmatch(r"0+(?:\.0+)?", v) for v in denom):
            return "유보", "분모 확인 필요"
        if denom[0] != denom[1]:
            diffs.append("분모")
    if a[0] != b[0]:
        diffs.append("환산값")
    return ("불일치", " · ".join(diffs)) if diffs else ("일치", "입력한 범위와 환산값 일치")


def run(path):
    out, seen = [], set()
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("머리행이 없거나 열 이름이 중복됩니다")
        for raw in reader:
            if None in raw or None in raw.values():
                raise ValueError(f"{reader.line_num}행 열 수 오류")
            row = {k: v.strip() for k, v in raw.items()}
            key = row.get("id")
            if not key or key in seen:
                raise ValueError(f"{reader.line_num}행 ID 누락 또는 중복")
            seen.add(key)
            verdict, reason = compare(row)
            out.append({**row, "판정": verdict, "검토사유": reason})
    if not out:
        raise ValueError("비교할 행이 없습니다")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="불일치 또는 유보가 있으면 종료 코드 1")
    args = ap.parse_args()
    try:
        rows = run(args.csv)
    except (OSError, ValueError, csv.Error) as exc:
        ap.error(str(exc))
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        print("| ID | 요약 → 근거 | 위치 | 판정 | 검토 사유 |")
        print("|---|---|---|---|---|")
        for r in rows:
            cells = [r["id"], r.get("요약값", "")+" → "+r.get("근거값", ""),
                     r.get("요약위치", "")+" → "+r.get("근거위치", ""), r["판정"], r["검토사유"]]
            print("| " + " | ".join(" ".join(x.splitlines()).replace("|", "&#124;").replace("<", "&lt;")
                                    for x in cells) + " |")
    return int(args.strict and any(r["판정"] != "일치" for r in rows))


if __name__ == "__main__":
    sys.exit(main())
