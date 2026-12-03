"""semantic_layer.yaml → taxonomy.md, prompts/condition_{a,b}.txt, gold 라벨링 시트.

YAML이 단일 원천이다. YAML을 고치면 이 스크립트를 다시 돌린다 (승인 후에는 고치지 않는다).
  python build_artifacts.py            # taxonomy + 프롬프트
  python build_artifacts.py --sheets   # + 라벨링 시트 (이미 있으면 덮어쓰지 않음)
"""
import argparse

import pandas as pd

from common import DATA, PROMPTS, ROOT, load_layer, read_jsonl

PROMPT_A = """Extract the entities and relations from the customer review below as knowledge-graph triples.

Answer with JSON only, in this shape:
{"triples": [{"subject": "...", "subject_type": "...", "relation": "...", "object": "...", "object_type": "..."}]}
"""


def render_taxonomy(layer) -> str:
    lines = ["# taxonomy.md — 불만 원인 표준 목록",
             "",
             f"> semantic_layer.yaml v{layer['version']}에서 자동 생성됨. 직접 고치지 말고 YAML을 고친 뒤 `python build_artifacts.py`.",
             "",
             "| ID | 속성 | 이름 | 정의 (프롬프트에 들어가는 문장) |",
             "| --- | --- | --- | --- |"]
    for rid, rc in layer["root_causes"].items():
        lines.append(f"| `{rid}` | {rc['aspect']} | {rc['label']} | {rc['description']} |")
    lines += ["| `UNMAPPED` | — | 목록에 없는 원인 | 원인이 원문에 있지만 위 ID에 맞지 않음. `cause_phrase`에 원문 구절 저장 |",
              "| `NONE` | — | 원인 없음 | 긍정·중립 의견, 또는 부정이지만 원인이 원문에 없음 |",
              "",
              "## 속성 → 담당 팀",
              "",
              "| 팀 | 속성 |",
              "| --- | --- |"]
    for team, aspects in layer["ownership"].items():
        lines.append(f"| {team} | {', '.join(aspects)} |")
    return "\n".join(lines) + "\n"


def render_prompt_b(layer) -> str:
    aspects = "\n".join(f"- {k}: {v}" for k, v in layer["aspects"].items())
    causes = "\n".join(f"- {k} (aspect: {v['aspect']}): {v['description']}"
                       for k, v in layer["root_causes"].items())
    rules = "\n".join(f"- {k}: {' '.join(str(v).split())}" for k, v in layer["rules"].items())
    return f"""You extract aspect-level opinions from a customer review of a beauty or personal-care product.

Split the review into opinions. Each opinion is exactly one aspect plus one polarity, with a verbatim evidence phrase.
Use only the aspects, polarities, and root-cause IDs listed below. If the review expresses no opinion on any listed aspect, return an empty list.

Aspects:
{aspects}

Polarity: {", ".join(layer["polarity"])}

Root causes (for negative opinions only):
{causes}
- UNMAPPED: the review states a cause that fits none of the IDs above (copy the cause into cause_phrase).
- NONE: the opinion is not negative, or the review states no cause.

Rules:
{rules}
- cause_phrase: empty string unless root_cause_id is UNMAPPED.
"""


def build_sheets():
    gold = pd.DataFrame(read_jsonl(DATA / "gold_50.jsonl"))
    cols = ["review_id", "rating", "title", "text", "opinion_no",
            "aspect", "polarity", "root_cause_id", "cause_phrase", "evidence"]

    def sheet(df):
        rows = []
        for r in df.itertuples():
            for k in (1, 2, 3):   # 의견 칸 3개. 의견이 더 있으면 행을 복사해 opinion_no를 늘린다
                rows.append({"review_id": r.review_id, "rating": r.rating, "title": r.title,
                             "text": r.text if k == 1 else "", "opinion_no": k,
                             "aspect": "", "polarity": "", "root_cause_id": "",
                             "cause_phrase": "", "evidence": ""})
        return pd.DataFrame(rows, columns=cols)

    lab = DATA / "labeling"
    lab.mkdir(exist_ok=True)
    targets = {"gold_labels_labeler1.csv": gold,                                         # 라벨러 1: 50건 전부
               "gold_labels_labeler2_iaa10.csv": gold.sort_values("review_id").head(10)}  # 라벨러 2: 같은 10건
    for name, df in targets.items():
        path = lab / name
        if path.exists():
            print(f"skip (exists): {path.relative_to(ROOT)}")
            continue
        sheet(df).to_csv(path, index=False, encoding="utf-8-sig")   # Excel 호환
        print(f"wrote {path.relative_to(ROOT)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheets", action="store_true")
    args = ap.parse_args()
    layer = load_layer()
    PROMPTS.mkdir(exist_ok=True)
    (ROOT / "taxonomy.md").write_text(render_taxonomy(layer), encoding="utf-8")
    (PROMPTS / "condition_a.txt").write_text(PROMPT_A, encoding="utf-8")
    (PROMPTS / "condition_b.txt").write_text(render_prompt_b(layer), encoding="utf-8")
    print("wrote taxonomy.md, prompts/condition_a.txt, prompts/condition_b.txt")
    if args.sheets:
        build_sheets()


if __name__ == "__main__":
    main()
