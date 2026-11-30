import { firebaseAuth } from "./firebase";

export const BACKEND_URL =
  process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000";

export interface ActorHeaders {
  uid: string;
  role: string;
  companyId?: string;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  actor: ActorHeaders = { uid: "demo-ops-director", role: "operations_director" }
): Promise<T> {
  const headers = new Headers(options.headers || {});
  headers.set("Content-Type", "application/json");
  headers.set("x-actor-uid", actor.uid);
  headers.set("x-actor-role", actor.role);
  if (actor.companyId) {
    headers.set("x-actor-company", actor.companyId);
  }

  if (firebaseAuth?.currentUser) {
    try {
      const idToken = await firebaseAuth.currentUser.getIdToken();
      headers.set("Authorization", `Bearer ${idToken}`);
    } catch {
      // proceed without Bearer if token fetch fails
    }
  }

  const res = await fetch(`${BACKEND_URL}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || detail;
    } catch {
      // ignore parse failure
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}
