import { api } from "./api";
import type { ExternalRecipeItem, RecipeDiet } from "./types";

const RECIPE_DIETS = new Set<RecipeDiet>([
  "balanced",
  "high-protein",
  "high-fibre",
  "low-sugar",
  "plant-based",
  "vegetarian",
  "quick",
]);

const RECIPE_STYLE_PATTERN =
  /\b(balanced|echilibrat|high[- ]?protein|protein|proteina|high[- ]?fibre|fibre|fibra|low[- ]?sugar|zahar|plant[- ]?based|vegetarian|quick|rapid)\b/i;

export interface RecipeSuggestion {
  id: string;
  kind: "external" | "generated";
  title: string;
  summary: string;
  image?: ExternalRecipeItem["image"];
  ingredients: string[];
  time: string;
  servings: string;
  dietTags: string[];
  reviewedLinks: number;
  productMatches: number;
  sourceLabel: string;
  sourceUrl?: string;
  externalRecipe?: ExternalRecipeItem;
  studioIntent: string;
}

export interface RecipeSuggestionResult {
  query: string;
  requestedDiet?: RecipeDiet;
  totalMatches: number;
  suggestions: RecipeSuggestion[];
}

export function inferRecipeDiet(value: string): RecipeDiet | undefined {
  const normalized = value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
  if (/\b(high[- ]?protein|multa proteina|proteic[ae]?)\b/.test(normalized)) return "high-protein";
  if (/\b(high[- ]?fibre|multe fibre|fibra)\b/.test(normalized)) return "high-fibre";
  if (/\b(low[- ]?sugar|putin zahar|fara zahar)\b/.test(normalized)) return "low-sugar";
  if (/\b(plant[- ]?based|vegan)\b/.test(normalized)) return "plant-based";
  if (/\bvegetarian\b/.test(normalized)) return "vegetarian";
  if (/\b(quick|rapid|repede)\b/.test(normalized)) return "quick";
  if (/\b(balanced|echilibrat)\b/.test(normalized)) return "balanced";
  return undefined;
}

export function normalizeRecipeQuery(value: string) {
  const normalized = value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/\bovaz\b/g, "oat")
    .replace(/\bmere?\b/g, "apple")
    .replace(/\bpui\b/g, "chicken")
    .replace(/\blapte\b/g, "milk")
    .replace(/\bciocolata\b/g, "chocolate")
    .replace(/\bcartofi?\b/g, "potato")
    .replace(/\brosii?\b/g, "tomato")
    .replace(/\boua?\b/g, "egg");
  return normalized
    .replace(
      /\b(da-mi|da|mi|vreau|cauta|gaseste|arata|fac[ai]?|find|show|give|me|retete?|recipes?|with|using|cu|din|pentru|multa?|mult|high|protein|proteina|proteic[ae]?|fibre|fibra|balanced|echilibrat|quick|rapid|repede|produse?|products?|foodgraph|meal mapper)\b/g,
      " ",
    )
    .replace(/\b\d+\b/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function isRecipeRequest(value: string) {
  const normalized = value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
  return /\b(retet\w*|recipe\w*|gat\w*|cook\w*|meal\w*)\b/.test(normalized);
}

function requestedLimit(value: string) {
  const parsed = Number(value.match(/\b(\d{1,2})\b/)?.[1] || 5);
  return Math.max(1, Math.min(parsed, 20));
}

export async function searchFoodGraphRecipes({
  query,
  diet,
}: {
  query: string;
  diet?: unknown;
}) {
  const originalQuery = query.trim();
  const normalizedQuery = normalizeRecipeQuery(originalQuery);
  const suppliedDiet = String(diet || "").trim() as RecipeDiet;
  const requestedDiet = RECIPE_DIETS.has(suppliedDiet)
    ? suppliedDiet
    : inferRecipeDiet(originalQuery);
  const explicitlyRequestedStyle = RECIPE_STYLE_PATTERN.test(
    originalQuery
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, ""),
  );

  if (requestedDiet && explicitlyRequestedStyle && !normalizedQuery) {
    const result = await api.generateRecipe({
      prompt:
        originalQuery ||
        `Create a practical ${requestedDiet.replace("-", " ")} recipe from Meal Mapper products.`,
      diet: requestedDiet,
      servings: 1,
      excluded_declared_allergens: [],
    });
    return {
      mode: "foodgraph-product-recipe" as const,
      recipe: {
        name: result.recipe.name,
        description: result.recipe.description,
        time_minutes: result.recipe.total_time_minutes,
        diet: requestedDiet,
        ingredients: result.ingredients.map((ingredient) => ({
          ingredient: ingredient.name,
          grams: ingredient.grams,
          product: ingredient.product.name,
          declared_allergens: ingredient.declared_allergens,
        })),
        steps: result.steps.map((step) => step.instruction),
        nutrition_per_serving: result.nutrition.per_serving,
        warnings: result.warnings,
      },
    };
  }

  const result = await api.externalRecipes(
    normalizedQuery,
    requestedLimit(originalQuery),
    0,
  );
  const recipes = normalizedQuery === "oat"
    ? result.recipes.filter((recipe) =>
        [recipe.title, ...recipe.ingredients].some((value) =>
          /\boat(?:s|meal)?\b/i.test(value),
        ),
      )
    : result.recipes;
  return {
    mode: "reviewed-recipe-catalog" as const,
    query: originalQuery,
    total_matches: normalizedQuery === "oat" ? recipes.length : result.total,
    recipes: recipes.map((recipe) => ({
      title: recipe.title,
      id: recipe.id,
      summary: recipe.summary,
      ingredients: recipe.ingredients,
      ingredient_lines: recipe.ingredient_lines,
      steps: recipe.steps.slice(0, 6),
      time: recipe.time,
      servings: recipe.servings,
      image: recipe.image,
      diet_tags: recipe.diet_tags,
      reviewed_ingredient_count: recipe.reviewed_ingredient_count,
      candidate_product_count: recipe.candidate_product_count,
      matching_foodgraph_products: recipe.candidate_products.map(
        (product) => product.name,
      ),
      source_url: recipe.revision_url,
      source: recipe.source,
      external_recipe: recipe,
    })),
    source: result.source,
    requested_diet: requestedDiet,
  };
}

export function toRecipeSuggestionResult(
  result: Awaited<ReturnType<typeof searchFoodGraphRecipes>>,
  originalRequest: string,
): RecipeSuggestionResult {
  if (result.mode === "foodgraph-product-recipe") {
    return {
      query: originalRequest,
      requestedDiet: result.recipe.diet,
      totalMatches: 1,
      suggestions: [{
        id: `generated-${result.recipe.name}`,
        kind: "generated",
        title: result.recipe.name,
        summary: result.recipe.description,
        ingredients: result.recipe.ingredients.map((item) => item.ingredient),
        time: `${result.recipe.time_minutes} min`,
        servings: "1",
        dietTags: [result.recipe.diet],
        reviewedLinks: result.recipe.ingredients.length,
        productMatches: result.recipe.ingredients.length,
        sourceLabel: "Meal Mapper products",
        studioIntent: originalRequest,
      }],
    };
  }
  return {
    query: originalRequest,
    requestedDiet: result.requested_diet,
    totalMatches: result.total_matches,
    suggestions: result.recipes.map((recipe) => ({
      id: recipe.id,
      kind: "external" as const,
      title: recipe.title,
      summary: recipe.summary,
      image: recipe.image,
      ingredients: recipe.ingredient_lines.length
        ? recipe.ingredient_lines
        : recipe.ingredients,
      time: recipe.time,
      servings: recipe.servings,
      dietTags: recipe.diet_tags,
      reviewedLinks: recipe.reviewed_ingredient_count,
      productMatches: recipe.candidate_product_count,
      sourceLabel: recipe.source.name,
      sourceUrl: recipe.source_url,
      externalRecipe: recipe.external_recipe,
      studioIntent: originalRequest,
    })),
  };
}

export function recipeResponseMarkdown(
  result: Awaited<ReturnType<typeof searchFoodGraphRecipes>>,
) {
  if (result.mode === "foodgraph-product-recipe") {
    const ingredients = result.recipe.ingredients
      .map((item) => `- ${item.grams} g ${item.ingredient}: **${item.product}**`)
      .join("\n");
    const steps = result.recipe.steps
      .map((step, index) => `${index + 1}. ${step}`)
      .join("\n");
    return `## ${result.recipe.name}\n\n${result.recipe.description}\n\n### Ingrediente\n\n${ingredients}\n\n### Pași\n\n${steps}`;
  }
  if (!result.recipes.length) {
    return "Nu am găsit o rețetă potrivită în catalogul Meal Mapper verificat. Încearcă un ingredient mai scurt sau cere un stil precum „high protein”.";
  }
  const recipes = result.recipes.map((recipe, index) => {
    const ingredients = recipe.ingredients.slice(0, 8).join(", ");
    const details = [recipe.time, recipe.servings && `${recipe.servings} porții`]
      .filter(Boolean)
      .join(" · ");
    return `${index + 1}. [${recipe.title}](${recipe.source_url})${details ? ` — ${details}` : ""}\n   ${ingredients}`;
  });
  return `Am găsit ${result.total_matches} rețete potrivite în catalogul verificat:\n\n${recipes.join("\n\n")}`;
}
