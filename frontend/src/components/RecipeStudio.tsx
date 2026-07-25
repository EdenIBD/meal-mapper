import {
  ArrowRight,
  Bookmark,
  Calculator,
  Check,
  ChefHat,
  Clock3,
  Database,
  ExternalLink,
  FolderHeart,
  Leaf,
  LoaderCircle,
  PackageOpen,
  Route,
  Search,
  ShieldAlert,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { api } from "../api";
import type {
  ActivityItem,
  ExternalRecipeCatalogResponse,
  ExternalRecipeItem,
  RecipeCatalogResponse,
  RecipeComposeResponse,
  RecipeDiet,
  RecipeIngredient,
  RecipeNutritionValues,
  RecipeStep,
  UserRecipe,
} from "../types";
import { RecipeGraph } from "./RecipeGraph";
import "../recipe-studio.css";

const ALLERGEN_FILTERS = [
  ["en:gluten", "Gluten"],
  ["en:milk", "Milk"],
  ["en:nuts", "Nuts"],
  ["en:soybeans", "Soybeans"],
  ["en:fish", "Fish"],
] as const;

const RECIPE_DIETS: Array<{ id: RecipeDiet; label: string; description: string }> = [
  { id: "balanced", label: "Balanced", description: "A practical everyday mix" },
  { id: "high-protein", label: "High protein", description: "Prioritises higher-protein products" },
  { id: "high-fibre", label: "High fibre", description: "Prioritises higher-fibre products" },
  { id: "low-sugar", label: "Lower sugar", description: "Prefers products with less labelled sugar" },
  { id: "plant-based", label: "Plant based", description: "Builds from plant-based product candidates" },
  { id: "vegetarian", label: "Vegetarian", description: "Avoids fish-based template choices" },
  { id: "quick", label: "Quick", description: "Keeps preparation short" },
];

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function isUserRecipeSnapshot(value: unknown): value is UserRecipe {
  return isRecord(value) && typeof value.id === "string" &&
    (value.latest === null || isRecord(value.latest));
}

function isRecipeComposeSnapshot(value: unknown): value is RecipeComposeResponse {
  return isRecord(value) && isRecord(value.recipe) &&
    Array.isArray(value.ingredients) && Array.isArray(value.steps) &&
    isRecord(value.nutrition);
}

function isExternalSavedReference(recipe: UserRecipe) {
  return (recipe.latest?.body as { kind?: unknown } | undefined)?.kind === "external-reference";
}

export type RecipeSection = "create" | "saved" | "library";

const NUTRITION_LABELS: Array<{
  key: keyof RecipeNutritionValues;
  label: string;
  unit: string;
}> = [
  { key: "energy_kcal", label: "Energy", unit: "kcal" },
  { key: "proteins_g", label: "Protein", unit: "g" },
  { key: "carbohydrates_g", label: "Carbohydrates", unit: "g" },
  { key: "sugars_g", label: "Sugars", unit: "g" },
  { key: "fat_g", label: "Fat", unit: "g" },
  { key: "saturated_fat_g", label: "Saturated fat", unit: "g" },
  { key: "fiber_g", label: "Fibre", unit: "g" },
  { key: "salt_g", label: "Salt", unit: "g" },
];

function readableTag(value: string) {
  return value.replace(/^[a-z]{2}:/, "").replaceAll("-", " ");
}

function readableConflict(value: string) {
  return value.replace(/\ben:([a-z-]+)/g, (_, tag: string) =>
    tag.replaceAll("-", " "),
  );
}

function displayNumber(value: number | null, unit: string) {
  return value === null ? "—" : `${value.toLocaleString(undefined, { maximumFractionDigits: 2 })} ${unit}`;
}

function savedRecipeDate(value?: string) {
  if (!value) return "Saved now";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Saved now" : date.toLocaleDateString();
}

function ProductImage({ source }: { source?: string | null }) {
  const [status, setStatus] = useState<"loading" | "loaded" | "failed">(
    source ? "loading" : "failed",
  );

  useEffect(() => {
    if (status !== "loading") return;
    const timeout = window.setTimeout(() => setStatus("failed"), 4_000);
    return () => window.clearTimeout(timeout);
  }, [status]);

  return (
    <span
      className="recipe-product-visual"
      data-loaded={status === "loaded" || undefined}
      aria-hidden
    >
      <span className="recipe-product-placeholder">
        <PackageOpen />
      </span>
      {source && status !== "failed" ? (
        <img
          src={source}
          alt=""
          data-loaded={status === "loaded" || undefined}
          width="64"
          height="64"
          loading="lazy"
          onLoad={() => setStatus("loaded")}
          onError={() => setStatus("failed")}
        />
      ) : null}
    </span>
  );
}

function SavedRecipeDetail({
  item,
  externalRecipes = [],
}: {
  item?: UserRecipe;
  externalRecipes?: ExternalRecipeItem[];
}) {
  if (!item?.latest) {
    return (
      <div className="recipe-section-empty">
        <FolderHeart aria-hidden />
        <strong>Select a saved recipe</strong>
        <p>Your private drafts will open here with ingredients, nutrition and steps.</p>
      </div>
    );
  }
  const body = item.latest.body as {
    kind?: string;
    recipe?: { requested_servings?: number; total_time_minutes?: number };
    ingredients?: RecipeIngredient[];
    steps?: RecipeStep[];
    nutrition?: { per_serving?: RecipeNutritionValues };
    external_recipe?: {
      title?: string;
      servings?: string;
      time?: string;
      ingredient_lines?: string[];
      steps?: string[];
      image?: ExternalRecipeItem["image"];
    };
  };
  const source = item.latest.source as {
    kind?: string;
    external_recipe_id?: string;
    url?: string;
    revision_url?: string;
    license?: string;
    reviewed_ingredient_count?: number;
    candidate_product_count?: number;
    matched_ingredients?: string[];
    unavailable_ingredients?: string[];
    usda_ingredient_count?: number;
  };
  if (body.kind === "external-reference" && body.external_recipe) {
    const reference = body.external_recipe;
    const liveReference = externalRecipes.find(
      (recipe) => recipe.id === source.external_recipe_id,
    );
    const candidateProductCount =
      source.candidate_product_count ?? liveReference?.candidate_product_count;
    const reviewedIngredientCount =
      source.reviewed_ingredient_count ?? liveReference?.reviewed_ingredient_count;
    const matchedIngredients = source.matched_ingredients ?? liveReference?.matched_concepts.map(
      (match) => match.ingredient,
    ) ?? [];
    const unavailableIngredients = source.unavailable_ingredients ?? liveReference?.unresolved_ingredients ?? [];
    const usdaIngredientCount = source.usda_ingredient_count ?? liveReference?.usda_ingredient_count ?? 0;
    const availabilityNote = unavailableIngredients.length
      ? `Unavailable in your current snapshot: ${unavailableIngredients.join(", ")}. Any product candidates only match other ingredients such as ${matchedIngredients.join(", ") || "pantry items"}.`
      : usdaIngredientCount
        ? `${usdaIngredientCount} ingredient${usdaIngredientCount === 1 ? " is" : "s are"} covered by the USDA generic pantry. Nutrition remains per 100g unless the source supplies auditable quantities.`
      : candidateProductCount === 0
        ? "None of this reference's ingredients is backed by a product in your current Meal Mapper snapshot. It is saved for inspiration only."
        : "This Wikibooks recipe was not generated from your Meal Mapper product snapshot. Treat it as a source reference, not an available meal.";
    return (
      <article className="saved-recipe-detail saved-external-detail">
        {reference.image?.path ? (
          <img
            src={reference.image.path}
            alt={`${reference.title || item.latest.title} from Wikibooks`}
            width="960"
            height="540"
          />
        ) : null}
        <header>
          <div>
            <span>Saved source reference</span>
            <h2>{item.latest.title}</h2>
            <p>{item.latest.summary}</p>
          </div>
          <dl>
            <div><dt>Servings</dt><dd>{reference.servings || "—"}</dd></div>
            <div><dt>Time</dt><dd>{reference.time || "—"}</dd></div>
            <div><dt>Version</dt><dd>{item.latest.number}</dd></div>
          </dl>
        </header>
        <div className="saved-recipe-columns">
          <section>
            <h3>Ingredients</h3>
            <ul>{(reference.ingredient_lines || []).map((line, index) => <li key={`${index}-${line}`}>{line}</li>)}</ul>
          </section>
          <section>
            <h3>Preparation</h3>
            <ol>{(reference.steps || []).map((step, index) => <li key={`${index}-${step}`}><span>{index + 1}</span><p>{step}</p></li>)}</ol>
          </section>
        </div>
        <footer>
          <p><strong>Source reference — </strong>{availabilityNote}</p>
          {typeof reviewedIngredientCount === "number" ? (
            <small>{reviewedIngredientCount} reviewed ingredient link{reviewedIngredientCount === 1 ? "" : "s"}</small>
          ) : null}
          {source.revision_url || source.url ? (
            <a href={source.revision_url || source.url} target="_blank" rel="noreferrer">
              Open original source <ExternalLink aria-hidden />
            </a>
          ) : null}
        </footer>
      </article>
    );
  }
  return (
    <article className="saved-recipe-detail">
      <header>
        <div>
          <span>{item.latest.status === "published" ? "Published recipe" : "Private draft"}</span>
          <h2>{item.latest.title}</h2>
          <p>{item.latest.summary}</p>
        </div>
        <dl>
          <div><dt>Servings</dt><dd>{body.recipe?.requested_servings || 1}</dd></div>
          <div><dt>Time</dt><dd>{body.recipe?.total_time_minutes || "—"} min</dd></div>
          <div><dt>Version</dt><dd>{item.latest.number}</dd></div>
        </dl>
      </header>
      <div className="saved-recipe-columns">
        <section>
          <h3>Ingredients</h3>
          <ul>
            {(body.ingredients || []).map((ingredient) => (
              <li key={ingredient.slot_id}>
                <ProductImage source={ingredient.product.image_url} />
                <span><strong>{ingredient.product.name}</strong><small>{ingredient.grams} g · {ingredient.name}</small></span>
              </li>
            ))}
          </ul>
        </section>
        <section>
          <h3>Preparation</h3>
          <ol>
            {(body.steps || []).map((step) => (
              <li key={step.id}><span>{step.position}</span><p>{step.instruction}</p><small>{step.duration_minutes} min</small></li>
            ))}
          </ol>
        </section>
      </div>
    </article>
  );
}

export function RecipeStudioPage({
  section,
  onSectionChange,
  voiceIntent = "",
  initialExternalRecipe,
  historyItem,
  onHistoryItemConsumed,
  onVoiceIntentConsumed,
}: {
  section: RecipeSection;
  onSectionChange: (section: RecipeSection) => void;
  voiceIntent?: string;
  initialExternalRecipe?: ExternalRecipeItem;
  historyItem?: ActivityItem;
  onHistoryItemConsumed?: () => void;
  onVoiceIntentConsumed?: () => void;
}) {
  const setSection = onSectionChange;
  const [catalog, setCatalog] = useState<RecipeCatalogResponse>();
  const [externalCatalog, setExternalCatalog] =
    useState<ExternalRecipeCatalogResponse>();
  const [externalPending, setExternalPending] = useState(false);
  const [externalError, setExternalError] = useState<string>();
  const [selectedExternalRecipe, setSelectedExternalRecipe] =
    useState<ExternalRecipeItem>();
  const [savingExternalId, setSavingExternalId] = useState<string>();
  const [externalSaveMessage, setExternalSaveMessage] = useState<string>();
  const [recipeSearch, setRecipeSearch] = useState("");
  const [recipePrompt, setRecipePrompt] = useState(
    "Create a practical lunch using products from my Meal Mapper snapshot.",
  );
  const [diet, setDiet] = useState<RecipeDiet>("balanced");
  const [savedRecipes, setSavedRecipes] = useState<UserRecipe[]>([]);
  const [savedRecipesError, setSavedRecipesError] = useState<string>();
  const [selectedSavedId, setSelectedSavedId] = useState<string>();
  const [historySavedRecipe, setHistorySavedRecipe] = useState<UserRecipe>();
  const [servings, setServings] = useState(1);
  const [exclusions, setExclusions] = useState<string[]>([]);
  const [result, setResult] = useState<RecipeComposeResponse>();
  const [pending, setPending] = useState(true);
  const [error, setError] = useState<string>();
  const [dirty, setDirty] = useState(false);
  const [saveConfirmed, setSaveConfirmed] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string>();
  const controller = useRef<AbortController | undefined>(undefined);
  const externalSearchRequest = useRef(0);
  const externalDialog = useRef<HTMLDialogElement | null>(null);
  const replayedHistoryItem = useRef<ActivityItem | undefined>(undefined);
  const initialVoiceIntent = useRef(voiceIntent);
  const initialRecipeSelection = useRef(initialExternalRecipe);
  const initialVoiceIntentConsumed = useRef(onVoiceIntentConsumed);
  const voiceRecorder = useRef<MediaRecorder | null>(null);
  const voiceStream = useRef<MediaStream | null>(null);
  const voiceChunks = useRef<Blob[]>([]);
  const [confirmListening, setConfirmListening] = useState(false);

  useEffect(() => {
    const privateVoiceIntent = initialVoiceIntent.current;
    const privateRecipeSelection = initialRecipeSelection.current;
    initialVoiceIntentConsumed.current?.();
    let active = true;
    const start = async () => {
      try {
        const [nextCatalog, nextExternalCatalog] = await Promise.all([
          api.recipes(),
          api.externalRecipes(),
        ]);
        if (!active) return;
        setExternalCatalog(nextExternalCatalog);
        if (privateRecipeSelection) {
          setSection("library");
          setRecipeSearch(privateRecipeSelection.title);
          setSelectedExternalRecipe(privateRecipeSelection);
        }
        const first = nextCatalog.recipes[0];
        if (!first) throw new Error("No recipe templates are available.");
        setCatalog(nextCatalog);
        const requested = Number(privateVoiceIntent.match(/\b(\d{1,2})\s*(?:servings|por[tț]ii)/i)?.[1] || first.base_servings);
        const allergenAliases: Array<[RegExp, string]> = [
          [/\b(?:milk|lapte)\b/i, "en:milk"],
          [/\b(?:gluten)\b/i, "en:gluten"],
          [/\b(?:nuts?|nuci)\b/i, "en:nuts"],
          [/\b(?:soy|soybeans?|soia)\b/i, "en:soybeans"],
          [/\b(?:fish|pe[sș]te)\b/i, "en:fish"],
        ];
        const hasExclusionIntent = /\b(?:without|exclude|free[\s-]from|f[ăa]r[ăa]|exclude)\b/i.test(privateVoiceIntent);
        const voiceExclusions = hasExclusionIntent
          ? allergenAliases.filter(([pattern]) => pattern.test(privateVoiceIntent)).map(([, tag]) => tag)
          : [];
        setServings(Math.min(12, Math.max(1, requested)));
        setExclusions(voiceExclusions);
        if (privateVoiceIntent.trim()) setRecipePrompt(privateVoiceIntent.trim());
        try {
          const saved = await api.userRecipes();
          if (active) {
            setSavedRecipes(saved.recipes);
            setSelectedSavedId(saved.recipes[0]?.id);
          }
        } catch (cause) {
          if (active) {
            setSavedRecipesError(
              cause instanceof Error ? cause.message : "Saved recipes are unavailable.",
            );
          }
        }
        setPending(false);
      } catch (cause) {
        if (!active) return;
        setError(
          cause instanceof Error
            ? cause.message
            : "Recipe Studio is temporarily unavailable.",
        );
        setPending(false);
      }
    };
    void start();
    return () => {
      active = false;
      controller.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (section !== "library") return;
    let active = true;
    const requestId = ++externalSearchRequest.current;
    const timer = window.setTimeout(async () => {
      setExternalPending(true);
      setExternalError(undefined);
      try {
        const response = await api.externalRecipes(recipeSearch.trim());
        if (active && requestId === externalSearchRequest.current) {
          setExternalCatalog(response);
        }
      } catch (cause) {
        if (active && requestId === externalSearchRequest.current) {
          setExternalError(
            cause instanceof Error
              ? cause.message
              : "The Wikibooks catalog could not be searched.",
          );
        }
      } finally {
        if (active && requestId === externalSearchRequest.current) {
          setExternalPending(false);
        }
      }
    }, 220);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [section, recipeSearch]);

  useEffect(() => {
    if (
      !historyItem ||
      historyItem === replayedHistoryItem.current ||
      pending ||
      !catalog
    ) return;
    replayedHistoryItem.current = historyItem;
    onHistoryItemConsumed?.();
    const action = String(historyItem.context.action || "");
    const recipeId = String(historyItem.context.recipe_id || "");
    const snapshotResult = historyItem.snapshot?.status === "completed" &&
      historyItem.snapshot.result &&
      typeof historyItem.snapshot.result === "object"
      ? historyItem.snapshot.result
      : undefined;
    if (
      historyItem.snapshot?.status === "failed" ||
      (!historyItem.has_snapshot && historyItem.context.status === "failed")
    ) {
      const failedResult = historyItem.snapshot?.status === "failed"
        ? historyItem.snapshot.result
        : undefined;
      const savedError = isRecord(failedResult)
        ? String(failedResult.error || historyItem.summary)
        : historyItem.summary;
      setSection("create");
      setResult(undefined);
      setPending(false);
      setError(savedError);
      return;
    }
    if (!historyItem.has_snapshot) {
      setSection("create");
      setResult(undefined);
      setPending(false);
      setError(
        `This legacy recipe predates immutable snapshots and cannot be reconstructed safely. ${historyItem.summary}`,
      );
      return;
    }
    if (["created_draft", "updated_draft", "published"].includes(action)) {
      const historicalRecipe = isUserRecipeSnapshot(snapshotResult)
        ? snapshotResult
        : undefined;
      if (historyItem.has_snapshot && !historicalRecipe) {
        setSection("saved");
        setHistorySavedRecipe(undefined);
        setSelectedSavedId(undefined);
        setError("This saved recipe snapshot could not be read safely.");
        return;
      }
      const saved = savedRecipes.find((recipe) =>
        recipe.id === recipeId ||
        (!recipeId && recipe.latest?.title === historyItem.prompt)
      );
      setSection("saved");
      setHistorySavedRecipe(historicalRecipe);
      setSelectedSavedId(historicalRecipe?.id || saved?.id);
      setError(
        historicalRecipe || saved
          ? undefined
          : "This saved recipe is no longer available.",
      );
      return;
    }

    const requestedServings = Number(historyItem.context.servings);
    const restoredServings = Number.isInteger(requestedServings)
      ? Math.min(12, Math.max(1, requestedServings))
      : 1;
    const restoredExclusions = Array.isArray(historyItem.context.excluded_declared_allergens)
      ? historyItem.context.excluded_declared_allergens.filter(
          (value): value is string => typeof value === "string",
        )
      : [];
    const nextController = new AbortController();
    controller.current?.abort();
    controller.current = nextController;
    setSection("create");
    setRecipePrompt(historyItem.prompt);
    setServings(restoredServings);
    setExclusions(restoredExclusions);
    setHistorySavedRecipe(undefined);
    const recipeSnapshot = isRecipeComposeSnapshot(snapshotResult)
      ? snapshotResult
      : undefined;
    setResult(recipeSnapshot);
    setError(undefined);
    if (recipeSnapshot) {
      setPending(false);
      if (action !== "composed_fixture_recipe") {
        setDiet(
          RECIPE_DIETS.some((option) => option.id === historyItem.context.diet)
            ? historyItem.context.diet as RecipeDiet
            : "balanced",
        );
      }
      return;
    }
    if (historyItem.has_snapshot) {
      setPending(false);
      setError("This saved recipe result could not be read safely.");
      return;
    }
    setPending(true);

    const replay = action === "composed_fixture_recipe" && recipeId
      ? api.composeRecipe(
          recipeId,
          {
            servings: restoredServings,
            selections:
              historyItem.context.selections &&
              typeof historyItem.context.selections === "object" &&
              !Array.isArray(historyItem.context.selections)
                ? historyItem.context.selections as Record<string, string>
                : {},
            excluded_declared_allergens: restoredExclusions,
          },
          nextController.signal,
          false,
        )
      : api.generateRecipe(
          {
            prompt: historyItem.prompt,
            diet: RECIPE_DIETS.some((option) => option.id === historyItem.context.diet)
              ? historyItem.context.diet as RecipeDiet
              : "balanced",
            servings: restoredServings,
            excluded_declared_allergens: restoredExclusions,
          },
          nextController.signal,
          false,
        );
    if (action !== "composed_fixture_recipe") {
      setDiet(
        RECIPE_DIETS.some((option) => option.id === historyItem.context.diet)
          ? historyItem.context.diet as RecipeDiet
          : "balanced",
      );
    }
    void replay
      .then((response) => {
        if (!nextController.signal.aborted) setResult(response);
      })
      .catch((cause) => {
        if (!nextController.signal.aborted) {
          setError(cause instanceof Error ? cause.message : "This recipe could not be restored.");
        }
      })
      .finally(() => {
        if (!nextController.signal.aborted) setPending(false);
      });
  }, [catalog, historyItem, onHistoryItemConsumed, pending, savedRecipes]);

  useEffect(() => {
    const dialog = externalDialog.current;
    if (!dialog) return;
    if (selectedExternalRecipe && !dialog.open) dialog.showModal();
    if (!selectedExternalRecipe && dialog.open) dialog.close();
  }, [selectedExternalRecipe]);

  useEffect(() => () => {
    if (voiceRecorder.current?.state === "recording") {
      voiceRecorder.current.onstop = null;
      voiceRecorder.current.stop();
    }
    voiceStream.current?.getTracks().forEach((track) => track.stop());
  }, []);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!recipePrompt.trim() || pending) return;
    controller.current?.abort();
    const nextController = new AbortController();
    controller.current = nextController;
    setPending(true);
    setError(undefined);
    setResult(undefined);
    setDirty(false);
    void api.generateRecipe(
      {
        prompt: recipePrompt.trim(),
        diet,
        servings,
        excluded_declared_allergens: exclusions,
      },
      nextController.signal,
    ).then((response) => {
      if (!nextController.signal.aborted) {
        setResult(response);
      }
    }).catch((cause) => {
      if (!nextController.signal.aborted) {
        setError(cause instanceof Error ? cause.message : "The recipe could not be generated.");
      }
    }).finally(() => {
      if (!nextController.signal.aborted) setPending(false);
    });
  }

  async function loadMoreExternalRecipes() {
    if (!externalCatalog || externalPending) return;
    setExternalPending(true);
    setExternalError(undefined);
    try {
      const response = await api.externalRecipes(
        recipeSearch.trim(),
        externalCatalog.limit,
        externalCatalog.offset + externalCatalog.recipes.length,
      );
      setExternalCatalog({
        ...response,
        recipes: [...externalCatalog.recipes, ...response.recipes],
        offset: 0,
      });
    } catch (cause) {
      setExternalError(
        cause instanceof Error
          ? cause.message
          : "More Wikibooks recipes could not be loaded.",
      );
    } finally {
      setExternalPending(false);
    }
  }

  function toggleExclusion(tag: string) {
    setResult(undefined);
    setDirty(true);
    setExclusions((current) =>
      current.includes(tag)
        ? current.filter((value) => value !== tag)
        : [...current, tag].sort(),
    );
  }

  async function saveRecipe() {
    if (!result || !saveConfirmed) return;
    try {
      const saved = await api.createUserRecipe({ title: result.recipe.name, summary: result.recipe.description, body: { recipe: result.recipe, ingredients: result.ingredients, steps: result.steps, nutrition: result.nutrition }, source: { kind: result.generation?.mode || "foodgraph-certified-compose", snapshot_id: result.snapshot_id } });
      setSavedRecipes((current) => [saved, ...current]);
      setSelectedSavedId(saved.id);
      setSaveMessage("Recipe saved as a private draft.");
      setSaveConfirmed(false);
      setSection("saved");
    } catch (cause) { setSaveMessage(cause instanceof Error ? cause.message : "Recipe could not be saved."); }
  }

  async function saveExternalRecipe(recipe: ExternalRecipeItem) {
    const alreadySaved = savedRecipes.find((saved) => {
      const source = saved.latest?.source as { external_recipe_id?: string } | undefined;
      return source?.external_recipe_id === recipe.id;
    });
    if (alreadySaved) {
      setSelectedSavedId(alreadySaved.id);
      setExternalSaveMessage("Already saved in My recipes.");
      return;
    }
    setSavingExternalId(recipe.id);
    setExternalSaveMessage(undefined);
    try {
      const saved = await api.createUserRecipe({
        title: recipe.title,
        summary: recipe.summary || recipe.ingredient_lines.slice(0, 3).join(" · "),
        body: {
          kind: "external-reference",
          external_recipe: {
            title: recipe.title,
            servings: recipe.servings,
            time: recipe.time,
            ingredient_lines: recipe.ingredient_lines,
            steps: recipe.steps,
            image: recipe.image,
          },
        },
        source: {
          kind: "wikibooks-reference",
          external_recipe_id: recipe.id,
          url: recipe.url,
          revision_url: recipe.revision_url,
          revision_id: recipe.revision_id,
          license: recipe.source.license,
          image_attribution: recipe.image,
          reviewed_ingredient_count: recipe.reviewed_ingredient_count,
          candidate_product_count: recipe.candidate_product_count,
          matched_ingredients: recipe.matched_concepts.map((match) => match.ingredient),
          unavailable_ingredients: recipe.unresolved_ingredients,
          usda_ingredient_count: recipe.usda_ingredient_count,
        },
      });
      setSavedRecipes((current) => [saved, ...current]);
      setSelectedSavedId(saved.id);
      setExternalSaveMessage("Saved as an external reference in My recipes.");
    } catch (cause) {
      setExternalSaveMessage(
        cause instanceof Error ? cause.message : "The reference could not be saved.",
      );
    } finally {
      setSavingExternalId(undefined);
    }
  }

  async function toggleVoiceConfirmation() {
    if (voiceRecorder.current?.state === "recording") { voiceRecorder.current.stop(); return; }
    try {
      voiceStream.current = await navigator.mediaDevices.getUserMedia({ audio: true }); voiceChunks.current = [];
      const next = new MediaRecorder(voiceStream.current); voiceRecorder.current = next;
      next.ondataavailable = (event) => { if (event.data.size) voiceChunks.current.push(event.data); };
      next.onstop = async () => { setConfirmListening(false); voiceStream.current?.getTracks().forEach((track) => track.stop()); try { const { text } = await api.transcribe(new Blob(voiceChunks.current, { type: next.mimeType || "audio/webm" })); if (/\b(yes|confirm|save|da|confirm[ăa]|salveaz[ăa])\b/i.test(text)) { setSaveConfirmed(true); setSaveMessage(`Voice confirmation received: “${text}”`); } else setSaveMessage(`Not saved. Say “yes, save it” or “da, salvează”. Heard: “${text}”`); } catch (cause) { setSaveMessage(cause instanceof Error ? cause.message : "Voice confirmation failed."); } };
      next.start(); setConfirmListening(true);
    } catch { setSaveMessage("Microphone permission was not granted. Use the confirmation checkbox."); }
  }

  const selectedSavedRecipe =
    historySavedRecipe ||
    savedRecipes.find((recipe) => recipe.id === selectedSavedId);
  const mealMapperRecipes = savedRecipes.filter((recipe) => !isExternalSavedReference(recipe));
  const savedSourceReferences = savedRecipes.filter(isExternalSavedReference);

  return (
    <div className="recipe-workspace">
      <div className="recipe-studio" aria-busy={pending}>
      {section === "create" ? (
        <>
        <form className="recipe-brief recipe-generator" data-prompt-surface onSubmit={submit}>
          <div className="recipe-brief-heading">
            <span><Sparkles aria-hidden /></span>
            <div>
              <p className="prompt-surface-title">Create a recipe</p>
              <h3>Create from products already in Meal Mapper</h3>
            </div>
          </div>
          <label className="recipe-control recipe-prompt-control">
            <span>What would you like to cook?</span>
            <textarea
              value={recipePrompt}
              maxLength={500}
              rows={2}
              disabled={pending}
              onChange={(event) => setRecipePrompt(event.target.value)}
              placeholder="For example: a quick high-protein lunch with vegetables"
            />
          </label>
          <label className="recipe-control recipe-diet-control">
            <span>Recipe style</span>
            <select value={diet} disabled={pending} onChange={(event) => setDiet(event.target.value as RecipeDiet)}>
              {RECIPE_DIETS.map((option) => <option value={option.id} key={option.id}>{option.label} — {option.description}</option>)}
            </select>
          </label>
        <label className="recipe-control recipe-servings-control">
          <span>Servings</span>
          <input
            type="number"
            min="1"
            max="12"
            inputMode="numeric"
            value={servings}
            disabled={pending}
            onChange={(event) => {
              const value = Number(event.target.value);
              setServings(Number.isFinite(value) ? Math.min(12, Math.max(1, value)) : 1);
              setResult(undefined);
              setDirty(true);
            }}
          />
        </label>
        <fieldset className="recipe-exclusions">
          <legend>Exclude declared markers</legend>
          <div>
            {ALLERGEN_FILTERS.map(([tag, label]) => (
              <label key={tag}>
                <input
                  type="checkbox"
                  checked={exclusions.includes(tag)}
                  disabled={pending}
                  onChange={() => toggleExclusion(tag)}
                />
                <span>{label}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <button
          className="recipe-build-action prompt-action"
          type="submit"
          disabled={pending || recipePrompt.trim().length < 3}
        >
          {pending ? <LoaderCircle className="spin" aria-hidden /> : <Sparkles aria-hidden />}
          <span>{pending ? "Creating recipe" : "Generate recipe"}</span>
          {!pending ? <ArrowRight aria-hidden /> : null}
        </button>
        </form>

      {result ? (
        <ol className="recipe-gates" aria-label="Recipe evidence gates">
          {result.gates.map((gate) => (
            <li key={gate.id} data-state={gate.state}>
              {gate.state === "passed" ? <Check aria-hidden /> : <ShieldAlert aria-hidden />}
              <span>{gate.label}</span>
              <small>{gate.state}</small>
            </li>
          ))}
        </ol>
      ) : null}

      {error ? (
        <div className="recipe-error" role="alert">
          <ShieldAlert aria-hidden />
          <div>
            <strong>Recipe not built</strong>
            <p>{error}</p>
          </div>
        </div>
      ) : null}

      {dirty && !pending ? (
        <div className="recipe-stale" role="status">
          <Calculator aria-hidden />
          <div>
            <strong>Recipe inputs changed</strong>
            <p>Build the recipe to refresh nutrition, evidence gates and the graph.</p>
          </div>
        </div>
      ) : null}

      {!result && !pending && !error && !dirty ? (
        <section className="recipe-start-state" aria-label="Recipe output">
          <span><PackageOpen aria-hidden /></span>
          <div>
            <p>Ready to compose</p>
            <h3>Your recipe will appear here</h3>
            <p>
              Describe the meal above. Meal Mapper will match reviewed products,
              calculate nutrition and build an ordered preparation path.
            </p>
          </div>
          <ul aria-label="Recipe generation steps">
            <li><Check aria-hidden /> Match products</li>
            <li><Calculator aria-hidden /> Calculate nutrition</li>
            <li><ShieldAlert aria-hidden /> Attach evidence</li>
          </ul>
        </section>
      ) : null}

      {result ? (
        <>
          <section className="recipe-save-confirmation" aria-label="Confirm recipe save">
            <label><input type="checkbox" checked={saveConfirmed} onChange={(event) => setSaveConfirmed(event.target.checked)} /> I confirm saving this certified recipe as a private draft.</label>
            <button type="button" onClick={() => void toggleVoiceConfirmation()}>{confirmListening ? "Stop confirmation" : "Confirm by voice"}</button>
            <button type="button" disabled={!saveConfirmed} onClick={() => void saveRecipe()}>Save confirmed recipe</button>
            {saveMessage ? <p role="status">{saveMessage}</p> : null}
          </section>
          {result.conflicts.length ? (
            <section className="recipe-conflicts" role="alert">
              <ShieldAlert aria-hidden />
              <div>
                <strong>Declared-marker conflict</strong>
                {result.conflicts.map((conflict) => (
                  <p key={`${conflict.slot_id}-${conflict.product_code}`}>
                    {readableConflict(conflict.message)} Choose another product or change the filter.
                  </p>
                ))}
              </div>
            </section>
          ) : null}

          <div className="recipe-studio-grid">
            <div className="recipe-studio-main">
              <section className="recipe-summary">
                <div>
                  <span>
                    {result.generation?.mode === "local-model"
                      ? "Created by your local model"
                      : result.generation
                        ? "Reviewed offline fallback"
                        : "Composed recipe"}
                  </span>
                  <h3>{result.recipe.name}</h3>
                  <p>{result.recipe.description}</p>
                </div>
                <dl>
                  <div>
                    <Users aria-hidden />
                    <dt>Servings</dt>
                    <dd>{result.recipe.requested_servings}</dd>
                  </div>
                  <div>
                    <Clock3 aria-hidden />
                    <dt>Time</dt>
                    <dd>{result.recipe.total_time_minutes} min</dd>
                  </div>
                  <div>
                    <Database aria-hidden />
                    <dt>Snapshot</dt>
                    <dd>{result.snapshot_id}</dd>
                  </div>
                </dl>
              </section>

              <section className="recipe-nutrition" aria-labelledby="recipe-nutrition-title">
                <header>
                  <div>
                    <p>Calculated nutrition</p>
                    <h3 id="recipe-nutrition-title">Per serving</h3>
                  </div>
                  <span>
                    {result.nutrition.complete_metrics}/{result.nutrition.metric_count} metrics complete
                  </span>
                </header>
                <dl>
                  {NUTRITION_LABELS.map(({ key, label, unit }) => (
                    <div key={key}>
                      <dt>{label}</dt>
                      <dd>{displayNumber(result.nutrition.per_serving[key], unit)}</dd>
                    </div>
                  ))}
                </dl>
                <p>
                  <Calculator aria-hidden />
                  {result.nutrition.method}
                </p>
              </section>

              <section className="recipe-roadmap" aria-labelledby="recipe-roadmap-title">
                <header>
                  <div>
                    <p>Preparation roadmap</p>
                    <h3 id="recipe-roadmap-title">Ordered recipe path</h3>
                  </div>
                  <Route aria-hidden />
                </header>
                <ol>
                  {result.steps.map((step) => (
                    <li key={step.id}>
                      <span>{step.position}</span>
                      <div>
                        <div>
                          <strong>{step.instruction}</strong>
                          <small>{step.duration_minutes} min</small>
                        </div>
                        <p>
                          {step.ingredients
                            .map((ingredient) => `${ingredient.grams} g ${ingredient.name}`)
                            .join(" · ")}
                        </p>
                        <p>
                          Tools: {step.tools.map((tool) => tool.name).join(", ")}
                        </p>
                      </div>
                    </li>
                  ))}
                </ol>
              </section>

              <RecipeGraph graph={result.graph} />
            </div>

            <aside className="recipe-studio-side" aria-label="Recipe evidence">
              <section className="recipe-products" aria-labelledby="recipe-products-title">
                <header>
                  <div>
                    <p>Selected products</p>
                    <h3 id="recipe-products-title">Ingredient evidence</h3>
                  </div>
                  <span>{result.ingredients.length} products</span>
                </header>
                <ul>
                  {result.ingredients.map((ingredient) => (
                    <li key={ingredient.slot_id}>
                      <div className="recipe-product-heading">
                        <ProductImage
                          key={ingredient.product.image_url || ingredient.product.code}
                          source={ingredient.product.image_url}
                        />
                        <div>
                          <span>{ingredient.name} · {ingredient.grams} g</span>
                          <strong>{ingredient.product.name}</strong>
                          <small>{ingredient.product.brand || "Brand not declared"}</small>
                        </div>
                      </div>
                      <label>
                        <span>Product option</span>
                        <select
                          value={ingredient.product.code}
                          disabled
                          aria-label={`Selected product for ${ingredient.name}`}
                        >
                          {ingredient.candidates.map((candidate) => (
                            <option value={candidate.code} key={candidate.code}>
                              {candidate.name}
                              {candidate.matches_exclusions ? "" : " — conflicts with filter"}
                            </option>
                          ))}
                        </select>
                      </label>
                      <dl>
                        <div>
                          <dt>Code</dt>
                          <dd><code>{ingredient.product.code}</code></dd>
                        </div>
                        <div>
                          <dt>Declared markers</dt>
                          <dd>
                            {ingredient.declared_allergens.length
                              ? ingredient.declared_allergens.map(readableTag).join(", ")
                              : "None returned in snapshot"}
                          </dd>
                        </div>
                      </dl>
                      <a
                        href={ingredient.product.source_url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Open product source <ExternalLink aria-hidden />
                        <span className="sr-only"> (opens in a new tab)</span>
                      </a>
                    </li>
                  ))}
                </ul>
              </section>

              <section className="recipe-provenance" aria-labelledby="recipe-provenance-title">
                <header>
                  <div>
                    <p>Provenance</p>
                    <h3 id="recipe-provenance-title">Calculation inputs</h3>
                  </div>
                  <Database aria-hidden />
                </header>
                <ol>
                  {result.evidence.map((item) => (
                    <li key={item.id}>
                      <span>{item.kind}</span>
                      <strong>{item.label}</strong>
                      <small>{item.captured_at}</small>
                      {item.source.startsWith("https://") ? (
                        <a href={item.source} target="_blank" rel="noreferrer">
                          Open source <ExternalLink aria-hidden />
                          <span className="sr-only"> (opens in a new tab)</span>
                        </a>
                      ) : (
                        <code>{item.source}</code>
                      )}
                    </li>
                  ))}
                </ol>
                <div className="recipe-fixture-hashes">
                  <span>Frozen fixture identity</span>
                  <dl>
                    <div>
                      <dt>Recipe</dt>
                      <dd>
                        <code title={result.recipe_fixture_sha256}>
                          {result.recipe_fixture_sha256.slice(0, 16)}…
                        </code>
                      </dd>
                    </div>
                    <div>
                      <dt>Products</dt>
                      <dd>
                        <code title={result.product_fixture_sha256}>
                          {result.product_fixture_sha256.slice(0, 16)}…
                        </code>
                      </dd>
                    </div>
                  </dl>
                </div>
              </section>

              <section className="recipe-boundary">
                <ShieldAlert aria-hidden />
                <div>
                  <strong>Evidence boundary</strong>
                  {result.warnings.map((warning) => <p key={warning}>{warning}</p>)}
                </div>
              </section>
            </aside>
          </div>
        </>
      ) : pending ? (
        <div className="recipe-loading" aria-live="polite">
          <LoaderCircle className="spin" aria-hidden />
          <strong>Matching products and calculating nutrition…</strong>
        </div>
      ) : null}
        </>
      ) : section === "saved" ? (
        <section className="recipe-section-view saved-recipes-view" aria-labelledby="saved-recipes-title">
          <header className="recipe-section-header">
            <div><span>Private cookbook</span><h1 id="saved-recipes-title">My recipes</h1><p>Meal Mapper meals are built from your products. Saved source references remain separate and may use unavailable ingredients.</p></div>
            <button type="button" onClick={() => setSection("create")}><Sparkles aria-hidden /> Create another</button>
          </header>
          {savedRecipesError ? <p className="recipe-picker-error" role="alert">{savedRecipesError}</p> : null}
          {savedRecipes.length || historySavedRecipe ? (
            <div className="saved-recipes-layout">
              <nav aria-label="Saved recipes">
                <ul>
                  {mealMapperRecipes.length ? <li className="saved-recipe-group">Meal Mapper meals</li> : null}
                  {mealMapperRecipes.map((recipe) => (
                    <li key={recipe.id}>
                      <button type="button" aria-current={recipe.id === selectedSavedId ? "page" : undefined} data-active={recipe.id === selectedSavedId || undefined} onClick={() => { setHistorySavedRecipe(undefined); setSelectedSavedId(recipe.id); }}>
                        <span><strong>{recipe.latest?.title || "Untitled recipe"}</strong><small>{recipe.latest?.summary || "Private Meal Mapper draft"}</small></span>
                        <time dateTime={recipe.updated_at || recipe.latest?.updated_at}>
                          {savedRecipeDate(recipe.updated_at || recipe.latest?.updated_at)}
                        </time>
                      </button>
                    </li>
                  ))}
                  {savedSourceReferences.length ? <li className="saved-recipe-group">Saved source references</li> : null}
                  {savedSourceReferences.map((recipe) => (
                    <li key={recipe.id}>
                      <button type="button" aria-current={recipe.id === selectedSavedId ? "page" : undefined} data-active={recipe.id === selectedSavedId || undefined} onClick={() => { setHistorySavedRecipe(undefined); setSelectedSavedId(recipe.id); }}>
                        <span><strong>{recipe.latest?.title || "Untitled source reference"}</strong><small>External source · not a Meal Mapper meal</small></span>
                        <time dateTime={recipe.updated_at || recipe.latest?.updated_at}>
                          {savedRecipeDate(recipe.updated_at || recipe.latest?.updated_at)}
                        </time>
                      </button>
                    </li>
                  ))}
                </ul>
              </nav>
              <SavedRecipeDetail item={selectedSavedRecipe} externalRecipes={externalCatalog?.recipes} />
            </div>
          ) : !savedRecipesError ? (
            <div className="recipe-section-empty">
              <FolderHeart aria-hidden />
              <strong>No saved recipes yet</strong>
              <p>Generate a recipe, confirm it and it will appear here as a private draft.</p>
              <button type="button" onClick={() => setSection("create")}>Create your first recipe</button>
            </div>
          ) : null}
        </section>
      ) : (
        <section className="recipe-section-view recipe-library-view" aria-labelledby="recipe-library-title">
          <header className="recipe-section-header">
            <div><span>Reference collection</span><h1 id="recipe-library-title">Source library</h1><p>Browse attributed Wikibooks recipes for inspiration. These references open at their original source; generate a Meal Mapper recipe from Create.</p></div>
          </header>
          <label className="recipe-library-search">
            <Search aria-hidden />
            <span className="sr-only">Search source recipes</span>
            <input type="search" value={recipeSearch} onChange={(event) => setRecipeSearch(event.target.value)} placeholder="Search recipes, ingredients or source diets" />
            <small>{externalCatalog?.total.toLocaleString() || 0} results</small>
          </label>
          {externalPending ? (
            <div className="recipe-picker-loading" role="status"><LoaderCircle className="spin" aria-hidden />Searching the offline source library…</div>
          ) : externalCatalog?.recipes.length ? (
            <ul className="recipe-library-list">
              {externalCatalog.recipes.map((recipe: ExternalRecipeItem) => (
                <li key={recipe.id}>
                  <article className="recipe-library-card">
                    <button
                      className="recipe-library-card-open"
                      type="button"
                      onClick={() => {
                        setExternalSaveMessage(undefined);
                        setSelectedExternalRecipe(recipe);
                      }}
                      aria-label={`View recipe details for ${recipe.title}`}
                    >
                      <span className="recipe-library-photo">
                        {recipe.image?.path ? (
                          <img
                            src={recipe.image.path}
                            alt=""
                            width="640"
                            height="360"
                            loading="lazy"
                          />
                        ) : (
                          <span className="recipe-library-photo-fallback" aria-hidden>
                            <ChefHat />
                            <small>Source recipe</small>
                          </span>
                        )}
                      </span>
                      <span className="recipe-library-card-body">
                        <span className="recipe-library-card-title">
                          <strong>{recipe.title}</strong>
                          <ArrowRight aria-hidden />
                        </span>
                        <small>{recipe.summary || recipe.ingredient_lines.slice(0, 4).join(", ")}</small>
                        <span className="recipe-picker-meta">
                          <span>{recipe.ingredient_count} ingredients</span>
                          {recipe.time ? <span>{recipe.time}</span> : null}
                          {recipe.servings ? <span>{recipe.servings} servings</span> : null}
                        </span>
                        {recipe.diet_tags.length ? (
                          <span className="recipe-picker-diets">
                            <Leaf aria-hidden />
                            {recipe.diet_tags.slice(0, 2).map((tag) => <span key={tag}>{tag.replaceAll("-", " ")}</span>)}
                          </span>
                        ) : <span className="recipe-library-card-spacer" />}
                      </span>
                    </button>
                    <footer>
                      <span>{recipe.reviewed_ingredient_count} reviewed Meal Mapper links</span>
                      {recipe.usda_ingredient_count ? <span>{recipe.usda_ingredient_count} USDA pantry links</span> : null}
                      <a href={recipe.revision_url} target="_blank" rel="noreferrer">
                        Original <ExternalLink aria-hidden />
                        <span className="sr-only"> (opens in a new tab)</span>
                      </a>
                    </footer>
                  </article>
                </li>
              ))}
            </ul>
          ) : (
            <div className="recipe-section-empty"><Search aria-hidden /><strong>No source recipes found</strong><p>Try another name or ingredient.</p></div>
          )}
          {externalError ? <p className="recipe-picker-error" role="alert">{externalError}</p> : null}
          {externalCatalog?.has_more && !externalPending ? (
            <button className="recipe-picker-load-more" type="button" onClick={() => void loadMoreExternalRecipes()}>Load more references</button>
          ) : null}
          <footer className="recipe-library-note">Wikibooks recipes are CC BY-SA 4.0 references. Source diet labels are not verified dietary, allergy or medical suitability claims.</footer>
        </section>
      )}
      </div>
      <dialog
        ref={externalDialog}
        className="external-recipe-dialog"
        aria-labelledby="external-recipe-dialog-title"
        onCancel={() => setSelectedExternalRecipe(undefined)}
        onClose={() => setSelectedExternalRecipe(undefined)}
      >
        {selectedExternalRecipe ? (
          <div className="external-recipe-dialog-shell">
            <header>
              <div>
                <span>Wikibooks source recipe</span>
                <h2 id="external-recipe-dialog-title">{selectedExternalRecipe.title}</h2>
              </div>
              <button type="button" onClick={() => setSelectedExternalRecipe(undefined)} aria-label="Close recipe details">
                <X aria-hidden />
              </button>
            </header>
            <div className="external-recipe-dialog-scroll">
              <figure>
                {selectedExternalRecipe.image?.path ? (
                  <img
                    src={selectedExternalRecipe.image.path}
                    alt={`${selectedExternalRecipe.title} from Wikibooks`}
                    width="960"
                    height="540"
                  />
                ) : (
                  <div className="external-recipe-dialog-fallback">
                    <ChefHat aria-hidden />
                    <span>No source photo was declared for this recipe.</span>
                  </div>
                )}
                {selectedExternalRecipe.image ? (
                  <figcaption>
                    {selectedExternalRecipe.image.author || "Author not specified"} · {selectedExternalRecipe.image.license || "License listed at source"} ·{" "}
                    <a href={selectedExternalRecipe.image.source_url} target="_blank" rel="noreferrer">image source</a>
                  </figcaption>
                ) : null}
              </figure>
              <section className="external-recipe-intro">
                <p>{selectedExternalRecipe.summary || "An attributed recipe from the frozen Wikibooks source snapshot."}</p>
                <dl>
                  <div><dt>Ingredients</dt><dd>{selectedExternalRecipe.ingredient_count}</dd></div>
                  <div><dt>Servings</dt><dd>{selectedExternalRecipe.servings || "—"}</dd></div>
                  <div><dt>Time</dt><dd>{selectedExternalRecipe.time || "—"}</dd></div>
                </dl>
              </section>
              <div className="external-recipe-content">
                <section>
                  <h3>Ingredients</h3>
                  <ul>
                    {selectedExternalRecipe.ingredient_lines.map((line, index) => (
                      <li key={`${index}-${line}`}>{line}</li>
                    ))}
                  </ul>
                </section>
                <section>
                  <h3>Preparation</h3>
                  {selectedExternalRecipe.steps.length ? (
                    <ol>
                      {selectedExternalRecipe.steps.map((step, index) => (
                        <li key={`${index}-${step}`}><span>{index + 1}</span><p>{step}</p></li>
                      ))}
                    </ol>
                  ) : <p>Preparation remains available on the pinned source revision.</p>}
                </section>
              </div>
              <section className="external-recipe-evidence">
                <div>
                  <ShieldAlert aria-hidden />
                  <p><strong>Source boundary</strong>This reference is useful for inspiration. It is not a Meal Mapper-certified composition or a dietary, allergy or medical suitability claim.</p>
                </div>
                <dl>
                  <div><dt>Reviewed links</dt><dd>{selectedExternalRecipe.reviewed_ingredient_count}</dd></div>
                  <div><dt>Product candidates</dt><dd>{selectedExternalRecipe.candidate_product_count}</dd></div>
                  <div><dt>USDA pantry links</dt><dd>{selectedExternalRecipe.usda_ingredient_count}</dd></div>
                  <div><dt>Still unresolved</dt><dd>{selectedExternalRecipe.unresolved_ingredients.length}</dd></div>
                  <div><dt>Revision</dt><dd>{selectedExternalRecipe.revision_id}</dd></div>
                </dl>
                {selectedExternalRecipe.usda_ingredients.length ? (
                  <ul className="external-usda-pantry">
                    {selectedExternalRecipe.usda_ingredients.map((ingredient) => (
                      <li key={ingredient.id}>
                        <a href={ingredient.source_url} target="_blank" rel="noreferrer">{ingredient.ingredient}</a>
                        <span>{ingredient.nutriments.energy_kcal_100g ?? "—"} kcal · {ingredient.nutriments.proteins_g ?? "—"}g protein · {ingredient.nutriments.carbohydrates_g ?? "—"}g carbs · {ingredient.nutriments.fat_g ?? "—"}g fat / 100g</span>
                      </li>
                    ))}
                  </ul>
                ) : null}
              </section>
            </div>
            <footer>
              <p role="status">{externalSaveMessage}</p>
              <a href={selectedExternalRecipe.revision_url} target="_blank" rel="noreferrer">
                Open original <ExternalLink aria-hidden />
              </a>
              <button
                type="button"
                disabled={savingExternalId === selectedExternalRecipe.id}
                onClick={() => void saveExternalRecipe(selectedExternalRecipe)}
              >
                {savingExternalId === selectedExternalRecipe.id ? <LoaderCircle className="spin" aria-hidden /> : <Bookmark aria-hidden />}
                {savingExternalId === selectedExternalRecipe.id ? "Saving…" : "Save reference"}
              </button>
            </footer>
          </div>
        ) : null}
      </dialog>
    </div>
  );
}
