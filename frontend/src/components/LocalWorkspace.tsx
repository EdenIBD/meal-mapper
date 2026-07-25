import { Check, Clock3, KeyRound, LogIn, LogOut, Plus, Save, ShieldCheck, Sparkles } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";
import { api } from "../api";
import type { ActivityItem, LocalUser, UserRecipe } from "../types";

function localTime(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : date.toLocaleString();
}

function RecipeDraftForm({ onSaved }: { onSaved: () => Promise<void> }) {
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string>();

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setMessage(undefined);
    try {
      await api.createUserRecipe({
        title,
        summary,
        body: { ingredients: [], steps: [], language: navigator.language },
        source: { kind: "user-authored", attribution: "Created in Meal Mapper" },
      });
      setTitle("");
      setSummary("");
      setMessage("Draft saved. Add ingredients and steps in the next recipe editor iteration.");
      await onSaved();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not save this draft.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="local-draft-form" onSubmit={submit}>
      <div className="local-panel-heading">
        <div><span>New recipe</span><h3>Start a private draft</h3></div>
        <Plus aria-hidden />
      </div>
      <label><span>Recipe title</span><input value={title} required minLength={3} maxLength={160} onChange={(event) => setTitle(event.target.value)} placeholder="e.g. Weekend oat bowl" /></label>
      <label><span>What are you making?</span><textarea value={summary} maxLength={1_000} onChange={(event) => setSummary(event.target.value)} placeholder="A brief note about the intent, dietary constraints or source." /></label>
      <button className="local-primary" type="submit" disabled={saving || title.trim().length < 3}>
        <Save aria-hidden /> {saving ? "Saving…" : "Save draft"}
      </button>
      {message ? <p className="local-form-message" role="status">{message}</p> : null}
    </form>
  );
}

function SignedInWorkspace({ user, onSignOut }: { user: LocalUser; onSignOut: () => Promise<void> }) {
  const [recipes, setRecipes] = useState<UserRecipe[]>([]);
  const [activity, setActivity] = useState<ActivityItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string>();
  const [publishing, setPublishing] = useState<string>();
  const [settings, setSettings] = useState<Record<string, unknown>>(user.settings || {});
  const [settingsMessage, setSettingsMessage] = useState<string>();

  async function refresh() {
    setLoading(true);
    try {
      const [recipesResponse, activityResponse] = await Promise.all([api.userRecipes(), api.activity()]);
      setRecipes(recipesResponse.recipes);
      setActivity(activityResponse.items);
      setError(undefined);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not load your local workspace.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void refresh(); }, []);

  async function publish(recipe: UserRecipe) {
    setPublishing(recipe.id);
    try {
      await api.publishUserRecipe(recipe.id);
      await refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not publish this recipe.");
    } finally {
      setPublishing(undefined);
    }
  }

  async function saveSettings(event: FormEvent) {
    event.preventDefault();
    try {
      const result = await api.updateSettings(settings);
      setSettings(result.settings);
      setSettingsMessage("Preferences saved locally on this laptop.");
    } catch (cause) {
      setSettingsMessage(cause instanceof Error ? cause.message : "Could not save preferences.");
    }
  }

  return (
    <div className="local-workspace" aria-busy={loading}>
      <section className="local-profile local-panel">
        <div className="local-profile-mark"><ShieldCheck aria-hidden /></div>
        <div><span>Local workspace</span><h3>{user.display_name}</h3><p>{user.email}</p></div>
        <button className="local-quiet" type="button" onClick={() => void onSignOut()}><LogOut aria-hidden /> Sign out</button>
      </section>
      {error ? <p className="local-error" role="alert">{error}</p> : null}
      <div className="local-workspace-grid">
        <div className="local-stack">
          <RecipeDraftForm onSaved={refresh} />
          <section className="local-panel local-recipes">
            <div className="local-panel-heading"><div><span>Your recipes</span><h3>Versioned and private by default</h3></div><span className="local-count">{recipes.length}</span></div>
            {loading ? <p className="local-muted">Loading your saved work…</p> : null}
            {!loading && recipes.length === 0 ? <p className="local-muted">No local drafts yet. Create one above, then publish only when you are ready to share it.</p> : null}
            <ul>
              {recipes.map((recipe) => {
                const current = recipe.latest;
                return <li key={recipe.id}>
                  <div><strong>{current?.title || "Untitled recipe"}</strong><small>{current?.summary || "No description"}</small><span>v{current?.number || 1} · {current?.status || "draft"} · {localTime(current?.updated_at || recipe.updated_at)}</span></div>
                  {current?.status === "draft" ? <button className="local-publish" type="button" disabled={publishing === recipe.id} onClick={() => void publish(recipe)}><Check aria-hidden /> {publishing === recipe.id ? "Publishing…" : "Publish"}</button> : <span className="local-published"><Check aria-hidden /> Published</span>}
                </li>;
              })}
            </ul>
          </section>
        </div>
        <div className="local-stack">
          <form className="local-panel local-settings" onSubmit={saveSettings}>
            <div className="local-panel-heading"><div><span>Preferences</span><h3>Personal defaults</h3></div><KeyRound aria-hidden /></div>
            <label><span>Default evidence agent</span><select value={String(settings.default_agent_mode || "live")} onChange={(event) => setSettings((current) => ({ ...current, default_agent_mode: event.target.value }))}><option value="live">Live model, bounded tools</option><option value="replay">Deterministic replay</option></select></label>
            <label><span>Voice provider</span><select value={String(settings.voice_provider || "not-configured")} onChange={(event) => setSettings((current) => ({ ...current, voice_provider: event.target.value }))}><option value="not-configured">Not configured</option><option value="elevenlabs">ElevenLabs (future setup)</option><option value="onlim">Onlim (future setup)</option></select></label>
            <label className="local-checkbox"><input type="checkbox" checked={Boolean(settings.reduced_motion)} onChange={(event) => setSettings((current) => ({ ...current, reduced_motion: event.target.checked }))} /><span>Reduce interface motion</span></label>
            <button className="local-secondary" type="submit">Save preferences</button>
            {settingsMessage ? <p className="local-form-message" role="status">{settingsMessage}</p> : null}
          </form>
          <section className="local-panel local-activity">
            <div className="local-panel-heading"><div><span>Activity journal</span><h3>Grounded work, kept locally</h3></div><Clock3 aria-hidden /></div>
            {loading ? <p className="local-muted">Loading recent activity…</p> : null}
            {!loading && activity.length === 0 ? <p className="local-muted">Search, Query, Audit, Agent and recipe work will appear here after you are signed in.</p> : null}
            <ol>{activity.slice(0, 10).map((item) => <li key={item.id}><span data-kind={item.kind}>{item.kind}</span><div><strong>{item.prompt}</strong><small>{item.summary}</small><time>{localTime(item.created_at)}</time></div></li>)}</ol>
          </section>
        </div>
      </div>
    </div>
  );
}

export function LocalWorkspace({ user, onAuthenticated, onSignOut, authOnly = false }: { user: LocalUser | null | undefined; onAuthenticated: (user: LocalUser) => void; onSignOut: () => Promise<void>; authOnly?: boolean }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [remember, setRemember] = useState(true);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string>();

  async function submit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(undefined);
    try {
      const result = mode === "register"
        ? await api.register({ email, password, display_name: displayName, remember })
        : await api.login({ email, password, remember });
      onAuthenticated(result.user);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not open this local workspace.");
    } finally { setPending(false); }
  }

  if (user) return <SignedInWorkspace user={user} onSignOut={onSignOut} />;
  return <section className={`local-auth-shell${authOnly ? " local-auth-only" : ""}`}>
    {!authOnly ? <div className="local-auth-intro"><Sparkles aria-hidden /><span>Private by default</span><h2>Save the work behind every answer.</h2><p>Create a local account to keep recipe drafts, settings and a concise journal of Ground, Query, Audit and Agent work on this laptop.</p><ul><li>Opaque session cookie; password verifier only</li><li>No external identity provider or cloud sync</li><li>Generated recipes remain drafts until you publish</li></ul></div> : null}
    <form className="local-auth-card" onSubmit={submit}>
      <div className="local-auth-heading">
        <span>Meal Mapper workspace</span>
        <h2>{mode === "login" ? "Welcome back" : "Create your account"}</h2>
        <p>{mode === "login" ? "Sign in to continue your saved work." : "Your recipes, settings and activity stay on this laptop."}</p>
      </div>
      <div className="local-auth-switch"><button type="button" data-active={mode === "login" || undefined} onClick={() => setMode("login")}>Sign in</button><button type="button" data-active={mode === "register" || undefined} onClick={() => setMode("register")}>Create account</button></div>
      {mode === "register" ? <label><span>Name</span><input value={displayName} required minLength={2} maxLength={80} onChange={(event) => setDisplayName(event.target.value)} autoComplete="name" /></label> : null}
      <label><span>{mode === "login" ? "Email or username" : "Email"}</span><input value={email} required type={mode === "login" ? "text" : "email"} onChange={(event) => setEmail(event.target.value)} autoComplete={mode === "login" ? "username" : "email"} placeholder={mode === "register" ? "you@example.com" : undefined} /></label>
      <label><span>Password</span><input value={password} required type="password" minLength={mode === "register" ? 10 : 1} onChange={(event) => setPassword(event.target.value)} autoComplete={mode === "register" ? "new-password" : "current-password"} /></label>
      <label className="local-remember"><input type="checkbox" checked={remember} onChange={(event) => setRemember(event.target.checked)} /><span>Keep me signed in</span></label>
      <small>{mode === "register" ? "At least 10 characters. Stored only as a salted password verifier." : "Local Docker demo: admin / admin"}</small>
      <button className="local-primary" type="submit" disabled={pending}><LogIn aria-hidden /> {pending ? "Opening…" : mode === "register" ? "Create local account" : "Sign in"}</button>
      {error ? <p className="local-error" role="alert">{error}</p> : null}
    </form>
  </section>;
}
