"""공통: 경로, semantic layer 로딩, 조건 B 스키마(pydantic + JSON schema), 텍스트 정규화."""
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, create_model, model_validator

# Windows 콘솔(cp1252)에서 한글 출력이 깨지지 않게
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent
DATA, RUNS, RESULTS, PROMPTS = ROOT / "data", ROOT / "runs", ROOT / "results", ROOT / "prompts"
LAYER_PATH = ROOT / "semantic_layer.yaml"
INPUTS = {"repro_100", "rest_400", "gold_50", "sample_500"}
SPECIAL_RC = ["UNMAPPED", "NONE"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def load_layer() -> dict:
    return yaml.safe_load(LAYER_PATH.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def norm(s: str) -> str:
    """대소문자·공백·따옴표 차이를 무시하는 비교용 정규화."""
    s = (s or "").lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"<br\s*/?>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def review_input(review: dict) -> str:
    return f"Review title: {review.get('title') or ''}\nReview text: {review.get('text') or ''}"


# ---------- 조건 B 스키마 ----------
def build_b_models(layer: dict):
    aspects = tuple(layer["aspects"])
    rc_ids = tuple(layer["root_causes"]) + tuple(SPECIAL_RC)
    rc_aspect = {k: v["aspect"] for k, v in layer["root_causes"].items()}

    class _Base(BaseModel):
        model_config = ConfigDict(extra="forbid")

        @model_validator(mode="after")
        def _rules(self):
            if self.polarity != "negative" and self.root_cause_id != "NONE":
                raise ValueError("root_cause_id must be NONE for non-negative opinions")
            if self.root_cause_id == "UNMAPPED" and not self.cause_phrase.strip():
                raise ValueError("UNMAPPED requires cause_phrase")
            if not self.evidence.strip():
                raise ValueError("evidence is empty")
            return self

    Opinion = create_model(
        "Opinion", __base__=_Base,
        aspect=(Literal[aspects], ...),
        polarity=(Literal[tuple(layer["polarity"])], ...),
        root_cause_id=(Literal[rc_ids], ...),
        cause_phrase=(str, ...),
        evidence=(str, ...),
    )

    class Extraction(BaseModel):
        model_config = ConfigDict(extra="forbid")
        opinions: list[Opinion]

    json_schema = {
        "type": "object",
        "properties": {"opinions": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "aspect": {"type": "string", "enum": list(aspects)},
                "polarity": {"type": "string", "enum": list(layer["polarity"])},
                "root_cause_id": {"type": "string", "enum": list(rc_ids)},
                "cause_phrase": {"type": "string"},
                "evidence": {"type": "string"},
            },
            "required": ["aspect", "polarity", "root_cause_id", "cause_phrase", "evidence"],
            "additionalProperties": False,
        }}},
        "required": ["opinions"],
        "additionalProperties": False,
    }
    return Extraction, json_schema, rc_aspect


def parse_json_loose(text: str):
    """조건 A용: 코드펜스나 앞뒤 설명이 붙어도 첫 JSON 객체를 꺼낸다."""
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object found")
    obj, _ = json.JSONDecoder().raw_decode(text[start:])
    return obj
