"""Check published achievement rates and flag repeated indicator values across programs."""
import argparse
from collections import defaultdict
import csv
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import hashlib
import json
from pathlib import Path
from compare import compare

HERE = Path(__file__).resolve().parent
CSV = HERE.parent/"examples/mss-2026.csv"
PDF_SHA = "01797209eb4cdf2f9ca846807588fdc63911f1257836b8e83621906afb71b0df"


def check_pdf(pdf, rows):
    import fitz
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("2026년 중기부 1권 기준판과 다른 PDF")
    with fitz.open(pdf) as doc:
        for r in rows:
            title = doc[int(r["start"])+11].get_text()
            page = doc[int(r["page"])+11]
            merged = "".join(page.get_text().split())
            if (r["code"] not in title or "".join(r["program"].split()) not in "".join(title.split())
                    or "".join(r["indicator"].split()) not in merged):
                raise ValueError("사업 또는 지표 불일치 "+r["code"])
            # This edition only. The centre of the 2024 column is x=244pt.
            col = sorted((w[1],w[4]) for w in page.get_text("words") if 240<(w[0]+w[2])/2<248)
            y, = [y for y,t in col if t==r["year"]]
            numbers = [t for pos,t in col if pos>y and t.replace(".","",1).isdigit()]
            if numbers[:3] != [r[k] for k in ("target","actual","reported")]:
                raise ValueError("연도 열 또는 수치 불일치 "+r["code"])


def audit(rows):
    groups = defaultdict(set)
    seen = set()
    out = []
    for r in rows:
        code = r["code"]
        key = (code,r["indicator"],r["year"])
        if key in seen or not all(v.strip() for v in key):
            raise ValueError("중복 또는 식별 불가")
        seen.add(key)
        entry = dict(r,calculated=None,verdict="유보",repeat=None)
        out.append(entry)
        try:
            target, actual, reported = (Decimal(r[k]) for k in ("target","actual","reported"))
            if not all(v.is_finite() for v in (target,actual,reported)) or target<=0:
                continue
            calc = (actual*100/target).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP)
        except (InvalidOperation,ValueError):
            continue
        data = {"사업":code,"지표":r["indicator"],"요약위치":r["page"]+"쪽 달성도",
                "근거위치":r["page"]+"쪽 실적/목표","요약값":str(reported)+"%","근거값":str(calc)+"%"}
        for side in ("요약","근거"):
            data.update({side+"기준":"비율",side+"기간":r["year"],side+"대상":code,side+"분모":str(target)})
        entry.update(calculated=str(calc),verdict=compare(data)[0])
        groups[(r["indicator"],r["year"],target,actual,reported)].add(code)
    for r in out:
        if r["calculated"] is not None:
            r["repeat"] = len(groups[(r["indicator"],r["year"],Decimal(r["target"]),
                                      Decimal(r["actual"]),Decimal(r["reported"]))])
    return out


if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pdf",type=Path,help="중기부 사업설명자료 1권 원문 대조 (PyMuPDF 필요)")
    ap.add_argument("--csv",type=Path,default=CSV)
    args = ap.parse_args()
    with args.csv.open(encoding="utf-8-sig",newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        ap.error("빈 입력")
    if args.pdf:
        check_pdf(args.pdf,rows)
    print(json.dumps(dict(pdf_checked=bool(args.pdf),results=audit(rows)),ensure_ascii=False,indent=2))
