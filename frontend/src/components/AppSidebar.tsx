import { useEffect, useState } from "react";
import {
  BookOpen,
  ChartNoAxesCombined,
  ChevronDown,
  CircleUserRound,
  CookingPot,
  Database,
  FileCheck2,
  FolderHeart,
  History,
  MessageSquareText,
  MessagesSquare,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  Search,
  Settings2,
  Sparkles,
  TerminalSquare,
  Trash2,
  X,
} from "lucide-react";
import type { RecipeSection } from "./RecipeStudio";
import type { LocalUser, PageId, SavedConversation } from "../types";

const groups: Array<{
  label: string;
  items: Array<{ id: PageId; label: string; icon: typeof Search }>;
}> = [
  {
    label: "Workspace",
    items: [
      { id: "ask", label: "Ask Meal Mapper", icon: Search },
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

const recipeSections: Array<{
  id: RecipeSection;
  label: string;
  description: string;
  icon: typeof Search;
}> = [
  { id: "create", label: "Create recipe", description: "Generate from your products", icon: Sparkles },
  { id: "saved", label: "My recipes", description: "Your saved cookbook", icon: FolderHeart },
  { id: "library", label: "Source library", description: "Reviewed references", icon: BookOpen },
];

const conversationDateFormatter = new Intl.DateTimeFormat(undefined, {
  month: "short",
  day: "numeric",
});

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
  recipeSection,
  onRecipeSectionChange,
  conversations,
  activeConversationId,
  onNewConversation,
  onOpenConversation,
  onDeleteConversation,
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
  recipeSection: RecipeSection;
  onRecipeSectionChange: (section: RecipeSection) => void;
  conversations: SavedConversation[];
  activeConversationId?: string;
  onNewConversation: () => void;
  onOpenConversation: (id: string) => Promise<unknown>;
  onDeleteConversation: (id: string) => Promise<void>;
}) {
  const [recipeExpanded, setRecipeExpanded] = useState(page === "recipes");
  const [conversationsExpanded, setConversationsExpanded] = useState(page === "conversations");
  const [openingConversationId, setOpeningConversationId] = useState<string>();

  useEffect(() => {
    setRecipeExpanded(page === "recipes");
    setConversationsExpanded(page === "conversations");
  }, [page]);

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
        aria-label="Meal Mapper navigation"
      >
        <div className="sidebar-mobile-heading">
          <strong>Navigate Meal Mapper</strong>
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
                  if (item.id === "recipes") {
                    return (
                      <li className="sidebar-section-group" key={item.id}>
                        <button
                          className="sidebar-section-toggle"
                          type="button"
                          data-current={page === "recipes" || undefined}
                          aria-expanded={recipeExpanded}
                          aria-label={compact ? item.label : undefined}
                          title={item.label}
                          disabled={disabled}
                          onClick={() => {
                            if (compact) {
                              onNavigate("recipes");
                              return;
                            }
                            setRecipeExpanded((value) => !value);
                          }}
                        >
                          <Icon aria-hidden />
                          <span><strong>{item.label}</strong></span>
                          <ChevronDown className="sidebar-disclosure" aria-hidden />
                        </button>
                        {recipeExpanded && !compact ? (
                          <ul className="sidebar-submenu" aria-label="Recipe Studio sections">
                            {recipeSections.map((recipeItem) => {
                              const RecipeIcon = recipeItem.icon;
                              return (
                                <li key={recipeItem.id}>
                                  <button
                                    type="button"
                                    aria-current={
                                      page === "recipes" && recipeSection === recipeItem.id
                                        ? "page"
                                        : undefined
                                    }
                                    disabled={disabled}
                                    onClick={() => {
                                      onRecipeSectionChange(recipeItem.id);
                                      if (page !== "recipes") onNavigate("recipes");
                                      else onCloseMobile();
                                    }}
                                  >
                                    <RecipeIcon aria-hidden />
                                    <span>
                                      <strong>{recipeItem.label}</strong>
                                      <small>{recipeItem.description}</small>
                                    </span>
                                  </button>
                                </li>
                              );
                            })}
                          </ul>
                        ) : null}
                      </li>
                    );
                  }
                  if (item.id === "conversations") {
                    return (
                      <li className="sidebar-section-group" key={item.id}>
                        <button
                          className="sidebar-section-toggle"
                          type="button"
                          data-current={page === "conversations" || undefined}
                          aria-expanded={conversationsExpanded}
                          aria-label={compact ? item.label : undefined}
                          title={item.label}
                          disabled={disabled}
                          onClick={() => {
                            if (compact) {
                              onNavigate("conversations");
                              return;
                            }
                            setConversationsExpanded((value) => !value);
                          }}
                        >
                          <Icon aria-hidden />
                          <span><strong>{item.label}</strong></span>
                          <ChevronDown className="sidebar-disclosure" aria-hidden />
                        </button>
                        {conversationsExpanded && !compact ? (
                          <ul className="sidebar-submenu sidebar-conversation-submenu" aria-label="Saved conversations">
                            <li>
                              <button
                                type="button"
                                onClick={() => {
                                  onNewConversation();
                                  if (page !== "conversations") onNavigate("conversations");
                                  else onCloseMobile();
                                }}
                              >
                                <Plus aria-hidden />
                                <span><strong>New conversation</strong></span>
                              </button>
                            </li>
                            {conversations.map((conversation) => (
                              <li
                                className="sidebar-conversation-item"
                                data-active={conversation.id === activeConversationId || undefined}
                                key={conversation.id}
                              >
                                <button
                                  className="sidebar-conversation-open"
                                  type="button"
                                  aria-current={conversation.id === activeConversationId ? "page" : undefined}
                                  disabled={disabled || openingConversationId === conversation.id}
                                  onClick={async () => {
                                    setOpeningConversationId(conversation.id);
                                    if (page !== "conversations") onNavigate("conversations");
                                    try {
                                      await onOpenConversation(conversation.id);
                                      onCloseMobile();
                                    } finally {
                                      setOpeningConversationId(undefined);
                                    }
                                  }}
                                >
                                  <MessageSquareText aria-hidden />
                                  <span>
                                    <strong>{conversation.title}</strong>
                                    <small>
                                      {openingConversationId === conversation.id
                                        ? "Opening…"
                                        : conversationDateFormatter.format(new Date(conversation.updated_at))}
                                    </small>
                                  </span>
                                </button>
                                <button
                                  className="sidebar-conversation-delete"
                                  type="button"
                                  aria-label={`Delete conversation: ${conversation.title}`}
                                  disabled={disabled}
                                  onClick={() => void onDeleteConversation(conversation.id)}
                                >
                                  <Trash2 aria-hidden />
                                </button>
                              </li>
                            ))}
                          </ul>
                        ) : null}
                      </li>
                    );
                  }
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
