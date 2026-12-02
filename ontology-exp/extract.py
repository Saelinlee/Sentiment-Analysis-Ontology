"""Step 3. 추출. 조건 A(자유형)와 B(스키마 강제)가 같은 모델·effort·리뷰 순서·호출당 리뷰 1건을 쓴다.

  python extract.py --cond B --input repro_100 --run 1 --limit 10   # dry run (10건)
  python extract.py --cond A --input repro_100 --run 1
  python extract.py --cond B --input rest_400  --run 1              # 그래프용
  python extract.py --cond B --input repro_100 --offline            # API 없이 프롬프트·토큰 추정만

출력: runs/{cond}_{input}_r{run}[_n{limit}].jsonl + .meta.json
"""
import argparse
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from dotenv import load_dotenv
from pydantic import ValidationError

from common import (DATA, INPUTS, LAYER_PATH, PROMPTS, ROOT, RUNS, build_b_models,
                    load_layer, parse_json_loose, read_jsonl, review_input, sha256, write_jsonl)

load_dotenv(ROOT / ".env")
MODEL = os.getenv("MODEL", "claude-opus-5-5")
# temperature는 현행 Claude 모델에서 지원되지 않는다(400). effort를 고정해 통제 변인으로 쓴다.
EFFORT = os.getenv("EFFORT", "low")
MAX_TOKENS = 16000


def call(client, system: str, user: str, json_schema):
    import anthropic
    output_config = {"effort": EFFORT}
    if json_schema is not None:
        output_config["format"] = {"type": "json_schema", "schema": json_schema}
    t0 = time.time()
    try:
        resp = client.messages.create(
            model=MODEL, max_tokens=MAX_TOKENS,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
            output_config=output_config,
        )
    except anthropic.BadRequestError as e:          # 재시도해도 같은 결과: 기록만
        return {"error": f"400: {e.message}", "latency_s": round(time.time() - t0, 2)}
    except anthropic.APIStatusError as e:           # SDK가 429/5xx를 이미 2회 재시도한 뒤
        return {"error": f"{e.status_code}: {e.message}", "latency_s": round(time.time() - t0, 2)}
    except anthropic.APIConnectionError as e:
        return {"error": f"connection: {e}", "latency_s": round(time.time() - t0, 2)}
    text = "".join(b.text for b in resp.content if b.type == "text")
    u = resp.usage
    return {
        "text": text, "stop_reason": resp.stop_reason, "request_id": resp._request_id,
        "latency_s": round(time.time() - t0, 2),
        "usage": {"input": u.input_tokens, "output": u.output_tokens,
                  "cache_read": u.cache_read_input_tokens or 0,
                  "cache_write": u.cache_creation_input_tokens or 0},
    }


def check(cond: str, text: str, Extraction):
    """파싱 + 스키마 검증. 성공 시 (parsed, None), 실패 시 (None, 에러 문자열)."""
    try:
        if cond == "B":
            return Extraction.model_validate_json(text).model_dump(), None
        obj = parse_json_loose(text)
        if not isinstance(obj.get("triples"), list):
            raise ValueError("missing 'triples' list")
        return obj, None
    except (ValidationError, ValueError, json.JSONDecodeError) as e:
        return None, f"{type(e).__name__}: {str(e)[:300]}"


def process(client, cond, review, system, json_schema, Extraction):
    rec = {"review_id": review["review_id"], "attempts": []}
    for attempt in (1, 2):                          # 재시도는 1회만
        r = call(client, system, review_input(review), json_schema)
        parsed, err = (None, r["error"]) if "error" in r else check(cond, r["text"], Extraction)
        if "error" not in r and r["stop_reason"] == "refusal":
            parsed, err = None, "refusal"
        r["valid"], r["validation_error"] = parsed is not None, err
        rec["attempts"].append(r)
        if parsed is not None:
            rec.update(parsed=parsed, valid=True, retried=attempt == 2, first_try_valid=attempt == 1)
            return rec
    rec.update(parsed=None, valid=False, retried=True, first_try_valid=False)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cond", choices=["A", "B"], required=True)
    ap.add_argument("--input", choices=sorted(INPUTS), required=True)
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--offline", action="store_true", help="API 호출 없이 프롬프트와 토큰 추정만 출력")
    args = ap.parse_args()

    layer = load_layer()
    Extraction, json_schema, _ = build_b_models(layer)
    reviews = sorted(read_jsonl(DATA / f"{args.input}.jsonl"), key=lambda r: r["review_id"])
    if args.limit:
        reviews = reviews[:args.limit]
    prompt_path = PROMPTS / f"condition_{args.cond.lower()}.txt"
    system = prompt_path.read_text(encoding="utf-8")
    schema = json_schema if args.cond == "B" else None

    if args.offline:
        chars = sum(len(system) + len(review_input(r)) for r in reviews)
        print(f"--- system ({prompt_path.name}) ---\n{system}\n--- user (1st review) ---\n{review_input(reviews[0])}")
        print(f"\n{len(reviews)} calls, ~{chars // 4:,} input tokens (chars/4, before caching), "
              f"JSON schema: {'yes' if schema else 'no'}")
        return

    if layer.get("status") != "approved":
        raise SystemExit("semantic_layer.yaml status != approved. 사람 승인(Step 2) 후에 실행하세요.")

    import anthropic
    client = anthropic.Anthropic()
    tag = f"{args.cond}_{args.input}_r{args.run}" + (f"_n{args.limit}" if args.limit else "")
    out = RUNS / f"{tag}.jsonl"
    if out.exists():
        raise SystemExit(f"{out} already exists. 결과를 덮어쓰지 않습니다.")

    started = datetime.now(timezone.utc).isoformat()
    t0 = time.time()
    with ThreadPoolExecutor(args.workers) as ex:
        recs = list(ex.map(lambda r: process(client, args.cond, r, system, schema, Extraction), reviews))
    for rec in recs:
        rec.update(cond=args.cond, run=args.run, model=MODEL, effort=EFFORT)
    write_jsonl(out, recs)

    calls = [a for r in recs for a in r["attempts"]]
    tok = lambda k: sum(a.get("usage", {}).get(k, 0) for a in calls)
    meta = {
        "tag": tag, "cond": args.cond, "input": args.input, "run": args.run, "n_reviews": len(recs),
        "model": MODEL, "effort": EFFORT, "started_at": started, "wall_time_s": round(time.time() - t0, 1),
        "prompt_sha": sha256(prompt_path), "layer_sha": sha256(LAYER_PATH), "layer_version": layer["version"],
        "calls": len(calls), "failed_calls": sum(1 for a in calls if not a["valid"]),
        "first_try_valid": sum(r["first_try_valid"] for r in recs),
        "final_valid": sum(r["valid"] for r in recs), "retried": sum(r["retried"] for r in recs),
        "tokens": {k: tok(k) for k in ("input", "output", "cache_read", "cache_write")},
    }
    out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
