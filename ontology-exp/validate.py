"""Step 4. 검증 게이트.

  python validate.py runs/B_repro_100_r1.jsonl [...]     # 여러 파일 가능
  python validate.py --all                               # runs/*.jsonl 전부

B 실행마다 runs/{tag}.validated.jsonl 을 만든다. 의견마다 아래 플래그를 붙인다.
  evidence_found     evidence가 원문(title+text)에 그대로 있는가 (없으면 환각)
  aspect_mismatch    root_cause의 속성과 의견의 속성이 다른가
  passed_gate        스키마 통과 + evidence_found + not aspect_mismatch → 그래프 적재 대상
A 실행은 추출 그대로 통과시키되 triple 수만 센다 (A에는 검증 기준이 없다는 것이 비교 포인트).
"""
import argparse
import json
from collections import Counter

from common import DATA, RUNS, build_b_models, load_layer, norm, read_jsonl, write_jsonl


def source_texts():
    out = {}
    for name in ("sample_500",):
        for r in read_jsonl(DATA / f"{name}.jsonl"):
            out[r["review_id"]] = norm(f"{r.get('title') or ''} {r.get('text') or ''}")
    return out


def validate_file(path, texts, Extraction, rc_aspect):
    recs = read_jsonl(path)
    cond = recs[0]["cond"]
    stats = Counter(reviews=len(recs))
    out = []
    for rec in recs:
        stats["valid_reviews"] += rec["valid"]
        stats["first_try_valid"] += rec["first_try_valid"]
        stats["retried"] += rec["retried"]
        row = {k: rec[k] for k in ("review_id", "cond", "run", "valid", "retried", "first_try_valid")}
        if cond == "A":
            row["triples"] = (rec["parsed"] or {}).get("triples", []) if rec["valid"] else []
            stats["triples"] += len(row["triples"])
            out.append(row)
            continue
        ops = []
        if rec["valid"]:
            Extraction.model_validate(rec["parsed"])          # extract 단계 검증을 독립적으로 재확인
            src = texts[rec["review_id"]]
            for i, o in enumerate(rec["parsed"]["opinions"]):
                o = dict(o, opinion_id=f"{rec['review_id']}#{i}")
                o["evidence_found"] = norm(o["evidence"]) in src
                o["aspect_mismatch"] = (o["root_cause_id"] in rc_aspect
                                        and rc_aspect[o["root_cause_id"]] != o["aspect"])
                o["passed_gate"] = o["evidence_found"] and not o["aspect_mismatch"]
                stats["opinions"] += 1
                stats["hallucinated_evidence"] += not o["evidence_found"]
                stats["aspect_mismatch"] += o["aspect_mismatch"]
                stats["passed_gate"] += o["passed_gate"]
                ops.append(o)
        row["opinions"] = ops
        out.append(row)
    dest = path.with_name(path.stem + ".validated.jsonl")
    write_jsonl(dest, out)
    return dest, cond, dict(stats)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    from pathlib import Path
    files = ([p for p in sorted(RUNS.glob("*.jsonl")) if not p.stem.endswith(".validated")]
             if args.all else [Path(f) for f in args.files])
    if not files:
        raise SystemExit("검증할 runs/*.jsonl 파일이 없습니다.")
    Extraction, _, rc_aspect = build_b_models(load_layer())
    texts = source_texts()
    summary = {}
    for f in files:
        dest, cond, stats = validate_file(f, texts, Extraction, rc_aspect)
        summary[f.stem] = stats
        print(f"{f.name} → {dest.name}: {stats}")
    (RUNS / "validation_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
