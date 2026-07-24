import {
  Braces,
  Clock3,
  CookingPot,
  FileCheck2,
  History,
  MessagesSquare,
  Network,
  RotateCcw,
  Search,
  Volume2,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { ActivityItem } from "../types";

const PAGE_SIZE = 50;
const filters = [
  { id: "all", label: "All" },
  { id: "ground", label: "Ask" },
  { id: "explorer", label: "Explorer" },
  { id: "query", label: "Queries" },
  { id: "agent", label: "Chats" },
  { id: "audit", label: "Audit" },
  { id: "recipe", label: "Recipes" },
  { id: "voice", label: "Voice" },
] as const;

const kindMeta = {
  ground: { label: "Ask", icon: Search },
  explorer: { label: "Explorer", icon: Network },
  query: { label: "Query", icon: Braces },
  audit: { label: "Audit", icon: FileCheck2 },
  agent: { label: "Chat", icon: MessagesSquare },
  recipe: { label: "Recipe", icon: CookingPot },
  voice: { label: "Voice", icon: Volume2 },
} satisfies Record<ActivityItem["kind"], { label: string; icon: typeof Search }>;

const dateFormatter = new Intl.DateTimeFormat(undefined, {
  month: "short",
  day: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

export function WorkspaceHistory({
  open,
  refreshKey,
  onClose,
  onUse,
}: {
  open: boolean;
  refreshKey: number;
  onClose: () => void;
  onUse: (item: ActivityItem) => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const requestRef = useRef(0);
  const [items, setItems] = useState<ActivityItem[]>([]);
  const [filter, setFilter] = useState<(typeof filters)[number]["id"]>("all");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState<string>();

  async function load(offset = 0, nextSearch = search, nextFilter = filter) {
    const requestId = ++requestRef.current;
    setLoading(true);
    setError(undefined);
    try {
      const result = await api.activity(PAGE_SIZE, offset, nextSearch.trim(), nextFilter);
      if (requestId !== requestRef.current) return;
      setItems((current) => offset ? [...current, ...result.items] : result.items);
      setHasMore(result.has_more);
    } catch (cause) {
      if (requestId !== requestRef.current) return;
      setError(cause instanceof Error ? cause.message : "History could not be loaded.");
    } finally {
      if (requestId === requestRef.current) setLoading(false);
    }
  }

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      dialog.showModal();
      window.requestAnimationFrame(() => closeRef.current?.focus());
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const timer = window.setTimeout(() => void load(0, search, filter), 180);
    return () => window.clearTimeout(timer);
  }, [filter, open, refreshKey, search]);

  return (
      <dialog
        ref={dialogRef}
        className="workspace-history"
        aria-labelledby="workspace-history-title"
        onCancel={(event) => {
          event.preventDefault();
          onClose();
        }}
      >
        <button
          className="history-dialog-scrim"
          type="button"
          tabIndex={-1}
          aria-label="Close workspace history"
          onClick={onClose}
        />
        <div className="workspace-history-panel">
        <header>
          <div>
            <span>Workspace memory</span>
            <h2 id="workspace-history-title"><History aria-hidden /> History</h2>
            <p>Return to every saved result. Immutable history remains after its source recipe or conversation is deleted.</p>
          </div>
          <button ref={closeRef} type="button" aria-label="Close history" onClick={onClose}>
            <X aria-hidden />
          </button>
        </header>

        <label className="history-search">
          <Search aria-hidden />
          <span className="sr-only">Search workspace history</span>
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search every question and query"
          />
        </label>

        <div className="history-filters" aria-label="Filter history">
          {filters.map((option) => (
            <button
              key={option.id}
              type="button"
              aria-pressed={filter === option.id}
              onClick={() => setFilter(option.id)}
            >
              {option.label}
            </button>
          ))}
        </div>

        <div className="history-list" aria-live="polite" aria-busy={loading}>
          {error ? (
            <div className="history-state" role="alert">
              <strong>History is unavailable</strong>
              <span>{error}</span>
              <button type="button" onClick={() => void load()}><RotateCcw aria-hidden /> Try again</button>
            </div>
          ) : items.length ? (
            <ol>
              {items.map((item) => {
                const meta = kindMeta[item.kind];
                const Icon = meta.icon;
                const storage = item.snapshot_origin === "legacy_reconstruction"
                  ? { key: "reconstructed", label: "Reconstructed snapshot" }
                  : item.has_snapshot
                    ? { key: "exact", label: "Exact saved result" }
                    : { key: "legacy", label: "Legacy summary only" };
                return (
                  <li key={item.id}>
                    <button type="button" onClick={() => onUse(item)}>
                      <span className="history-kind" data-kind={item.kind}>
                        <Icon aria-hidden /> {meta.label}
                      </span>
                      <strong>{item.prompt}</strong>
                      <small>{item.summary}</small>
                      <time dateTime={item.created_at}>
                        <Clock3 aria-hidden />
                        {dateFormatter.format(new Date(item.created_at))}
                      </time>
                      <span className="history-storage" data-snapshot={storage.key}>
                        {storage.label}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ol>
          ) : !loading ? (
            <div className="history-state">
              <History aria-hidden />
              <strong>{search.trim() || filter !== "all" ? "No matching history" : "Your work will appear here"}</strong>
              <span>{search.trim() || filter !== "all" ? "Try another filter or search." : "Ask, explore, query, audit or chat—every interaction is saved to your local workspace."}</span>
            </div>
          ) : (
            <div className="history-state"><Clock3 aria-hidden /><strong>Loading history…</strong></div>
          )}
          {hasMore ? (
            <button className="history-load-more" type="button" disabled={loading} onClick={() => void load(items.length)}>
              {loading ? "Loading…" : "Load older history"}
            </button>
          ) : null}
        </div>
        </div>
      </dialog>
  );
}
