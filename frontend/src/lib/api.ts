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

/** Undo the most recent confirmed sweep (removes its ledger line). */
export async function undoSweep(): Promise<{ ok: boolean }> {
  const res = await fetch(`/api/sweep/undo`, { method: "POST", cache: "no-store" });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `撤销失败 (${res.status})`);
  }
  return res.json();
}

/** Record a sweep you already transferred in IBKR; ratchets the baseline. */
export async function confirmSweep(
  amount?: number,
  note?: string,
): Promise<{ ok: boolean; amount: number; baselineAfter: number }> {
  const res = await fetch(`/api/sweep/confirm`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    cache: "no-store",
    body: JSON.stringify({ amount, note }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `确认失败 (${res.status})`);
  }
  return res.json();
}
