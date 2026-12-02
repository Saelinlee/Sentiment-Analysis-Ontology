// Competency questions. load_graph.py --run-cq 가 ';' 단위로 나눠 실행한다.
// 각 쿼리 앞의 "// CQn" 줄이 이름이다. 조건 A 그래프에도 같은 쿼리를 그대로 실행한다.

// CQ1 부정 의견이 가장 많은 불만 원인 Top 5와 퍼진 상품 수
MATCH (r:Review)-[:HAS_OPINION]->(o:Opinion {polarity:'negative'})-[:CAUSED_BY]->(c:RootCause),
      (r)-[:ABOUT]->(p:Product)
WHERE c.id <> 'UNMAPPED'
RETURN c.label AS root_cause,
       count(o) AS negative_opinions,
       count(DISTINCT p) AS products_affected
ORDER BY negative_opinions DESC LIMIT 5;

// CQ2 별점 4점 이상인데 부정 의견이 달린 상품과 그 원인
MATCH (r:Review)-[:HAS_OPINION]->(o:Opinion {polarity:'negative'}),
      (r)-[:ABOUT]->(p:Product)
WHERE r.rating >= 4
OPTIONAL MATCH (o)-[:CAUSED_BY]->(c:RootCause)
RETURN p.title AS product,
       coalesce(c.label, '(원인 미기재)') AS root_cause,
       count(o) AS negative_opinions
ORDER BY negative_opinions DESC, product LIMIT 10;

// CQ3 포장 관련 부정 의견 비율이 가장 높은 브랜드 Top 5 (의견 5개 이상 브랜드만)
MATCH (b:Brand)<-[:SOLD_BY]-(:Product)<-[:ABOUT]-(:Review)-[:HAS_OPINION]->(o:Opinion)-[:ON_ASPECT]->(a:Aspect)
WITH b, count(o) AS opinions,
     sum(CASE WHEN a.name = 'packaging' AND o.polarity = 'negative' THEN 1 ELSE 0 END) AS packaging_negative
WHERE opinions >= 5 AND packaging_negative > 0
RETURN b.name AS brand, packaging_negative, opinions,
       round(100.0 * packaging_negative / opinions, 1) AS packaging_negative_pct
ORDER BY packaging_negative_pct DESC LIMIT 5;

// CQ4 (선택) 최근 1년(데이터의 마지막 리뷰 기준) 동안 부정 의견이 가장 많이 늘어난 원인
MATCH (r0:Review) WITH max(r0.timestamp) AS t_end
WITH t_end - 365 * 24 * 3600 * 1000 AS t1, t_end - 2 * 365 * 24 * 3600 * 1000 AS t0
MATCH (r:Review)-[:HAS_OPINION]->(o:Opinion {polarity:'negative'})-[:CAUSED_BY]->(c:RootCause)
WHERE c.id <> 'UNMAPPED' AND r.timestamp > t0
WITH c, sum(CASE WHEN r.timestamp > t1 THEN 1 ELSE 0 END) AS last_year,
        sum(CASE WHEN r.timestamp <= t1 THEN 1 ELSE 0 END) AS year_before
RETURN c.label AS root_cause, year_before, last_year, last_year - year_before AS change
ORDER BY change DESC LIMIT 5;
