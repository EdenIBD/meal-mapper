CREATE CONSTRAINT product_code IF NOT EXISTS
FOR (n:Product) REQUIRE n.code IS UNIQUE;

CREATE CONSTRAINT brand_tag IF NOT EXISTS
FOR (n:Brand) REQUIRE n.tag IS UNIQUE;

CREATE CONSTRAINT category_tag IF NOT EXISTS
FOR (n:Category) REQUIRE n.tag IS UNIQUE;

CREATE CONSTRAINT ingredient_tag IF NOT EXISTS
FOR (n:Ingredient) REQUIRE n.tag IS UNIQUE;

CREATE CONSTRAINT allergen_tag IF NOT EXISTS
FOR (n:Allergen) REQUIRE n.tag IS UNIQUE;

CREATE CONSTRAINT additive_tag IF NOT EXISTS
FOR (n:Additive) REQUIRE n.tag IS UNIQUE;

CREATE CONSTRAINT label_tag IF NOT EXISTS
FOR (n:Label) REQUIRE n.tag IS UNIQUE;

CREATE CONSTRAINT fact_id IF NOT EXISTS
FOR (n:Fact) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT source_id IF NOT EXISTS
FOR (n:Source) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT agent_id IF NOT EXISTS
FOR (n:Agent) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT foodgraph_metadata_id IF NOT EXISTS
FOR (n:FoodGraphMetadata) REQUIRE n.id IS UNIQUE;

CREATE VECTOR INDEX product_embedding IF NOT EXISTS
FOR (p:Product) ON (p.embedding)
OPTIONS {indexConfig: {
  `vector.dimensions`: 768,
  `vector.similarity_function`: 'cosine'
}};
