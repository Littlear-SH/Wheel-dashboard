import type { Dashboard, IntradayDeck } from "../types";

async function getJson<T>(url: string): Promise<T> {
  // never serve a stale cached response — the snapshot changes on each refresh
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `请求失败 (${res.status})`);
  }
  return res.json();
}

export function fetchDashboard(): Promise<Dashboard> {
  return getJson<Dashboard>(`/api/dashboard`);
}

export function fetchIntraday(): Promise<IntradayDeck> {
  return getJson<IntradayDeck>(`/api/intraday`);
}
