"""Step 1. 데이터 준비: 상위 50개 상품 → 20단어 이상 → 별점 층화 샘플링.

축소 실행 규모 (계획서 2,000/300/50 대비):
  sample_500  그래프 적재용 (별점별 100건)
  repro_100   재현성 비교용 (sample_500의 부분집합, 별점별 20건)
  gold_50     정답셋 (repro_100의 부분집합, 별점별 10건) → 같은 추출 결과로 정확도 계산
"""
import json
from pathlib import Path

import pandas as pd

RAW = Path("data/raw/raw")
OUT = Path("data")
SEED = 42
N_PRODUCTS, MIN_WORDS = 50, 20
N_SAMPLE, N_REPRO, N_GOLD = 500, 100, 50


def read_jsonl(path, cols):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            rows.append({c: d.get(c) for c in cols})
    return pd.DataFrame(rows)


def stratified(df, n_total, seed):
    per = n_total // 5
    return (df.groupby("rating", group_keys=False)
              .sample(n=per, random_state=seed)
              .reset_index(drop=True))


def main():
    reviews = read_jsonl(RAW / "review_categories/All_Beauty.jsonl",
                         ["rating", "title", "text", "parent_asin", "user_id",
                          "timestamp", "helpful_vote", "verified_purchase"])
    meta = read_jsonl(RAW / "meta_categories/meta_All_Beauty.jsonl",
                      ["parent_asin", "title", "price", "average_rating", "store"])
    meta = meta.rename(columns={"title": "product_title"}).drop_duplicates("parent_asin")

    # --- 데이터 품질 체크 (계획서 4장 체크리스트) ---
    joined = reviews.merge(meta, on="parent_asin", how="left", indicator=True)
    missing_meta = (joined["_merge"] == "left_only").mean()
    store_empty = meta["store"].isna().mean() + (meta["store"].fillna("x").str.strip() == "").mean()

    reviews["review_id"] = (reviews["user_id"] + "_" + reviews["parent_asin"] + "_"
                            + reviews["timestamp"].astype(str))
    dup_ids = reviews["review_id"].duplicated().sum()
    reviews = reviews.drop_duplicates("review_id")

    # 1. 리뷰 많은 상품 상위 50개 (메타가 있는 상품만)
    with_meta = reviews[reviews["parent_asin"].isin(meta["parent_asin"])]
    top = with_meta["parent_asin"].value_counts().head(N_PRODUCTS).index
    pool = with_meta[with_meta["parent_asin"].isin(top)].copy()
    # 2. 본문 20단어 이상
    pool = pool[pool["text"].fillna("").str.split().str.len() >= MIN_WORDS]
    pool["rating"] = pool["rating"].astype(int)

    # 3. 별점 층화 → 4. repro/gold는 부분집합으로 층화
    sample = stratified(pool, N_SAMPLE, SEED).merge(meta, on="parent_asin", how="left")
    repro = stratified(sample, N_REPRO, SEED)
    gold = stratified(repro, N_GOLD, SEED)

    # 5. 저장 (재현성 처리 순서 고정: review_id 정렬)
    # rest_400: 그래프용 B 1회 추출 대상 (repro_100의 B run 1과 합쳐 sample_500 그래프를 만든다)
    rest = sample[~sample["review_id"].isin(repro["review_id"])]
    for name, df in [("sample_500", sample), ("repro_100", repro), ("gold_50", gold), ("rest_400", rest)]:
        df = df.sort_values("review_id").reset_index(drop=True)
        df.to_json(OUT / f"{name}.jsonl", orient="records", lines=True, force_ascii=False)
        df[["review_id"]].to_csv(OUT / f"{name}_ids.csv", index=False)

    top_stores = meta[meta["parent_asin"].isin(top)]["store"]
    report = {
        "reviews_total": len(reviews) + int(dup_ids),
        "duplicate_review_ids_dropped": int(dup_ids),
        "meta_products": len(meta),
        "reviews_missing_meta_pct": round(missing_meta * 100, 2),
        "meta_store_empty_pct": round(store_empty * 100, 2),
        "top50_store_empty": int(top_stores.isna().sum()),
        "top50_distinct_stores": int(top_stores.nunique()),
        "pool_after_filters": len(pool),
        "pool_rating_counts": pool["rating"].value_counts().sort_index().to_dict(),
        "sample_rating_counts": sample["rating"].value_counts().sort_index().to_dict(),
        "sample_products": int(sample["parent_asin"].nunique()),
        "seed": SEED,
    }
    (OUT / "data_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
