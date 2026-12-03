# taxonomy.md — 불만 원인 표준 목록

> semantic_layer.yaml v0.4에서 자동 생성됨. 직접 고치지 말고 YAML을 고친 뒤 `python build_artifacts.py`.

| ID | 속성 | 이름 | 정의 (프롬프트에 들어가는 문장) |
| --- | --- | --- | --- |
| `RC_INEFFECTIVE` | effectiveness | 효과 없음 | Does not deliver the promised effect (no hold, no color, does not smooth, does not clean, does not heat enough). |
| `RC_TOO_STRONG_EFFECT` | effectiveness | 효과 과함 | Effect is excessive or harsher than wanted (too hot, too strong hold, color too dark, over-dries or damages hair, too powerful). |
| `RC_INCONSISTENT_RESULT` | effectiveness | 결과 불균일 | Works only sometimes or gives uneven results (curls inconsistent, patchy color). |
| `RC_BAD_SMELL` | scent | 불쾌한 냄새 | Unpleasant, chemical, or wrong smell; smell differs from expectation. |
| `RC_TOO_STRONG_SCENT` | scent | 향이 너무 강함 | Fragrance is overpowering or lingers too long. |
| `RC_WRONG_CONSISTENCY` | texture | 제형·질감 문제 | Too watery, too thick, greasy, sticky, too rough, too soft, too stiff. |
| `RC_SKIN_IRRITATION` | skin_reaction | 피부 자극 | Rash, burning, itching, breakouts, allergic reaction, dryness, pain. |
| `RC_WRONG_SIZE` | size_fit | 크기·호환 불일치 | Too small, too large, does not fit the user or other equipment. |
| `RC_STOPPED_WORKING` | durability | 작동 중단·고장 | Device stops working, loses power, malfunctions, lights flicker after some use. |
| `RC_POOR_BUILD` | durability | 내구성·마감 불량 | Falls apart, breaks, cracks, sheds bristles/hair, cheap materials, defective part. |
| `RC_HARD_TO_USE` | usability | 사용 어려움 | Hard to operate, assemble, attach, clip, hold, or change parts; confusing instructions. |
| `RC_HARD_TO_MAINTAIN` | usability | 관리·세척 어려움 | Hard to clean, maintain, refill, or keep in working condition; needs frequent cleaning; replacement parts hard to find. |
| `RC_LEAKAGE` | packaging | 용기 누출 | Container, pump, or cap leaks or spills. |
| `RC_PACKAGING_DEFECT` | packaging | 포장·용기 결함 | Broken pump/dispenser, seal or box problems, hard to open (other than leaks). |
| `RC_OVERPRICED` | price_value | 가격 대비 가치 낮음 | Not worth the price, too little product for the money. |
| `RC_LATE_DELIVERY` | shipping | 배송 지연 | Arrived late or took too long. |
| `RC_DAMAGED_IN_TRANSIT` | shipping | 배송 중 파손·누락 | Arrived broken, crushed, opened, or with items missing from the shipment. |
| `RC_COUNTERFEIT` | authenticity | 가품 의심 | Suspected fake or not the genuine brand product. |
| `RC_NOT_AS_DESCRIBED` | authenticity | 상품 설명과 다름 | Different from listing/photos (color, size claim, quantity, model, version). |
| `RC_POOR_SUPPORT` | customer_service | 고객 응대 불량 | Seller/brand unresponsive or unhelpful; return, refund, replacement, or warranty refused or difficult. |
| `RC_REVIEW_SOLICITATION` | customer_service | 리뷰 강요·권유 | Seller pressures for, or offers incentives for, positive reviews; unwanted contact. |
| `UNMAPPED` | — | 목록에 없는 원인 | 원인이 원문에 있지만 위 ID에 맞지 않음. `cause_phrase`에 원문 구절 저장 |
| `NONE` | — | 원인 없음 | 긍정·중립 의견, 또는 부정이지만 원인이 원문에 없음 |

## 속성 → 담당 팀

| 팀 | 속성 |
| --- | --- |
| product | effectiveness, scent, texture, skin_reaction, size_fit, durability, usability |
| cs | packaging, shipping, authenticity, customer_service |
| marketing | price_value |
