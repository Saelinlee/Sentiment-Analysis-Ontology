# &#91;Build\] 리뷰 데이터 온톨로지 자동화 실험계획서

Dec 2, 2026 · @SL

## 읽는 법

온톨로지(스키마)를 먼저 고정하면 LLM으로 만든 리뷰 그래프가 실행할 때마다 같은 결과를 내는지 3시간 안에 검증하는 실험입니다.

- 섹션 1–7은 PPT 슬라이드 1–7에 하나씩 대응합니다. 각 섹션의 첫 문장이 슬라이드 헤드라인 후보입니다.
- `- [ ]` 항목은 준비하거나 실행하면서 체크하세요.
- 표와 그림은 슬라이드에 그대로 옮겨도 되도록 짧게 썼습니다. 맨 끝의 부록은 슬라이드가 아니라 Q&A와 다음 단계용 참고입니다.

## 1. 문제 제기

LLM으로 리뷰 텍스트를 그래프로 바꾸는 건 쉽지만, 같은 입력에서 같은 그래프가 나오지 않으면 업무에 쓸 수 없습니다.

**목표:** 리뷰에서 반복되는 불만 원인을 찾아, 제품 개선(로드맵) 우선순위를 정할 근거를 만듭니다. 그러려면 그 근거를 만드는 과정이 먼저 안정적이어야 합니다.

**배경**

- 별점은 "얼마나 만족했나"만 알려주고 "왜"는 알려주지 않습니다. 이유는 비정형 리뷰 텍스트에 있습니다.
- 비즈니스 팀의 질문은 대부분 관계형입니다. 예: "가장 많은 불만 원인은 무엇이고 몇 개 상품에 퍼져 있나?", "포장 불만이 어떤 브랜드에 몰렸나?"
- 이런 질문은 리뷰 → 속성 → 상품 → 브랜드로 이어지는 연결 구조(그래프)가 있어야 답할 수 있습니다.

**LLM에 자유롭게 추출을 맡기면 생기는 문제**

1. 실행할 때마다 노드·관계 타입이 바뀝니다(예: `Feature`, `Attribute`, `ProductAspect`).
2. 동의어가 별개 노드로 쌓입니다(예: "smell", "scent", "fragrance"). 불만 원인도 "leaks", "leaked", "broken pump"처럼 흩어져서 실제보다 작은 문제로 보입니다.
3. 스키마가 계속 늘어나서 미리 정한 질문을 Cypher로 쓸 수 없게 됩니다.

**연구 질문:** 온톨로지(스키마)를 먼저 고정하고 LLM이 그 안에서만 추출하게 하면, 그래프의 재현성과 정확도가 얼마나 좋아지는가?

- [ ] 오프닝용으로 자유형 추출 실패 사례(같은 리뷰를 2번 돌린 결과 비교) 1개를 캡처한다

## 2. 핵심 개념 정리

이 실험은 리뷰를 "무엇에 대해 · 어떤 감정이고 · 왜 그런지"로 쪼갠 뒤, 미리 정한 약속(온톨로지)대로 연결하는 일입니다.

| 개념 | 쉽게 말하면 | 왜 필요한가 |
| --- | --- | --- |
| 감성 분석 | 리뷰가 긍정·부정·중립 중 무엇인지 판별하는 것 | 별점은 얼마나 만족했는지만 알려주고 이유는 알려주지 않음 |
| 속성 기반 감성 분석 (ABSA) | 리뷰 하나를 "무엇이 좋았고, 무엇이 나빴나"로 쪼개는 것 | "향은 좋은데 펌프가 샌다"를 통째로 보면 '중립'으로 묻힘. 쪼개야 어떤 부분이 불만을 만드는지 셀 수 있음 |
| 의견 (Opinion) | 쪼갠 조각 하나. 속성 1개 + 감정 1개 + 근거 문장 | 리뷰 수가 아니라 의견 수로 세야 집계가 정확해짐 |
| 불만 원인 (Root cause) | 부정 의견이 생긴 구체적인 이유. 예: 용기 누출 | 로드맵에 올릴 "고쳐야 할 것"의 단위 |
| 용어 사전 (Taxonomy) | 원인의 표준 이름 목록. "leaks", "leaked", "broken pump" → 용기 누출 | 같은 문제가 여러 이름으로 흩어지면 실제보다 작아 보여서 우선순위에서 밀림 |
| 온톨로지 | 어떤 종류의 정보를 쓰고, 무엇이 무엇과 연결될 수 있는지 정한 약속. 이걸 파일로 적어 둔 것을 semantic layer라고 부름 | AI가 매번 다른 이름과 연결을 만들면 결과를 합칠 수 없음 |
| 지식 그래프 | 약속대로 정보를 점(노드)과 선(관계)으로 이어 저장한 것. 지하철 노선도와 비슷함 | "포장 불만 → 어떤 상품 → 어떤 브랜드"처럼 여러 단계를 따라가는 질문에 바로 답할 수 있음 |
| 필수 질문 (Competency question) | 그래프가 반드시 답해야 하는 질문 목록. 시험 문제를 먼저 정하고 공부 범위를 정하는 것과 같음 | 범위가 끝없이 커지는 걸 막고, 성공했는지 판단하는 기준이 됨 |
| 양식 강제 추출 | AI에게 객관식 답안지를 주고 보기 안에서만 고르게 하는 것 | 주관식으로 두면 같은 리뷰에도 매번 다른 답이 나옴 |
| 재현성 | 같은 리뷰를 여러 번 넣어도 같은 답이 나오는 정도 | 매번 답이 다르면 그 숫자로 의사결정을 할 수 없음 |

**예시로 한 번에 보기 (가상의 리뷰)**

```text
리뷰 (별점 3): "The scent is lovely, but the pump leaked and I lost half the bottle."

의견 1   속성: 향(scent)        감정: 긍정                    근거: "The scent is lovely"
의견 2   속성: 포장(packaging)  감정: 부정  원인: 용기 누출   근거: "the pump leaked"

연결     리뷰 → 상품 → 브랜드 / 포장 → CS팀 담당
```

- [ ] 시작 전 5분 동안 이 예시를 보고 팀원들이 같은 그림을 그리는지 확인한다

## 3. 해결 방안: 온톨로지 우선 파이프라인

온톨로지를 먼저 고정하고 각 단계를 AI·코드·사람 중 하나에 맡겨서, LLM의 변동성이 그래프까지 번지지 않게 막습니다.

&#91;embedded content: 온톨로지 우선 파이프라인 · 5단계, 사람 검토 2곳\]

- AI는 판단이 필요한 단계(리뷰 텍스트 → aspect·polarity)에만 씁니다.
- 적재는 결정론적 코드(`MERGE`)라서 같은 입력이면 항상 같은 그래프가 나옵니다.
- 사람은 스키마 승인과 검증 게이트 두 곳에만 들어갑니다. 슬라이드 토론 질문 Q2(사람 검토가 필요한 단계)의 답이 이 두 지점입니다.

* [ ] 슬라이드에는 이 그림과 위 세 줄만 넣는다

## 4. 데이터셋

[Amazon Reviews 2023](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023)의 All\_Beauty 카테고리에서 리뷰 2,000건만 샘플링해서 씁니다.

**왜 이 데이터인가**

- Amazon Reviews 2023은 리뷰에 상품 메타데이터(상품명, 스토어, 카테고리, 가격)를 붙일 수 있어서 Review–Product–Brand 관계를 만들 수 있습니다.
- All\_Beauty는 메타 기준 상품 112,590개, 리뷰 파일 326.6 MB로 작은 편입니다. 향, 질감, 포장처럼 aspect가 분명해서 추출 결과를 사람이 판단하기 쉽습니다.

**사용할 필드**

| 파일 | 필드 | 그래프에서의 쓰임 |
| --- | --- | --- |
| 리뷰 (`raw/review_categories/All_Beauty.jsonl`) | `text`, `title` | LLM 추출 입력 |
| 리뷰 | `rating`, `timestamp`, `verified_purchase`, `helpful_vote` | Review 노드 속성 |
| 리뷰 | `parent_asin` | Review → Product 연결 키 |
| 메타 (`raw/meta_categories/meta_All_Beauty.jsonl`) | `parent_asin`, `title`, `price`, `average_rating` | Product 노드 |
| 메타 | `store` | Brand 노드(스토어명을 브랜드 대용으로 사용) |
| 메타 | `categories` | 이번엔 사용하지 않음(부록: 확장) |

**샘플링 규칙 (제안)**

1. 리뷰가 많은 상품 상위 50개를 고릅니다. 상품당 리뷰가 몰려야 상품·브랜드 단위 질문에 답이 나옵니다.
2. 본문 20단어 이상인 리뷰만 남깁니다.
3. 별점별로 층화해서 총 2,000건을 뽑습니다(부정 리뷰가 너무 적으면 이슈가 안 보임).
4. 그중 50건은 정답셋(gold set)으로 따로 떼어 사람이 직접 라벨링합니다.
5. `random_state`를 고정하고 샘플 ID 목록을 파일로 저장합니다.

- [ ] 리뷰·메타 jsonl 두 파일을 내려받았다
- [ ] `parent_asin`으로 조인했을 때 메타가 빠진 리뷰 비율을 확인했다
- [ ] `store` 값이 비어 있는 상품 비율을 확인했다(높으면 Brand 노드는 선택 항목으로 내림)
- [ ] 샘플 2,000건 + gold 50건을 저장했다
- [ ] 데이터 출처(Hou et al., 2024, arXiv:2403.03952)를 발표 자료에 넣었다

## 5. 환경 구축

실험 전에 도구 설치, CQ 확정, semantic layer v0 승인까지 끝내야 합니다. 이 세 가지가 실험의 통제 조건입니다.

### 5-1. 설치

| 도구 | 용도 | 비고 |
| --- | --- | --- |
| Python 3.10+ | 전체 실행 | Jupyter 또는 Claude Code |
| `huggingface_hub` | 원본 jsonl 다운로드 | 이 데이터셋은 로딩 스크립트 방식이라 `load_dataset` 대신 `hf_hub_download`로 파일을 직접 받는 편이 안전 |
| `pandas`, `pyyaml` | 샘플링, semantic layer 읽기 |  |
| `pydantic` | 추출 결과 스키마 검증 | 검증 게이트 |
| `anthropic` (또는 `openai`) | LLM 추출 | 조건 A·B 모두 같은 모델 사용 |
| `neo4j` | 그래프 적재·질의 | Python 드라이버 |
| `scikit-learn` | 일치율, precision/recall 계산 |  |
| Neo4j AuraDB Free | 그래프 DB + 브라우저 시각화 | 계정 생성 후 URI, 비밀번호 저장 |
| (선택) `networkx`, `pyvis` | AuraDB를 못 쓸 때 로컬 시각화 |  |

```bash
pip install huggingface_hub pandas pyyaml pydantic anthropic neo4j scikit-learn python-dotenv
```

```text
ontology-exp/
├── semantic_layer.yaml   # 온톨로지 v0 (사람이 승인한 버전만 커밋)
├── data/                 # 원본, 샘플 2,000건, gold 50건
├── extract_a.py          # 조건 A: 자유형 추출
├── extract_b.py          # 조건 B: 스키마 강제 추출
├── validate.py           # pydantic 검증 + 동의어 정규화
├── load_graph.py         # Cypher MERGE 적재
├── cq.cypher             # competency question 질의
└── runs/                 # 실행별 결과 + 로그
```

### 5-2. Competency questions

모두 이번 데이터만으로 답할 수 있는 질문입니다. 이 목록에 없는 개체나 관계는 온톨로지에 넣지 않습니다.

| ID | 질문 | 쓰는 팀 · 용도 | 따라가는 경로 |
| --- | --- | --- | --- |
| CQ1 | 부정 의견이 가장 많은 불만 원인 Top 5는 무엇이고, 각각 몇 개 상품에 퍼져 있나? | 제품 · 로드맵 우선순위 | 의견 → 원인, 리뷰 → 상품 |
| CQ2 | 별점 4점 이상인데도 부정 의견이 달린 상품과 그 원인은? | 마케팅·제품 · 숨은 리스크 | 리뷰(별점) → 의견 → 원인 |
| CQ3 | 포장 관련 부정 의견 비율이 가장 높은 브랜드 Top 5는? | CS·영업 · 협력사 관리 | 의견 → 속성, 리뷰 → 상품 → 브랜드 |
| CQ4 (선택) | 최근 1년 동안 부정 의견이 가장 많이 늘어난 원인은? | 제품 · 추세 | 리뷰(날짜) → 의견 → 원인 |

CQ1이 로드맵 우선순위의 근거가 되는 질문입니다. Cypher로 쓰면 아래와 같고, 조건 A 그래프는 실행마다 이름이 달라서 이 쿼리를 미리 쓸 수 없다는 점이 비교 포인트입니다.

```cypher
MATCH (r:Review)-[:HAS_OPINION]->(o:Opinion {polarity:'negative'})-[:CAUSED_BY]->(c:RootCause),
      (r)-[:ABOUT]->(p:Product)
WHERE c.id <> 'UNMAPPED'
RETURN c.label AS root_cause,
       count(o) AS negative_opinions,
       count(DISTINCT p) AS products_affected
ORDER BY negative_opinions DESC LIMIT 5
```

### 5-3. 온톨로지 v0 (semantic\_layer.yaml)

리뷰 → 의견(속성 + 감정 + 원인) → 상품 → 브랜드로 이어지는 구조입니다. 불만 원인의 표준 목록은 `taxonomy.md`로 따로 두되, 이 YAML을 기준으로 생성해서 두 파일이 어긋나지 않게 합니다.

```yaml
version: 0.2
nodes:
  Review:    {key: review_id,    # 원본에 없음: user_id+parent_asin+timestamp로 생성
              props: [rating, timestamp, verified_purchase, helpful_vote]}
  Product:   {key: parent_asin, props: [title, price, average_rating]}
  Brand:     {key: name, source: meta.store}
  Opinion:   {key: opinion_id,   # 리뷰 하나에 여러 개: 속성 1개 + 감정 1개의 쌍
              props: [polarity, evidence]}
  Aspect:    {key: name, enum: [effectiveness, scent, texture, skin_reaction,
                                packaging, price_value, shipping, authenticity]}
  RootCause: {key: id, source: taxonomy.md, fallback: UNMAPPED}
  Team:      {key: name, enum: [product, cs, marketing]}
relations:
  - (Review)-[:ABOUT]->(Product)
  - (Product)-[:SOLD_BY]->(Brand)
  - (Review)-[:HAS_OPINION]->(Opinion)
  - (Opinion)-[:ON_ASPECT]->(Aspect)
  - (Opinion)-[:CAUSED_BY]->(RootCause)   # 부정 의견에만, 원인이 원문에 있을 때만
  - (Aspect)-[:OWNED_BY]->(Team)
rules:
  polarity: [positive, negative, neutral]   # 속성 단위라 mixed는 없음
  evidence: 원문에 그대로 있는 구절만 허용
  root_cause: taxonomy.md의 ID 중 선택, 없으면 UNMAPPED + 원문 구절 저장
ownership:
  product: [effectiveness, scent, texture, skin_reaction]
  cs: [packaging, shipping, authenticity]
  marketing: [price_value]
```

- [ ] 패키지 설치, `.env`에 API 키와 AuraDB URI·비밀번호를 넣었다
- [ ] AuraDB에 접속해서 `RETURN 1`이 실행된다
- [ ] CQ 3개(+선택 1개)를 팀원과 합의했다
- [ ] gold 50건을 읽고 속성(aspect) 목록과 불만 원인(taxonomy) 목록을 조정했다
- [ ] `semantic_layer.yaml` v0를 승인하고 이후 실험 중에는 바꾸지 않기로 했다

## 6. 실험 계획

리뷰 300건에 자유형(A)과 스키마 강제(B) 추출을 각각 3회씩 돌려 7개 지표로 비교하고, 그래프는 B 결과 2,000건으로 만듭니다.

**가설**

- H1. B는 A보다 실행 간 일치율이 높다.
- H2. B는 A보다 노드 종류가 적고, 불만 원인이 덜 흩어진다.
- H3. 필수 질문 CQ1–3을 모두 Cypher로 답할 수 있는 건 B 그래프뿐이다.

**조건**

| 항목 | 조건 A: 자유형 (주관식) | 조건 B: 양식 강제 (객관식) |
| --- | --- | --- |
| 프롬프트 | "리뷰에서 개체와 관계를 추출해 triple로 답하라" | 온톨로지 v0 + 속성 목록 + `taxonomy.md` 원인 목록 포함 |
| 출력 형식 | 자유 JSON triple | tool use / JSON schema. 의견마다 aspect, polarity, root\_cause\_id, evidence |
| 후처리 | 없음 | pydantic 검증 + 근거 구절 원문 대조 |
| 적재 | 같은 `load_graph.py`(타입을 그대로 label로 사용) | 같은 `load_graph.py` |

통제 변인: 같은 모델·버전, 같은 리뷰 300건과 순서, temperature 0, 호출당 리뷰 수 동일. 두 조건 모두 temperature 0으로 두어야 차이가 스키마 때문인지 난수 때문인지 구분됩니다.

**지표**

| 지표 | 쉽게 말하면 | 계산 방법 | 판단 기준 (제안) |
| --- | --- | --- | --- |
| 스키마 준수율 | 약속한 양식대로 답했나 | 온톨로지에 정의된 타입만 쓴 추출 비율 | B ≥ 95% |
| 실행 간 일치율 | 같은 리뷰에 같은 답을 했나 | 3회 추출한 (속성, 감정) 쌍 집합의 Jaccard 평균 | B가 A보다 높음 |
| 노드 종류 수 | 이름이 제멋대로 늘어났나 | 그래프에 생긴 label 종류 수 | B = 온톨로지 노드 7종 |
| 원인 파편화 | 같은 문제가 여러 이름으로 흩어졌나 | A: 고유 원인 이름 수 / B: UNMAPPED 비율 | B의 UNMAPPED ≤ 15% |
| 복합 리뷰 분리율 | 좋은 점·나쁜 점이 섞인 리뷰를 나눠 냈나 | gold 중 혼합 리뷰에서 의견을 2개 이상으로 분리한 비율 | 기준 없이 기록 |
| 정확도 | 사람이 만든 정답과 얼마나 맞나 | gold 50건 대비 속성·감정·원인 precision / recall | 기준 없이 기록 |
| CQ 답변 가능 수 | 그래프가 쓸모 있나 | Cypher로 답할 수 있는 CQ1–3 개수 (0–3) | B = 3 |

보조 기록: 토큰 수, 소요 시간, 실패한 호출 수.

**시간 배분 (3시간)**

1. 0:00–0:20 — 환경·데이터 확인, 샘플 저장
2. 0:20–0:45 — gold 50건 라벨링(팀원끼리 나눠서), semantic layer v0 승인 **\[사람\]**
3. 0:45–1:30 — 추출 A·B 각 3회(300건), B 1회(나머지 1,700건)
4. 1:30–2:00 — 검증 게이트, 지표 계산, 오류 샘플 검수 **\[사람\]**
5. 2:00–2:30 — Neo4j 적재, CQ 질의
6. 2:30–3:00 — 결과 정리, 실패·개선점 기록

- [ ] 본 실행 전에 10건으로 비용과 소요 시간을 추정했다
- [ ] 판단 기준을 실험 전에 확정했다(결과를 보고 기준을 바꾸지 않기)

## 7. 실험 내용

여섯 단계를 순서대로 체크하면서 진행하고, 결과와 오류는 맨 아래 두 표에 바로 기록합니다.

### Step 1. 데이터 준비

- [ ] `hf_hub_download(repo_id="McAuley-Lab/Amazon-Reviews-2023", repo_type="dataset", filename="raw/review_categories/All_Beauty.jsonl")`로 리뷰를, 같은 방식으로 `raw/meta_categories/meta_All_Beauty.jsonl`을 받는다
- [ ] `review_id`를 `user_id + parent_asin + timestamp`로 만든다
- [ ] 샘플링 규칙을 적용해 `sample_2000`, `repro_300`, `gold_50` 세 파일을 저장한다

### Step 2. 정답셋과 semantic layer **\[사람\]**

- [ ] gold 50건의 리뷰마다 의견(속성, 감정, 원인)을 직접 라벨링한다
- [ ] 두 사람이 같은 10건을 따로 라벨링해 사람 간 일치율을 구한다. AI 일치율을 해석할 때 상한선이 됩니다
- [ ] Claude에 리뷰 30건을 주고 불만 원인 목록 초안을 받은 뒤, 사람이 정리해 `taxonomy.md` v0를 확정한다
- [ ] 5-3의 온톨로지 v0를 승인하고, 실험이 끝날 때까지 바꾸지 않는다

### Step 3. 추출

- [ ] 조건 A·B 프롬프트를 `prompts/` 폴더에 파일로 고정한다
- [ ] 조건 B의 답안지(출력 스키마)를 의견마다 `aspect`, `polarity`, `root_cause_id`(taxonomy ID 또는 UNMAPPED), `evidence`로 만든다
- [ ] 10건 dry run으로 비용·시간을 확인한다
- [ ] 실행마다 `runs/{조건}_{회차}.jsonl`로 저장하고 모델명·실행 시각을 함께 남긴다

### Step 4. 검증 게이트 **\[사람\]**

- [ ] pydantic 검증 실패 건수를 세고, 재시도는 1회만 하며 재시도 결과는 따로 표시한다
- [ ] `evidence` 구절이 실제 원문에 있는지 문자열 검사하고, 없으면 환각으로 표시한다
- [ ] 6장의 지표 7개를 계산한다
- [ ] UNMAPPED로 남은 원문 구절을 모아, 3번 이상 반복되는 표현은 taxonomy 새 항목 후보로 기록한다(실험 중에는 반영하지 않음)
- [ ] 불일치 상위 10건을 읽고 원인을 ① 리뷰 자체가 모호 ② 양식·목록 부족 ③ AI 오류로 분류한다

### Step 5. 그래프 적재와 CQ 질의

- [ ] 적재 전에 노드 키마다 `CREATE CONSTRAINT ... IS UNIQUE`를 걸어 둔다
- [ ] `CREATE` 대신 `MERGE`만 쓴다
- [ ] 같은 파일을 두 번 적재해도 노드·관계 수가 변하지 않는지 확인한다
- [ ] CQ1–3을 A 그래프와 B 그래프에 각각 실행하고 결과 화면을 캡처한다

### Step 6. 결과 기록

| 지표 | 조건 A | 조건 B | 메모 |
| --- | --- | --- | --- |
| 스키마 준수율 (%) |  |  |  |
| 실행 간 일치율 (Jaccard) |  |  |  |
| 노드 종류 수 |  |  |  |
| 원인 파편화 (A: 고유 원인 수 / B: UNMAPPED %) |  |  |  |
| 복합 리뷰 분리율 (%) |  |  |  |
| 정확도 (precision / recall) |  |  |  |
| CQ 답변 가능 수 (0–3) |  |  |  |
| 토큰 수 / 소요 시간 |  |  |  |

**오류 로그** (실패도 과제에 포함할 수 있으니 그대로 남기세요)

| 단계 | 발생한 오류·예상과 다른 결과 | 원인 | 조치 / 다음에 바꿀 점 |
| --- | --- | --- | --- |
|  |  |  |  |

## 부록. 이후 확장 가능한 부분

수집한 아이디어 중 이번 데이터로는 입증하기 어려운 것들입니다. 발표에서는 슬라이드 7 끝에 "다음 단계" 한 줄로만 언급합니다.

| 항목 | 이번에 뺀 이유 | 실험하려면 필요한 것 |
| --- | --- | --- |
| 고객 이탈 방지 | 이탈 여부(재구매·해지) 데이터가 없고, 리뷰를 여러 번 쓴 고객도 드묾 | 구매 이력, CRM, 해지 기록 |
| 이탈 위험 플래그 (`is_churn_risk`) | 실제 이탈과 맞는지 확인할 방법이 없음. 규칙이 정해져 있어 AI 대신 코드로 계산해야 함 | 위 데이터 + 플래그와 실제 이탈 비교 |
| 고객(Customer)·고객 세그먼트 | 대부분 고객이 리뷰 1건뿐이고 세그먼트 정보가 없음 | 같은 고객을 여러 접점에서 이어 볼 수 있는 ID |
| 접점·채널 (Touchpoint) | 채널이 Amazon 리뷰 하나뿐 | CS 상담, 앱스토어, 설문 등 2개 이상 채널 |
| 감정 강도(1–5)·세부 감정(분노, 불안 등) | 사람끼리도 판단이 갈려 재현성 비교를 흐림 | gold 라벨러 간 일치율이 충분히 높은지 먼저 확인 |
| 상품 카테고리 계층 | 필수 질문(CQ)에 쓰이지 않음 | 카테고리 간 비교 질문이 생길 때 |
| JSON-LD / RDF 출력 | Neo4j(property graph)에 넣을 때는 이점이 없음 | 외부 시스템과 데이터를 주고받아야 할 때 |
| 스킬 간 공유 메모리 | 그래프가 먼저 안정적이어야 다른 스킬이 믿고 읽을 수 있음 | 같은 그래프를 읽는 후속 스킬(예: 로드맵 우선순위 계산, 이탈 알림) |

### 질의 자동화 후보: NVIDIA Auto Ontology

Auto Ontology는 리뷰 텍스트에서 의견을 뽑는 도구가 아니라, 추출이 끝난 테이블을 비즈니스 팀이 자연어로 질문할 수 있게 만드는 도구입니다. 이번 3시간 실험에는 넣지 않고, 추가 과제로만 둡니다. (2026-12-02 기준)

**무엇인가**

- 회사 데이터베이스의 메타데이터를 읽어 비즈니스 온톨로지를 자동으로 만들고, 시스템마다 다른 정의를 맞춰 AI 에이전트에게 제공하는 오픈소스 도구입니다(Apache-2.0, 2026년 10월 발표).
- AI가 초안을 만들면, 전문가가 실제 질문으로 테스트해 용어·설명을 **인증**합니다. 우리 파이프라인의 "AI 초안 → 사람 승인"과 같은 구조입니다.
- 자연어 질문을 SQL로 바꿔 답하며, 답과 함께 SQL·실행 단계·결과 행을 돌려줍니다.
- MCP 서버(읽기 전용), REST API, 에이전트 스킬 3개(setup, management, query)를 제공합니다.

**우리 실험과 비교**

| 항목 | 우리 실험 | Auto Ontology |
| --- | --- | --- |
| 입력 | 비정형 리뷰 텍스트 | 정형 데이터베이스만 (Postgres, DuckDB, Snowflake 등) |
| 온톨로지 만드는 법 | 사람이 YAML로 직접 정의 | 테이블·컨럼·쿼리 이력에서 자동 생성 후 사람이 인증 |
| 저장·질의 | Neo4j + Cypher | Postgres(pgvector) + SQL |
| 범위 | 추출의 재현성 검증 | 비즈니스 팀 질의의 정확성 |
| 필요한 환경 | Python + AuraDB Free | Docker Compose, Postgres 17, NVIDIA API 키 |

**우리 파이프라인에 연결하는 방법**

1. 우리 파이프라인으로 리뷰에서 의견·원인을 추출한다.
2. 결과를 DuckDB나 Postgres 테이블(reviews, opinions, products)로 저장한다.
3. Auto Ontology가 그 테이블 위에 비즈니스 용어층을 만들고, 사람이 정의를 인증한다.
4. 비즈니스 팀은 MCP로 자연어 질문을 하고, 답과 함께 SQL·근거를 받는다.

역할 분담: 우리는 "텍스트 → 구조"를, Auto Ontology는 "구조 → 질문 가능한 데이터"를 맡습니다.

**주의할 점**

- README 스스로 "잘 모델링된 소스 하나와 고정된 질문 세트"라면 직접 SQL로도 충분할 수 있다고 합니다. 이번 실험 규모가 그 경우입니다.
- 인증한 수정은 다음 컴파일에도 유지되지만, 테이블 조인 선택은 컴파일할 때마다 다시 고릅니다. "AI가 만드는 구조는 매번 달라질 수 있다"는 우리 문제의식과 같은 지점이라 토론거리로 좋습니다.
- 성능 근거는 리더보드 배지(BEAVER 1위, BIRD-Interact 2위)뿐이고, 비교 평가 저장소도 구체적 수치는 밝히지 않습니다. 발표된 지 오래되지 않아 검증 사례가 적습니다.
- 수집(ingestion) 서비스에 자체 인증이 없어 포트를 사설 네트워크에만 열어야 합니다.
- 스킬은 서명되지 않은 서드파티 허브 대신 공식 경로(`npx skills add NVIDIA/skills`)로 설치합니다.
- "텍스트에서 지식 그래프를 자동 생성한다"고 소개하는 블로그 글이 있지만, 공식 README와 맞지 않습니다.

**추가 과제 (시간이 남는 팀)**

- [ ] B 조건 추출 결과를 DuckDB 테이블 3개(reviews, opinions, products)로 저장한다
- [ ] Auto Ontology Quickstart(Docker Compose)를 띄우고 그 DuckDB를 연결한다
- [ ] 자동 생성된 온톨로지를 5-3의 우리 YAML과 비교해 다른 점을 기록한다
- [ ] CQ1을 자연어로 질문하고, Neo4j Cypher 결과와 같은 답이 나오는지 확인한다

출처: [NVIDIA/auto-ontology README](https://github.com/NVIDIA/auto-ontology) · [NVIDIA Auto Ontology Explained (oflight)](https://www.oflight.co.jp/en/columns/nvidia-auto-ontology-semantic-layer-ai-agents-2026) · [NVIDIA Skills](https://build.nvidia.com/skills.md)
