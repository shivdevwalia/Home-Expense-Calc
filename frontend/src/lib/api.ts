export type AuthSession = {
  user: { id: string; email: string };
  household: { id: string; timezone: string };
  csrf: string;
};
// Keep a failed request's nonce for exact retries within this browser session.
// Successful/definitively rejected requests release it so intentional new entries remain possible.
const pendingWrites = new Map<string, string>();
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method || "GET").toUpperCase();
  const financial =
    /^(\/expenses|\/staff|\/advances|\/obligations|\/alerts)/.test(path);
  const signature =
    financial && ["POST", "PUT", "DELETE"].includes(method)
      ? `${method}:${path}:${typeof init.body === "string" ? init.body : ""}`
      : null;
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...Object.fromEntries(new Headers(init.headers)),
  };
  if (signature && !headers["idempotency-key"]) {
    const key = pendingWrites.get(signature) || crypto.randomUUID();
    pendingWrites.set(signature, key);
    headers["idempotency-key"] = key;
  }
  let r: Response | undefined;
  const attempts = method === "GET" ? 2 : 1;
  for (let attempt = 0; attempt < attempts; attempt++) {
    try {
      r = await fetch(`/api${path}`, {
        ...init,
        credentials: "same-origin",
        cache: "no-store",
        headers,
      });
      if (r.status >= 500 && attempt + 1 < attempts) continue;
      break;
    } catch (error) {
      if (attempt + 1 === attempts) throw error;
    }
  }
  if (!r) throw new Error("Could not reach the server. Please try again.");
  const body = await r
    .json()
    .catch(() => ({ detail: "Server unavailable. Please try again." }));
  if (signature && (r.ok || r.status < 500)) pendingWrites.delete(signature);
  if (r.ok && path === "/auth/logout") pendingWrites.clear();
  if (!r.ok) throw failure(body.detail);
  return body as T;
}
function failure(detail: unknown) {
  return new Error(
    typeof detail === "string"
      ? detail
      : Array.isArray(detail)
        ? detail.map((e: { message: string }) => e.message).join("; ")
        : "Request failed",
  );
}
// POST to a route that answers with one JSON event per line. onText receives the text so far;
// the returned result is the authoritative answer.
export async function streamApi<T>(
  path: string,
  init: RequestInit,
  onText: (text: string) => void,
): Promise<T> {
  const r = await fetch(`/api${path}`, {
    ...init,
    method: "POST",
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...Object.fromEntries(new Headers(init.headers)),
    },
  });
  if (!r.ok || !r.body) {
    const body = await r
      .json()
      .catch(() => ({ detail: "Server unavailable. Please try again." }));
    throw failure(body.detail);
  }
  const reader = r.body.getReader(),
    decoder = new TextDecoder();
  let pending = "",
    text = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    const lines = (pending + decoder.decode(value, { stream: true })).split(
      "\n",
    );
    pending = lines.pop() || "";
    const before = text;
    for (const line of lines) {
      const event = JSON.parse(line);
      if (event.type === "done") return event.result as T;
      if (event.type === "error") throw failure(event.detail);
      if (event.type === "text") text += event.text;
    }
    if (text !== before) onText(text);
  }
  throw new Error("The connection was interrupted. Please try again.");
}
