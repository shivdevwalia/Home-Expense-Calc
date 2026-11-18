import { it, expect, vi } from "vitest";
import { api } from "@/lib/api";
it("uses same-origin requests and preserves CSRF headers", async () => {
  const mocked = vi
    .fn()
    .mockResolvedValue({ ok: true, json: async () => ({ ok: true }) });
  vi.stubGlobal("fetch", mocked);
  await api("/expenses/1", {
    method: "PUT",
    headers: { "x-csrf-token": "test-token" },
    body: "{}",
  });
  expect(mocked.mock.calls[0][0]).toBe("/api/expenses/1");
  expect(mocked.mock.calls[0][1].credentials).toBe("same-origin");
  expect(mocked.mock.calls[0][1].headers["x-csrf-token"]).toBe("test-token");
});

it("retries a transient read failure without replaying financial writes", async () => {
  const mocked = vi
    .fn()
    .mockResolvedValueOnce({
      ok: false,
      status: 500,
      json: async () => {
        throw Error("HTML proxy failure");
      },
    })
    .mockResolvedValueOnce({ ok: true, status: 200, json: async () => [2026] });
  vi.stubGlobal("fetch", mocked);
  await expect(api("/reports/years")).resolves.toEqual([2026]);
  expect(mocked).toHaveBeenCalledTimes(2);
  expect(mocked.mock.calls[1][1].cache).toBe("no-store");
});

it("reuses the exact financial nonce after a network failure, then releases it after success", async () => {
  const mocked = vi
    .fn()
    .mockRejectedValueOnce(new TypeError("Connection lost"))
    .mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ ok: true }),
    });
  vi.stubGlobal("fetch", mocked);
  const request = {
    method: "POST",
    body: JSON.stringify({ amount: "100", note: "test" }),
  };
  await expect(api("/advances", request)).rejects.toThrow("Connection lost");
  await api("/advances", request);
  await api("/advances", request);
  const keys = mocked.mock.calls.map(
    (call) => call[1].headers["idempotency-key"],
  );
  expect(keys[0]).toBeTruthy();
  expect(keys[1]).toBe(keys[0]);
  expect(keys[2]).not.toBe(keys[0]);
});

it("keeps a nonce after server failure but clears it after a definitive client rejection", async () => {
  const mocked = vi
    .fn()
    .mockResolvedValueOnce({
      ok: false,
      status: 503,
      json: async () => ({ detail: "Unavailable" }),
    })
    .mockResolvedValueOnce({
      ok: false,
      status: 409,
      json: async () => ({ detail: "Stale version" }),
    })
    .mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ ok: true }),
    });
  vi.stubGlobal("fetch", mocked);
  const request = {
    method: "PUT",
    body: JSON.stringify({ amount: "2500", version: 1 }),
  };
  await expect(api("/expenses/retry-check", request)).rejects.toThrow(
    "Unavailable",
  );
  await expect(api("/expenses/retry-check", request)).rejects.toThrow(
    "Stale version",
  );
  await api("/expenses/retry-check", request);
  const keys = mocked.mock.calls.map(
    (call) => call[1].headers["idempotency-key"],
  );
  expect(keys[1]).toBe(keys[0]);
  expect(keys[2]).not.toBe(keys[0]);
});
