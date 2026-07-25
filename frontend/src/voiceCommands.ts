import type { PageId } from "./types";

export type VoiceCommand =
  | { kind: "navigate"; page: PageId; label: string }
  | { kind: "new-conversation" }
  | { kind: "show-evidence" }
  | { kind: "close-evidence" }
  | { kind: "recipe"; intent: string }
  | { kind: "mute" }
  | { kind: "unmute" }
  | { kind: "interrupt" }
  | { kind: "end" };

const routeAliases: Array<[PageId, string, RegExp]> = [
  ["recipes", "Recipe Studio", /\b(?:recipe studio|recipes?|retete|reteta)\b/],
  ["conversations", "Conversations", /\b(?:conversations?|conversatii|chat)\b/],
  ["graph", "Graph Explorer", /\b(?:graph explorer|graph|graf)\b/],
  ["query", "Query Lab", /\b(?:query lab|query|interogari|interogare)\b/],
  ["audit", "Evidence & Audit", /\b(?:evidence (?:and|&) audit|audit|dovezi)\b/],
  ["evaluation", "Quality checks", /\b(?:quality checks?|evaluation|evaluare|calitate)\b/],
  ["data", "Data & Sources", /\b(?:data (?:and|&) sources|data sources|surse|date)\b/],
  ["system", "System", /\b(?:system|sistem)\b/],
  ["library", "My workspace", /\b(?:my workspace|workspace|spatiul meu)\b/],
  ["ask", "Ask Meal Mapper", /\b(?:ask meal mapper|ask foodgraph|ask|intreaba meal mapper|intreaba foodgraph)\b/],
];

function normalized(value: string): string {
  return value
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase()
    .replace(/[^\p{Letter}\p{Number}&]+/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function parseVoiceCommand(transcript: string): VoiceCommand | undefined {
  const value = normalized(transcript);
  if (!value) return undefined;

  if (/^(?:end|hang up|stop|inchide|incheie|opreste)(?: (?:the )?(?:call|apelul|apel))?$/.test(value)) {
    return { kind: "end" };
  }
  if (/^(?:mute|mute microphone|opreste microfonul|dezactiveaza microfonul)$/.test(value)) {
    return { kind: "mute" };
  }
  if (/^(?:unmute|resume|resume listening|porneste microfonul|continua ascultarea)$/.test(value)) {
    return { kind: "unmute" };
  }
  if (/^(?:interrupt|stop speaking|opreste raspunsul|opreste vorbirea)$/.test(value)) {
    return { kind: "interrupt" };
  }
  if (/^(?:new conversation|start a new conversation|conversatie noua|incepe o conversatie noua)$/.test(value)) {
    return { kind: "new-conversation" };
  }
  if (/^(?:show|open|arata|deschide) (?:the )?(?:evidence|proof|source|dovezile|sursa|produsul)$/.test(value)) {
    return { kind: "show-evidence" };
  }
  if (/^(?:close|hide|inchide|ascunde) (?:the )?(?:evidence|proof|source|dovezile|sursa|produsul)$/.test(value)) {
    return { kind: "close-evidence" };
  }

  const recipeVerb = /\b(?:build|create|prepare|make|creeaza|pregateste|fa)\b/;
  const recipeNoun = /\b(?:recipe|breakfast|reteta|mic dejun)\b/;
  if (recipeVerb.test(value) && recipeNoun.test(value)) {
    return { kind: "recipe", intent: transcript.trim() };
  }

  if (/^(?:open|go to|show|navigate to|deschide|mergi la|du ma la) /.test(value)) {
    for (const [page, label, alias] of routeAliases) {
      if (alias.test(value)) return { kind: "navigate", page, label };
    }
  }
  return undefined;
}
