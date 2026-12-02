"""Step 5. Neo4j 적재 (MERGE만 사용) + CQ 질의.

AuraDB Free는 DB가 하나라서 A·B 그래프를 번갈아 적재한다.
  python load_graph.py --cond B --files runs/B_repro_100_r1.validated.jsonl runs/B_rest_400_r1.validated.jsonl --wipe --check-idempotent --run-cq
  python load_graph.py --cond A --files runs/A_repro_100_r1.validated.jsonl --wipe --run-cq

두 조건 모두 Review–Product–Brand 뼈대는 메타데이터에서 코드로 만든다 (LLM과 무관).
  B: 검증 게이트를 통과한 의견만 Opinion/Aspect/RootCause로 적재
  A: triple의 subject_type/object_type을 그대로 label로, relation을 그대로 관계 타입으로 적재하고
     (Review)-[:EXTRACTED]->(엔티티)로 리뷰와 잇는다
"""
import argparse
import json
import os
import re
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv

from common import DATA, RESULTS, ROOT, load_layer, read_jsonl

load_dotenv(ROOT / ".env")
B_KEYS = {"Review": "review_id", "Product": "parent_asin", "Brand": "name", "Opinion": "opinion_id",
          "Aspect": "name", "RootCause": "id", "Team": "name"}


def ident(s: str, fallback: str) -> str:
    """LLM이 만든 타입 이름을 Cypher 식별자로 쓸 수 있게 정리 (A 조건 전용)."""
    s = re.sub(r"[^0-9A-Za-z_]", "_", str(s or "")).strip("_")
    return s if s and not s[0].isdigit() else fallback


def run(session, q, **params):
    return session.run(q, **params).consume()


def load_skeleton(session, review_ids):
    reviews = {r["review_id"]: r for r in read_jsonl(DATA / "sample_500.jsonl")}
    rows = [{"review_id": rid, "rating": int(r["rating"]), "timestamp": int(r["timestamp"]),
             "verified_purchase": bool(r["verified_purchase"]), "helpful_vote": int(r["helpful_vote"]),
             "parent_asin": r["parent_asin"], "title": r["product_title"], "price": r.get("price"),
             "average_rating": r.get("average_rating"), "store": r.get("store")}
            for rid in review_ids for r in [reviews[rid]]]
    run(session, """
        UNWIND $rows AS x
        MERGE (r:Review {review_id: x.review_id})
          SET r.rating = x.rating, r.timestamp = x.timestamp,
              r.verified_purchase = x.verified_purchase, r.helpful_vote = x.helpful_vote
        MERGE (p:Product {parent_asin: x.parent_asin})
          SET p.title = x.title, p.price = x.price, p.average_rating = x.average_rating
        MERGE (r)-[:ABOUT]->(p)
        WITH p, x WHERE x.store IS NOT NULL AND trim(x.store) <> ''
        MERGE (b:Brand {name: x.store})
        MERGE (p)-[:SOLD_BY]->(b)""", rows=rows)


def load_b(session, recs, layer):
    for label, key in B_KEYS.items():
        run(session, f"CREATE CONSTRAINT {label.lower()}_key IF NOT EXISTS "
                     f"FOR (n:{label}) REQUIRE n.{key} IS UNIQUE")
    owner = {a: t for t, aspects in layer["ownership"].items() for a in aspects}
    run(session, """UNWIND $rows AS x
        MERGE (a:Aspect {name: x.aspect}) MERGE (t:Team {name: x.team}) MERGE (a)-[:OWNED_BY]->(t)""",
        rows=[{"aspect": a, "team": owner[a]} for a in layer["aspects"]])
    rcs = [{"id": k, "label": v["label"], "aspect": v["aspect"]} for k, v in layer["root_causes"].items()]
    rcs.append({"id": "UNMAPPED", "label": "목록에 없는 원인", "aspect": None})
    run(session, "UNWIND $rows AS x MERGE (c:RootCause {id: x.id}) SET c.label = x.label, c.aspect = x.aspect",
        rows=rcs)
    load_skeleton(session, [r["review_id"] for r in recs])
    ops = [dict(o, review_id=r["review_id"]) for r in recs for o in r["opinions"] if o["passed_gate"]]
    run(session, """
        UNWIND $rows AS x
        MATCH (r:Review {review_id: x.review_id})
        MERGE (o:Opinion {opinion_id: x.opinion_id})
          SET o.polarity = x.polarity, o.evidence = x.evidence, o.cause_phrase = x.cause_phrase
        MERGE (r)-[:HAS_OPINION]->(o)
        WITH o, x MATCH (a:Aspect {name: x.aspect}) MERGE (o)-[:ON_ASPECT]->(a)
        WITH o, x WHERE x.root_cause_id <> 'NONE'
        MATCH (c:RootCause {id: x.root_cause_id}) MERGE (o)-[:CAUSED_BY]->(c)""", rows=ops)
    return {"opinions_loaded": len(ops),
            "opinions_blocked_by_gate": sum(1 for r in recs for o in r["opinions"] if not o["passed_gate"])}


def load_a(session, recs):
    run(session, "CREATE CONSTRAINT review_key IF NOT EXISTS FOR (n:Review) REQUIRE n.review_id IS UNIQUE")
    load_skeleton(session, [r["review_id"] for r in recs])
    groups = defaultdict(list)          # (주어 label, 관계, 목적어 label) 별로 묶어 동적 Cypher 생성
    for r in recs:
        for t in r["triples"]:
            if not isinstance(t, dict):
                continue
            key = (ident(t.get("subject_type"), "Unknown"), ident(t.get("relation"), "RELATED_TO").upper(),
                   ident(t.get("object_type"), "Unknown"))
            groups[key].append({"review_id": r["review_id"],
                                "s": str(t.get("subject", "")).strip().lower(),
                                "o": str(t.get("object", "")).strip().lower()})
    for (sl, rel, ol), rows in groups.items():
        run(session, f"""
            UNWIND $rows AS x
            MATCH (r:Review {{review_id: x.review_id}})
            MERGE (s:`{sl}` {{name: x.s}})
            MERGE (o:`{ol}` {{name: x.o}})
            MERGE (s)-[:`{rel}`]->(o)
            MERGE (r)-[:EXTRACTED]->(s)
            MERGE (r)-[:EXTRACTED]->(o)""", rows=rows)
    return {"triples_loaded": sum(len(v) for v in groups.values()), "triple_patterns": len(groups)}


def counts(session):
    n = session.run("MATCH (n) RETURN count(n) AS c").single()["c"]
    r = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
    labels = [x["label"] for x in session.run("CALL db.labels() YIELD label RETURN label")]
    used = [l for l in labels
            if session.run(f"MATCH (n:`{l}`) RETURN count(n) > 0 AS u").single()["u"]]
    return {"nodes": n, "relationships": r, "labels": sorted(used)}


def run_cq(session):
    text = (ROOT / "cq.cypher").read_text(encoding="utf-8")
    results = {}
    for block in [b for b in text.split(";") if "MATCH" in b]:
        name = re.search(r"//\s*(CQ\d)", block).group(1)
        query = "\n".join(l for l in block.splitlines() if not l.strip().startswith("//"))
        try:
            rows = [dict(rec) for rec in session.run(query)]
            results[name] = {"answerable": len(rows) > 0, "rows": rows}
        except Exception as e:  # noqa: BLE001 — 질의 실패도 결과로 기록
            results[name] = {"answerable": False, "rows": [], "error": str(e)[:300]}
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cond", choices=["A", "B"], required=True)
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--wipe", action="store_true", help="적재 전에 DB의 모든 노드·관계 삭제")
    ap.add_argument("--check-idempotent", action="store_true")
    ap.add_argument("--run-cq", action="store_true")
    args = ap.parse_args()

    from neo4j import GraphDatabase
    recs = [r for f in args.files for r in read_jsonl(Path(f))]
    if any(r["cond"] != args.cond for r in recs):
        raise SystemExit("--cond와 파일의 조건이 다릅니다.")
    layer = load_layer()
    driver = GraphDatabase.driver(os.environ["NEO4J_URI"],
                                  auth=(os.environ.get("NEO4J_USERNAME", "neo4j"), os.environ["NEO4J_PASSWORD"]))
    report = {"cond": args.cond, "files": args.files}
    with driver.session(database=os.getenv("NEO4J_DATABASE", "neo4j")) as s:
        if args.wipe:
            s.run("MATCH (n) CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 5000 ROWS").consume()
        load = lambda: load_b(s, recs, layer) if args.cond == "B" else load_a(s, recs)
        report["load"] = load()
        report["after_first_load"] = counts(s)
        if args.check_idempotent:
            load()
            second = counts(s)
            report["after_second_load"] = second
            report["idempotent"] = (second["nodes"] == report["after_first_load"]["nodes"]
                                    and second["relationships"] == report["after_first_load"]["relationships"])
        if args.run_cq:
            report["cq"] = run_cq(s)
    driver.close()
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / f"graph_{args.cond}.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "cq"}, indent=2, ensure_ascii=False, default=str))
    for name, r in report.get("cq", {}).items():
        print(f"{name}: answerable={r['answerable']} rows={len(r['rows'])} {r.get('error', '')}")


if __name__ == "__main__":
    main()
