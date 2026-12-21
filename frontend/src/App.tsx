import { useEffect, useState } from "react";
import { fetchHealth, type Health } from "./api";

type State = { kind: "loading" } | { kind: "ok"; health: Health } | { kind: "error" };

export default function App({ load = fetchHealth }: { load?: () => Promise<Health> }) {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let active = true;
    load()
      .then((health) => active && setState({ kind: "ok", health }))
      .catch(() => active && setState({ kind: "error" }));
    return () => {
      active = false;
    };
  }, [load]);

  return (
    <main className="mx-auto max-w-xl p-6">
      <h1 className="text-2xl font-semibold">RecoverAI</h1>
      <p className="mt-1 text-sm text-slate-600">Dellivery NDR recovery pilot — baseline build</p>
      <section className="mt-6 rounded-lg border border-slate-200 bg-white p-4" aria-live="polite">
        <h2 className="text-sm font-medium text-slate-500">API status</h2>
        {state.kind === "loading" && <p data-testid="status">Checking…</p>}
        {state.kind === "error" && (
          <p data-testid="status" className="text-red-700">
            API unavailable
          </p>
        )}
        {state.kind === "ok" && (
          <p data-testid="status" className="text-emerald-700">
            {state.health.status} · v{state.health.version} · {state.health.mode} mode
          </p>
        )}
      </section>
    </main>
  );
}
