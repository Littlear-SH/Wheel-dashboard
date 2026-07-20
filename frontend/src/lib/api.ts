import type { Dashboard } from "../types";

export async function fetchDashboard(): Promise<Dashboard> {
  const res = await fetch(`/api/dashboard`);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `请求失败 (${res.status})`);
  }
  return res.json();
}
