"""Step 4·6. 지표 7개 계산 + 결과표 + 검수용 파일.

  python metrics.py

입력 (없는 것은 건너뛰고 표에 '—'로 남김)
  runs/{A,B}_repro_100_r{1,2,3}.validated.jsonl   재현성 실행
  runs/B_*.validated.jsonl                         UNMAPPED 후보 수집용 (rest_400 포함)
  data/labeling/gold_labels_labeler1.csv                  gold 50건 (라벨러 1)
  data/labeling/gold_labels_labeler2_iaa10.csv            같은 10건 (라벨러 2) → 사람 간 일치율
  results/graph_{A,B}.json                         load_graph.py --run-cq 결과
출력
  results/metrics.json, results/results_table.md,
  results/disagreements_top10.md (사람 검수), results/taxonomy_candidates.md
"""
import json
import re
from collections import Counter
from itertools import combinations
from statistics import mean

import pandas as pd

from common import DATA, RESULTS, RUNS, load_layer, norm, read_jsonl
from load_graph import ident

CAUSE_REL = re.compile(r"caus|reason|due|because|issue|problem|complain|defect|fail|lead", re.I)
CAUSE_TYPE = re.compile(r"issue|problem|cause|complaint|defect|reason|flaw|concern", re.I)


def load_runs(cond, inp="repro_100"):
    out = {}
    for p in sorted(RUNS.glob(f"{cond}_{inp}_r*.validated.jsonl")):
        if "_n" in p.stem.split(".")[0].split("_r")[-1]:      # dry run(_n10) 제외
            continue
        out[p.stem.split(".")[0]] = {r["review_id"]: r for r in read_jsonl(p)}
    return out


def jaccard(a: set, b: set) -> float:
    return 1.0 if not a and not b else len(a & b) / len(a | b)


def mean_pairwise_jaccard(runs, key):
    if len(runs) < 2:
        return None, {}
    ids = set.intersection(*(set(r) for r in runs.values()))
    per_review = {rid: mean(jaccard(key(x[rid]), key(y[rid])) for x, y in combinations(runs.values(), 2))
                  for rid in ids}
    return round(mean(per_review.values()), 4), per_review


# ---------- 키 함수 ----------
b_pairs = lambda r: {(o["aspect"], o["polarity"]) for o in r.get("opinions", [])}
b_triples = lambda r: {(o["aspect"], o["polarity"], o["root_cause_id"]) for o in r.get("opinions", [])}
a_triples = lambda r: {(norm(str(t.get("subject"))), norm(str(t.get("relation"))), norm(str(t.get("object"))))
                       for t in r.get("triples", []) if isinstance(t, dict)}
a_typed = lambda r: {(norm(str(t.get("subject_type"))), norm(str(t.get("relation"))), norm(str(t.get("object_type"))))
                     for t in r.get("triples", []) if isinstance(t, dict)}


def schema_compliance_a(runs, layer):
    nodes = {n.lower() for n in layer["nodes"]}
    rels = {(s.lower(), r.upper(), o.lower()) for s, r, o in layer["relations"]}
    tot = ok_types = ok_full = 0
    for run in runs.values():
        for r in run.values():
            for t in r.get("triples", []):
                if not isinstance(t, dict):
                    continue
                tot += 1
                st, ot = str(t.get("subject_type", "")).lower(), str(t.get("object_type", "")).lower()
                rel = ident(t.get("relation"), "").upper()
                ok_types += st in nodes and ot in nodes
                ok_full += (st, rel, ot) in rels
    return {"triples": tot,
            "types_in_ontology_pct": round(100 * ok_types / tot, 1) if tot else None,
            "triple_in_ontology_pct": round(100 * ok_full / tot, 1) if tot else None}


def a_types_and_causes(runs):
    labels, rel_types, causes, per_run_labels = set(), set(), set(), []
    for run in runs.values():
        run_labels = set()
        for r in run.values():
            for t in r.get("triples", []):
                if not isinstance(t, dict):
                    continue
                for k in ("subject_type", "object_type"):
                    run_labels.add(ident(t.get(k), "Unknown"))
                rel_types.add(ident(t.get("relation"), "RELATED_TO").upper())
                if CAUSE_REL.search(str(t.get("relation", ""))) or CAUSE_TYPE.search(str(t.get("object_type", ""))):
                    causes.add(norm(str(t.get("object", ""))))
        per_run_labels.append(len(run_labels))
        labels |= run_labels
    return {"node_labels_all_runs": len(labels), "node_labels_per_run_mean": round(mean(per_run_labels), 1),
            "relation_types_all_runs": len(rel_types), "distinct_cause_names": len(causes),
            "sample_labels": sorted(labels)[:40], "sample_causes": sorted(causes)[:40]}


def unmapped_pct(runs):
    vals = []
    for run in runs.values():
        caused = [o for r in run.values() for o in r.get("opinions", [])
                  if o["polarity"] == "negative" and o["root_cause_id"] != "NONE"]
        if caused:
            vals.append(100 * sum(o["root_cause_id"] == "UNMAPPED" for o in caused) / len(caused))
    return round(mean(vals), 1) if vals else None


def load_gold(path, layer):
    if not path.exists():
        return None, []
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str).fillna("")
    problems = []
    allowed = {"aspect": set(layer["aspects"]), "polarity": set(layer["polarity"]),
               "root_cause_id": set(layer["root_causes"]) | {"UNMAPPED", "NONE"}}
    gold = {rid: [] for rid in df["review_id"].unique()}
    for i, row in df.iterrows():
        if not row["aspect"].strip():
            continue
        op = {k: row[k].strip() for k in ("aspect", "polarity", "root_cause_id", "evidence")}
        op["root_cause_id"] = op["root_cause_id"] or "NONE"
        bad = [k for k in allowed if op[k] not in allowed[k]]
        if bad:
            problems.append(f"row {i + 2}: invalid {bad} → {[op[k] for k in bad]}")
            continue
        gold[row["review_id"]].append(op)
    labeled = sum(bool(v) for v in gold.values())
    return (gold if labeled else None), problems


def prf(pred: dict, gold: dict, key):
    tp = fp = fn = 0
    for rid, g in gold.items():
        p_set, g_set = key({"opinions": pred.get(rid, [])}), key({"opinions": g})
        tp, fp, fn = tp + len(p_set & g_set), fp + len(p_set - g_set), fn + len(g_set - p_set)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}


def accuracy_b(runs, gold):
    levels = {"aspect": lambda r: {o["aspect"] for o in r["opinions"]},
              "aspect+polarity": b_pairs, "aspect+polarity+cause": b_triples}
    out = {}
    for name, key in levels.items():
        per_run = [prf({rid: run[rid]["opinions"] for rid in gold if rid in run}, gold, key) for run in runs.values()]
        out[name] = {m: round(mean(x[m] for x in per_run), 3) for m in ("precision", "recall", "f1")}
    return out


def split_rate(runs, gold):
    mixed = [rid for rid, ops in gold.items() if {"positive", "negative"} <= {o["polarity"] for o in ops}]
    if not mixed:
        return None, 0
    rates = [100 * sum({"positive", "negative"} <= {o["polarity"] for o in run[rid]["opinions"]}
                       for rid in mixed if rid in run) / len(mixed) for run in runs.values()]
    return round(mean(rates), 1), len(mixed)


def tokens_time(cond):
    metas = [json.loads(p.read_text()) for p in RUNS.glob(f"{cond}_*.meta.json") if "_n" not in p.stem.split("_r")[-1]]
    if not metas:
        return None
    return {"runs": len(metas), "calls": sum(m["calls"] for m in metas),
            "failed_calls": sum(m["failed_calls"] for m in metas),
            "input_tokens": sum(m["tokens"]["input"] + m["tokens"]["cache_read"] + m["tokens"]["cache_write"] for m in metas),
            "output_tokens": sum(m["tokens"]["output"] for m in metas),
            "wall_time_min": round(sum(m["wall_time_s"] for m in metas) / 60, 1),
            "layer_sha": sorted({m["layer_sha"] for m in metas}), "models": sorted({m["model"] for m in metas})}


def write_disagreements(per_review, runs_b, reviews):
    worst = sorted(per_review.items(), key=lambda kv: kv[1])[:10]
    lines = ["# 불일치 상위 10건 (조건 B, 재현성 실행 간 Jaccard 최저)", "",
             "각 건을 읽고 `분류` 칸에 ① 리뷰 자체가 모호 ② 양식·목록 부족 ③ AI 오류 중 하나를 적으세요.", ""]
    for rid, j in worst:
        r = reviews[rid]
        lines += [f"## {rid}  (Jaccard {j:.2f}, 별점 {r['rating']})", "",
                  f"> **{r['title']}** — {r['text'][:800]}", ""]
        for tag, run in runs_b.items():
            ops = run[rid].get("opinions", [])
            lines.append(f"- `{tag}`: " + ("; ".join(f"{o['aspect']}/{o['polarity']}/{o['root_cause_id']}"
                                                     for o in ops) or "(의견 없음)"))
        lines += ["", "분류: ", ""]
    (RESULTS / "disagreements_top10.md").write_text("\n".join(lines), encoding="utf-8")


def write_taxonomy_candidates():
    phrases = Counter()
    for p in RUNS.glob("B_*.validated.jsonl"):
        for r in read_jsonl(p):
            for o in r.get("opinions", []):
                if o["root_cause_id"] == "UNMAPPED":
                    phrases[norm(o["cause_phrase"])] += 1
    lines = ["# UNMAPPED 원인 구절 (taxonomy 새 항목 후보 — 실험 중에는 반영하지 않음)", "",
             "3회 이상 반복된 구절이 후보입니다. 표현이 달라도 같은 원인이면 사람이 묶어 판단하세요.", "",
             "| 횟수 | 구절 | 후보(≥3) |", "| --- | --- | --- |"]
    lines += [f"| {c} | {ph} | {'✔' if c >= 3 else ''} |" for ph, c in phrases.most_common()]
    (RESULTS / "taxonomy_candidates.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return sum(c >= 3 for c in phrases.values()), sum(phrases.values())


def fmt(v, suffix=""):
    return "—" if v is None else f"{v}{suffix}"


def main():
    RESULTS.mkdir(exist_ok=True)
    layer = load_layer()
    runs_a, runs_b = load_runs("A"), load_runs("B")
    reviews = {r["review_id"]: r for r in read_jsonl(DATA / "sample_500.jsonl")}
    gold, gold_problems = load_gold(DATA / "labeling/gold_labels_labeler1.csv", layer)
    gold2, gold2_problems = load_gold(DATA / "labeling/gold_labels_labeler2_iaa10.csv", layer)
    graph = {c: json.loads((RESULTS / f"graph_{c}.json").read_text(encoding="utf-8"))
             for c in "AB" if (RESULTS / f"graph_{c}.json").exists()}

    m = {"runs": {"A": list(runs_a), "B": list(runs_b)}, "gold_problems": gold_problems + gold2_problems}
    # 1 스키마 준수율
    if runs_b:
        m["B_first_try_valid_pct"] = round(mean(100 * sum(r["first_try_valid"] for r in run.values()) / len(run)
                                                for run in runs_b.values()), 1)
        ops = [o for run in runs_b.values() for r in run.values() for o in r.get("opinions", [])]
        m["B_gate_pass_pct"] = round(100 * sum(o["passed_gate"] for o in ops) / len(ops), 1) if ops else None
        m["B_hallucinated_evidence_pct"] = round(100 * sum(not o["evidence_found"] for o in ops) / len(ops), 1) if ops else None
    if runs_a:
        m["A_json_valid_pct"] = round(mean(100 * sum(r["valid"] for r in run.values()) / len(run)
                                           for run in runs_a.values()), 1)
        m["A_schema"] = schema_compliance_a(runs_a, layer)
    # 2 실행 간 일치율
    m["B_jaccard_aspect_polarity"], per_b = mean_pairwise_jaccard(runs_b, b_pairs)
    m["B_jaccard_with_cause"], _ = mean_pairwise_jaccard(runs_b, b_triples)
    m["A_jaccard_triples"], _ = mean_pairwise_jaccard(runs_a, a_triples)
    m["A_jaccard_typed_triples"], _ = mean_pairwise_jaccard(runs_a, a_typed)
    # 3·4 노드 종류 수, 원인 파편화
    if runs_a:
        m["A_types"] = a_types_and_causes(runs_a)
    m["B_node_labels"] = len(graph["B"]["after_first_load"]["labels"]) if "B" in graph else None
    m["B_unmapped_pct"] = unmapped_pct(runs_b) if runs_b else None
    # 5·6 복합 리뷰 분리율, 정확도 (gold 필요)
    if gold and runs_b:
        m["B_split_pct"], m["gold_mixed_reviews"] = split_rate(runs_b, gold)
        m["B_accuracy"] = accuracy_b(runs_b, gold)
    if gold and gold2:
        shared = {rid: gold[rid] for rid in gold2 if rid in gold}
        m["human_iaa"] = {lvl: prf(gold2, shared, key)["f1"] for lvl, key in
                          {"aspect+polarity": b_pairs, "aspect+polarity+cause": b_triples}.items()}
    # 7 CQ 답변 가능 수
    for c in graph:
        cq = graph[c].get("cq", {})
        m[f"{c}_cq_answerable"] = sum(cq.get(k, {}).get("answerable", False) for k in ("CQ1", "CQ2", "CQ3"))
        m[f"{c}_cq4_answerable"] = cq.get("CQ4", {}).get("answerable")
        m[f"{c}_idempotent"] = graph[c].get("idempotent")
    m["A_cost"], m["B_cost"] = tokens_time("A"), tokens_time("B")
    for c in "AB":
        if m[f"{c}_cost"] and len(m[f"{c}_cost"]["layer_sha"]) > 1:
            m.setdefault("warnings", []).append(f"{c}: 실행마다 semantic_layer.yaml이 다름 {m[f'{c}_cost']['layer_sha']}")
    if per_b:
        write_disagreements(per_b, runs_b, reviews)
    m["taxonomy_candidates"], m["unmapped_total"] = write_taxonomy_candidates()
    (RESULTS / "metrics.json").write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")

    acc = m.get("B_accuracy", {}).get("aspect+polarity")
    a_types = m.get("A_types", {})
    cost = lambda c: (f"{m[c]['input_tokens']:,} in / {m[c]['output_tokens']:,} out · {m[c]['wall_time_min']}분"
                      if m.get(c) else None)
    rows = [
        ("스키마 준수율 (%)", fmt(m.get("A_schema", {}).get("triple_in_ontology_pct")), fmt(m.get("B_first_try_valid_pct")),
         f"A: 온톨로지 타입·관계와 일치한 triple 비율 / B: 첫 시도 스키마 통과, 게이트 통과 {fmt(m.get('B_gate_pass_pct'))}%"),
        ("실행 간 일치율 (Jaccard)", fmt(m.get("A_jaccard_triples")), fmt(m.get("B_jaccard_aspect_polarity")),
         f"A: triple 문자열 (타입만 비교 시 {fmt(m.get('A_jaccard_typed_triples'))}) / B: (속성, 감정), 원인 포함 시 {fmt(m.get('B_jaccard_with_cause'))}"),
        ("노드 종류 수", fmt(a_types.get("node_labels_all_runs")), fmt(m.get("B_node_labels")),
         f"A: 3회 합집합, 1회 평균 {fmt(a_types.get('node_labels_per_run_mean'))} / B 기준 7"),
        ("원인 파편화 (A: 고유 원인 수 / B: UNMAPPED %)", fmt(a_types.get("distinct_cause_names")), fmt(m.get("B_unmapped_pct"), "%"),
         "A는 관계·타입 이름 휴리스틱으로 원인 triple 식별"),
        ("복합 리뷰 분리율 (%)", "측정 불가", fmt(m.get("B_split_pct")), f"gold 혼합 리뷰 {fmt(m.get('gold_mixed_reviews'))}건"),
        ("정확도 (precision / recall)", "측정 불가", f"{acc['precision']} / {acc['recall']}" if acc else "—",
         "B: (속성, 감정) 기준, 3회 평균" + (f" · 사람 간 F1 {m['human_iaa']['aspect+polarity']}" if m.get("human_iaa") else "")),
        ("CQ 답변 가능 수 (0–3)", fmt(m.get("A_cq_answerable")), fmt(m.get("B_cq_answerable")), "CQ1–3에서 행이 1개 이상 나온 수"),
        ("토큰 수 / 소요 시간", fmt(cost("A_cost")), fmt(cost("B_cost")), "B는 rest_400 포함"),
    ]
    table = ["| 지표 | 조건 A | 조건 B | 메모 |", "| --- | --- | --- | --- |"] + [f"| {' | '.join(r)} |" for r in rows]
    (RESULTS / "results_table.md").write_text("\n".join(table) + "\n", encoding="utf-8")
    print("\n".join(table))
    for w in m.get("warnings", []) + m["gold_problems"]:
        print("WARN", w)


if __name__ == "__main__":
    main()
