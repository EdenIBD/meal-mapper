// name: cq1_graphrag
MATCH (p:Product)
  SEARCH p IN (VECTOR INDEX product_embedding FOR $query_embedding LIMIT $candidate_count) SCORE AS score
WHERE NOT EXISTS {
  MATCH (p)-[:CONTAINS]->(:Ingredient {tag: 'en:palm-oil'})
}
MATCH (p)-[:IN_CATEGORY]->(c:Category)
WHERE c.tag IN $breakfast_category_tags
OPTIONAL MATCH (p)-[:MADE_BY]->(b:Brand)
OPTIONAL MATCH (p)-[:DECLARES_ALLERGEN]->(a:Allergen)
OPTIONAL MATCH (p)-[:HAS_FACT]->(f:Fact)-[:OBSERVED_IN]->(s:Source)
WHERE f.predicate IN ['brand', 'nutriscore_grade', 'declares_allergen']
OPTIONAL MATCH (f)-[:VALUE_NODE]->(value_node)
OPTIONAL MATCH (f)-[:ATTRIBUTED_TO]->(source_agent:Agent)
RETURN p.code AS code, p.name AS product, p.nutriscore_grade AS nutriscore,
       score, collect(DISTINCT b.tag) AS brands,
       collect(DISTINCT a.tag) AS declared_allergens,
       collect(DISTINCT {
         fact_id: f.id,
         predicate: f.predicate,
         value: coalesce(value_node.tag, f.value_text, toString(f.value_number)),
         source_field: f.source_field,
         source_url: s.url,
         captured_at: s.captured_at,
         source_agent: source_agent.id
       }) AS evidence
ORDER BY score DESC
LIMIT 5;

// name: cq2_text2cypher
MATCH (b:Brand)<-[:MADE_BY]-(p:Product)
WHERE p.nutriscore_grade IN ['a', 'b']
  AND NOT EXISTS {
    MATCH (p)-[:CONTAINS]->(:Ingredient {tag: 'en:palm-oil'})
  }
WITH b, collect(DISTINCT p) AS products
WHERE size(products) >= 2
RETURN b.tag AS brand, size(products) AS product_count,
       [p IN products | p.code] AS product_codes
ORDER BY product_count DESC, brand
LIMIT 20;

// name: cq3_provenance
MATCH (p:Product {code: $code})-[:HAS_FACT]->(f:Fact {predicate: 'declares_allergen'})
      -[:VALUE_NODE]->(a:Allergen {tag: $allergen_tag})
MATCH (f)-[:OBSERVED_IN]->(s:Source)
MATCH (f)-[:ATTRIBUTED_TO]->(g:Agent)
RETURN p.code AS code, a.tag AS declared_allergen, f.source_field AS source_field,
       s.url AS source_url, s.captured_at AS captured_at,
       s.off_last_modified_t AS source_modified_at,
       g.id AS source_agent_id, g.display_name AS source_agent,
       f.confidence AS confidence,
       f.confidence_kind AS confidence_kind
LIMIT 1;

// name: product_neighborhood
MATCH (p:Product {code: $code})-[r]->(n)
WHERE type(r) IN [
  'MADE_BY', 'IN_CATEGORY', 'CONTAINS', 'DECLARES_ALLERGEN',
  'CONTAINS_ADDITIVE', 'HAS_LABEL', 'HAS_FACT'
]
RETURN p.code AS code, type(r) AS relationship, labels(n) AS labels,
       coalesce(n.tag, n.id) AS neighbor,
       n.predicate AS predicate,
       n.source_field AS source_field,
       coalesce(n.value_text, toString(n.value_number)) AS fact_value
ORDER BY relationship, neighbor
LIMIT 100;
