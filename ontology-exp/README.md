# 리뷰 온톨로지 실험 — 실행 가이드

`[Build] 리뷰 데이터 온톨로지 자동화 실험계획서.md`를 실행하는 코드입니다. 축소 규모(500/100/50)로 진행합니다.

## 진행 상태 (2026-12-03)

| 단계 | 상태 |
| --- | --- |
| Step 1 데이터 준비 | ✅ 완료 — `data/` (`data_report.json` 참고) |
| Step 2 gold 라벨링 · semantic layer 승인 | 라벨러 1 완료 (47건·의견 88개), taxonomy v0.4 개정 · ⏳ **YAML 승인 남음** |
| Step 3 추출 | ⏸ API 키 필요 · 코드 준비됨 (가짜 LLM으로 전체 흐름 검증함) |
| Step 4 검증 게이트 · 지표 | ⏸ 코드 준비됨 (가짜 LLM으로 검증함) |
| Step 5 Neo4j 적재 · CQ | ⏸ AuraDB 필요 · **Cypher는 아직 실제 DB에서 실행해 보지 않음** |
| Step 6 결과 기록 | `python metrics.py`가 `results/results_table.md`를 채움 |

## 계획서와 다른 점 (발표 때 그대로 말해도 되는 것들)

1. **규모 축소**: 그래프 2,000건 → 500건(별점별 100건), 재현성 300건 → 100건. gold 50건은 재현성 100건의 부분집합이라 같은 추출 결과로 정확도를 계산합니다.
2. **temperature 0 대신 effort 고정**: 현행 Claude 모델은 `temperature`를 받지 않습니다(400 에러). 두 조건 모두 같은 모델(`claude-opus-5-5`)과 `effort: low`로 통제합니다. 모델 내부 사고(thinking)를 끌 수 없어서, 남는 변동성은 "샘플링 난수를 막아도 생기는 차이"로 해석해야 합니다. 이것도 이번 실험의 발견입니다.
3. **속성 3개 추가 제안** (`size_fit`, `durability`, `usability`): 상위 50개 상품 대부분이 브러시·거울·고데기·비데 같은 도구라서 "너무 작다", "몇 주 만에 고장", "쓰기 어렵다"가 기존 8개 속성에 들어가지 않습니다. 승인 전에 빼거나 고칠 수 있습니다.
4. **CQ3 해석 주의**: 상위 50개 상품의 스토어가 49개라서 브랜드 단위 집계가 사실상 상품 단위입니다.
5. **review_id 중복**: `user_id + parent_asin + timestamp`가 같은 리뷰 7,276건(전체의 1%)을 제거했습니다.
6. **조건 A에도 Review–Product–Brand 뼈대를 붙임**: 메타데이터 부분은 LLM과 무관하게 코드로 만들어서, CQ 실패가 LLM 추출 부분 때문인지만 보이게 했습니다.
7. **자동 대체 모델(fallback)을 끔**: 거절이 생겼을 때 다른 모델로 넘어가면 "같은 모델" 통제가 깨집니다. 거절은 실패 호출로 기록됩니다.
8. `extract_a.py` / `extract_b.py`를 `extract.py --cond A|B` 하나로 합쳤습니다(호출 코드가 같아야 비교가 공정함).
9. **gold 라벨링 뒤 taxonomy v0.4로 개정**: 아래 Finding 1 참고.

## Findings

### Finding 1 — 사람이 라벨링하자 초안 taxonomy가 놓친 원인이 드러남 (2026-12-03)

**무엇을 봤나**: 라벨러 1이 gold 50건을 라벨링하는 동안, taxonomy v0.3(속성 11개, 원인 17개)으로는 분류할 수 없는 불만이 세 종류 나왔습니다. v0.3 원인 목록은 Claude가 gold 밖의 부정 리뷰 30건을 읽고 만든 초안이었습니다.

| 발견한 불만 | 왜 v0.3에 안 맞았나 | v0.4 반영 | gold 사례 |
| --- | --- | --- | --- |
| 상품 관리·세척이 번거로움 | `RC_HARD_TO_USE`는 쓰는 동안의 불편만 다룸 | `RC_HARD_TO_MAINTAIN` (usability) | 0건 (라벨러가 지적했으나 gold에서는 기존 ID로 라벨링) |
| 효과가 지나침 (곱슬이 너무 풀림, 너무 뜨거움 등) | 원인 목록에 "효과 없음"(`RC_INEFFECTIVE`)만 있고 반대 방향이 없음 | `RC_TOO_STRONG_EFFECT` (effectiveness) | 1건 (행 129) |
| 판매자 고객 응대 | 속성 자체가 없음. 리뷰를 5점으로 써 달라는 전화 사례는 어떤 속성에도 넣을 수 없어 처음에는 aspect를 비운 채 `UNMAPPED`로 남김 | 새 속성 `customer_service` (cs 팀) + `RC_POOR_SUPPORT`, `RC_REVIEW_SOLICITATION` | 1건 (행 100) |

**왜 중요한가**
- 리뷰 30건을 읽고 만든 원인 목록도 실제 라벨링 50건을 거치자 빈틈이 나왔습니다. **taxonomy는 한 번에 확정되지 않고 사람 검토를 거치며 자란다**는 실험계획서의 가정(사람 승인 게이트, UNMAPPED → 후보 승격)을 실제로 보여 준 사례입니다.
- "효과 없음"만 있고 "효과 과함"이 없었던 것처럼, LLM이 만든 초안은 **익숙한 방향의 불만만 챙기고 반대 방향은 빠뜨릴 수 있습니다**.
- 고객 응대는 상품 자체가 아니라 판매자에 대한 불만이라 원래 속성 체계(상품 중심) 밖에 있었습니다. 온톨로지의 **범위(scope)** 를 정하는 결정이 필요했습니다.

**공정성 메모 (발표 때 꼭 말할 것)**
- 새 원인은 gold 라벨링 중에 찾았기 때문에, gold로 재는 조건 B 정확도에 **약간 유리하게 작용할 수 있습니다**. 영향은 작습니다. 새 ID가 쓰인 gold 의견은 2개로, 전체 의견 88개의 2%입니다.
- 그래도 gold에만 있는 특수한 원인은 아닙니다. gold 밖의 `rest_400` 부정 리뷰에서 키워드로 찾아보니 같은 유형이 있었습니다. 예: "contact seller and got no response", "unable to start the refund process", "top end of the brush is too hot".
- 개정은 **추출을 한 번도 실행하기 전에** 했습니다. 그래서 모든 실행이 같은 v0.4 프롬프트를 쓰고, 재현성 비교에는 영향이 없습니다.

## 다음에 할 일

### 1. 사람 검토 (Step 2)

- [ ] `data/labeling/gold_labels_labeler1.csv` — 라벨러 1이 50건을 라벨링합니다. 리뷰마다 의견 칸 3줄이 있고, 쓰지 않는 칸은 비워 두면 됩니다. 의견이 3개보다 많으면 행을 복사해 `opinion_no`를 늘립니다. 쓸 수 있는 값은 `taxonomy.md`에 있습니다. **추출 결과를 보기 전에** 라벨링하세요.
- [ ] `data/labeling/gold_labels_labeler2_iaa10.csv` — 라벨러 2가 같은 리뷰 10건을 따로 라벨링합니다(사람 간 일치율).
- [ ] `semantic_layer.yaml`과 `taxonomy.md`를 검토합니다. 원인 목록 초안은 Claude가 gold 밖의 부정 리뷰 30건을 읽고 만들었습니다. YAML을 고쳤다면 `python build_artifacts.py`를 다시 돌립니다.
- [ ] 승인: YAML에서 `status: approved`, `approved_by`, `approved_at`을 채웁니다. 승인 전에는 `extract.py`가 API를 호출하지 않습니다.

### 2. 키 설정

`.env.example`을 `.env`로 복사하고 `ANTHROPIC_API_KEY`, `NEO4J_*` 값을 넣습니다. AuraDB 콘솔에서 `RETURN 1`이 실행되는지 확인합니다.

### 3. 실행 (Step 3–6)

```bash
cd ontology-exp
# dry run 10건: 비용·시간 확인 (runs/*_n10.* 는 지표 계산에서 제외됨)
python extract.py --cond A --input repro_100 --run 1 --limit 10
python extract.py --cond B --input repro_100 --run 1 --limit 10

# 본 실행: 재현성 A·B 각 3회 + 그래프용 B 1회
for r in 1 2 3; do python extract.py --cond A --input repro_100 --run $r; python extract.py --cond B --input repro_100 --run $r; done
python extract.py --cond B --input rest_400 --run 1

# 검증 게이트
python validate.py --all

# 그래프: A → B 순서 (AuraDB Free는 DB 1개라 매번 비우고 적재)
python load_graph.py --cond A --files runs/A_repro_100_r1.validated.jsonl --wipe --check-idempotent --run-cq
python load_graph.py --cond B --files runs/B_repro_100_r1.validated.jsonl runs/B_rest_400_r1.validated.jsonl --wipe --check-idempotent --run-cq

# 지표 + 결과표
python metrics.py
```

마지막 `load_graph.py`가 B를 적재하므로 Neo4j 브라우저에서 B 그래프를 바로 캡처할 수 있습니다. A 그래프 화면이 필요하면 A를 적재한 직후에 캡처하세요.

**예상 규모**: 호출 약 1,000회(재시도 별도). 입력은 조건 B 호출당 약 1,100토큰, A 약 160토큰입니다. 출력은 dry run에서 측정합니다. 비용·시간은 10건 dry run의 `runs/*_n10.meta.json`에서 100배 해서 추정하세요.

### 4. 사람 검수 (Step 4)

- `results/disagreements_top10.md` — B에서 실행 간 불일치가 가장 큰 10건을 ① 모호 ② 목록 부족 ③ AI 오류로 분류합니다.
- `results/taxonomy_candidates.md` — UNMAPPED 구절 중 3회 이상 반복된 것을 다음 버전 taxonomy 후보로 기록합니다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `prepare_data.py` | Step 1 샘플링 (seed 42) |
| `semantic_layer.yaml` | 온톨로지 v0 — 유일한 원천 |
| `build_artifacts.py` | YAML → `taxonomy.md`, `prompts/`, 라벨링 시트 |
| `common.py` | 조건 B pydantic 모델·JSON schema (YAML에서 생성) |
| `extract.py` | 조건 A·B 추출, 재시도 1회, 실행 메타 기록 |
| `validate.py` | 검증 게이트: 스키마 재검증, evidence 원문 대조, 원인–속성 일치 |
| `load_graph.py` / `cq.cypher` | MERGE 적재, 유니크 제약, 멱등성 확인, CQ1–4 |
| `metrics.py` | 지표 7개, 결과표, 검수 파일 |

### 지표 정의 메모

- **실행 간 일치율**: 리뷰마다 3회 결과 중 2개씩 짝지은 3쌍의 Jaccard 평균. 실패한 실행은 빈 집합으로 계산합니다(실패도 불일치로 셈). A는 triple 문자열 집합, B는 (속성, 감정) 집합입니다.
- **A 스키마 준수율**: (주어 타입, 관계, 목적어 타입)이 온톨로지 관계 6개 중 하나와 일치한 triple 비율.
- **A 원인 파편화**: 관계명이나 목적어 타입에 cause/issue/problem 같은 단어가 들어간 triple의 목적어를 원인으로 보고 셉니다(휴리스틱).
- **정확도·분리율**: B만 계산합니다. A는 속성 체계가 없어서 gold와 맞춰 볼 수 없습니다. 이것 자체가 비교 결과입니다.
