import {
  ChartNoAxesCombined,
  CircleUserRound,
  CookingPot,
  Database,
  FileCheck2,
  History,
  MessagesSquare,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Settings2,
  TerminalSquare,
  X,
} from "lucide-react";
import type { PageId } from "../types";
import type { LocalUser } from "../types";

const groups: Array<{
  label: string;
  items: Array<{ id: PageId; label: string; icon: typeof Search }>;
}> = [
  {
    label: "Workspace",
    items: [
      { id: "ask", label: "Ask FoodGraph", icon: Search },
      { id: "recipes", label: "Recipe Studio", icon: CookingPot },
      { id: "conversations", label: "Conversations", icon: MessagesSquare },
      { id: "graph", label: "Graph Explorer", icon: Network },
      { id: "query", label: "Query Lab", icon: TerminalSquare },
    ],
  },
  {
    label: "Trust",
    items: [
      { id: "audit", label: "Evidence & Audit", icon: FileCheck2 },
      { id: "evaluation", label: "Quality checks", icon: ChartNoAxesCombined },
    ],
  },
  {
    label: "Data",
    items: [
      { id: "data", label: "Data & Sources", icon: Database },
      { id: "system", label: "System", icon: Settings2 },
    ],
  },
];

export function AppSidebar({
  page,
  compact,
  mobileOpen,
  disabled,
  onNavigate,
  onToggleCompact,
  onCloseMobile,
  user,
  onOpenWorkspace,
  historyOpen,
  onOpenHistory,
}: {
  page: PageId;
  compact: boolean;
  mobileOpen: boolean;
  disabled: boolean;
  onNavigate: (page: PageId) => void;
  onToggleCompact: () => void;
  onCloseMobile: () => void;
  user: LocalUser;
  onOpenWorkspace: () => void;
  historyOpen: boolean;
  onOpenHistory: () => void;
}) {
  return (
    <>
      <button
        className="sidebar-scrim"
        type="button"
        aria-label="Close navigation"
        data-visible={mobileOpen || undefined}
        onClick={onCloseMobile}
      />
      <aside
        className="app-sidebar"
        data-compact={compact || undefined}
        data-mobile-open={mobileOpen || undefined}
        aria-label="FoodGraph navigation"
      >
        <div className="sidebar-mobile-heading">
          <strong>Navigate FoodGraph</strong>
          <button type="button" aria-label="Close navigation" onClick={onCloseMobile}>
            <X aria-hidden />
          </button>
        </div>
        <button
          className="sidebar-collapse"
          type="button"
          aria-label={compact ? "Expand navigation" : "Collapse navigation"}
          aria-expanded={!compact}
          onClick={onToggleCompact}
        >
          {compact ? <PanelLeftOpen aria-hidden /> : <PanelLeftClose aria-hidden />}
          <span>{compact ? "Expand" : "Collapse navigation"}</span>
        </button>
        <nav>
          {groups.map((group) => (
            <section key={group.label} aria-labelledby={`nav-${group.label.toLowerCase()}`}>
              <p id={`nav-${group.label.toLowerCase()}`}>{group.label}</p>
              <ul>
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <li key={item.id}>
                      <button
                        type="button"
                        aria-current={page === item.id ? "page" : undefined}
                        aria-label={compact ? item.label : undefined}
                        title={item.label}
                        disabled={disabled}
                        onClick={() => onNavigate(item.id)}
                      >
                        <Icon aria-hidden />
                        <span>
                          <strong>{item.label}</strong>
                        </span>
                      </button>
                    </li>
                  );
                })}
                {group.label === "Workspace" ? (
                  <li>
                    <button
                      id="workspace-history-trigger"
                      type="button"
                      aria-expanded={historyOpen}
                      aria-label={compact ? "History" : undefined}
                      title="History"
                      disabled={disabled}
                      onClick={onOpenHistory}
                    >
                      <History aria-hidden />
                      <span><strong>History</strong></span>
                    </button>
                  </li>
                ) : null}
              </ul>
            </section>
          ))}
        </nav>
        <button
          className="sidebar-account"
          type="button"
          aria-label={`Open workspace for ${user.display_name}`}
          title={compact ? `Workspace — ${user.display_name}` : undefined}
          onClick={onOpenWorkspace}
        >
          <CircleUserRound aria-hidden />
          <span><strong>{user.display_name}</strong></span>
        </button>
      </aside>
    </>
  );
}
