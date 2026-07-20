import type { Dashboard, IntradayDeck } from "../types";

async function getJson<T>(url: string): Promise<T> {
  const res = await fetch(url);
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
