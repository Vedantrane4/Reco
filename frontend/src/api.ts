export type Health = { status: string; version: string; mode: "fake" | "live" };

// Same-origin only. The browser never talks to the TMS and never holds a TMS key.
export async function fetchHealth(fetchImpl: typeof fetch = fetch): Promise<Health> {
  const res = await fetchImpl("/api/health", { headers: { Accept: "application/json" } });
  if (!res.ok) throw new Error(`health ${res.status}`);
  return (await res.json()) as Health;
}
