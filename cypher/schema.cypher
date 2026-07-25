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

CREATE CONSTRAINT recipe_id IF NOT EXISTS
FOR (n:Recipe) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT recipe_step_id IF NOT EXISTS
FOR (n:RecipeStep) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT ingredient_slot_id IF NOT EXISTS
FOR (n:IngredientSlot) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT recipe_studio_metadata_id IF NOT EXISTS
FOR (n:RecipeStudioMetadata) REQUIRE n.id IS UNIQUE;

// Local-first identity and workspace data. These constraints are additive and
// intentionally separate from the immutable FoodGraph fixture namespace.
CREATE CONSTRAINT foodgraph_user_email IF NOT EXISTS
FOR (n:FoodGraphUser) REQUIRE n.email IS UNIQUE;

CREATE CONSTRAINT foodgraph_auth_session_id IF NOT EXISTS
FOR (n:FoodGraphAuthSession) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT foodgraph_auth_session_token_hash IF NOT EXISTS
FOR (n:FoodGraphAuthSession) REQUIRE n.token_hash IS UNIQUE;

CREATE CONSTRAINT foodgraph_user_recipe_id IF NOT EXISTS
FOR (n:FoodGraphUserRecipe) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT foodgraph_user_recipe_version_id IF NOT EXISTS
FOR (n:FoodGraphUserRecipeVersion) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT foodgraph_interaction_id IF NOT EXISTS
FOR (n:FoodGraphInteraction) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT foodgraph_conversation_id IF NOT EXISTS
FOR (n:FoodGraphConversation) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT recipe_network_source_id IF NOT EXISTS
FOR (n:RecipeNetworkSource) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT external_recipe_id IF NOT EXISTS
FOR (n:ExternalRecipe) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT external_recipe_version_id IF NOT EXISTS
FOR (n:ExternalRecipeVersion) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT ingredient_concept_id IF NOT EXISTS
FOR (n:IngredientConcept) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT ingredient_taxon_tag IF NOT EXISTS
FOR (n:IngredientTaxon) REQUIRE n.tag IS UNIQUE;

CREATE CONSTRAINT ingredient_taxonomy_snapshot_id IF NOT EXISTS
FOR (n:IngredientTaxonomySnapshot) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT usda_pantry_source_id IF NOT EXISTS
FOR (n:USDAPantrySource) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT usda_ingredient_id IF NOT EXISTS
FOR (n:USDAIngredient) REQUIRE n.id IS UNIQUE;

CREATE INDEX foodgraph_interaction_created_at IF NOT EXISTS
FOR (n:FoodGraphInteraction) ON (n.created_at);

CREATE INDEX foodgraph_conversation_updated_at IF NOT EXISTS
FOR (n:FoodGraphConversation) ON (n.updated_at);

CREATE FULLTEXT INDEX product_lexical IF NOT EXISTS
FOR (p:Product) ON EACH [p.name, p.embedding_text];

CREATE VECTOR INDEX product_embedding IF NOT EXISTS
FOR (p:Product) ON (p.embedding)
OPTIONS {indexConfig: {
  `vector.dimensions`: 768,
  `vector.similarity_function`: 'cosine'
}};
