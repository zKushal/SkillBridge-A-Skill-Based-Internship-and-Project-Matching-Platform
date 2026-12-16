import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, errorMessage, qs } from "@/lib/api";

function mockFetch(status: number, body: unknown) {
  const fn = vi.fn(async () => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } }));
  vi.stubGlobal("fetch", fn);
  return fn;
}
afterEach(() => { vi.unstubAllGlobals(); document.cookie = "sb_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT"; });

describe("qs", () => {
  it("skips empty values and repeats arrays", () => {
    expect(qs({ a: "", b: null, c: undefined, d: 1, skill: ["react", "python"] })).toBe("?d=1&skill=react&skill=python");
  });
});

describe("api client", () => {
  it("sends the CSRF token on unsafe methods only", async () => {
    document.cookie = "sb_csrf=tok123";
    const f = mockFetch(200, { ok: true });
    await api.post("/x", { a: 1 });
    await api.get("/y");
    const postHeaders = (f.mock.calls[0] as unknown as [string, RequestInit])[1].headers as Record<string, string>;
    const getHeaders = (f.mock.calls[1] as unknown as [string, RequestInit])[1].headers as Record<string, string>;
    expect(postHeaders["X-CSRF-Token"]).toBe("tok123");
    expect(getHeaders["X-CSRF-Token"]).toBeUndefined();
    expect((f.mock.calls[0] as unknown as [string])[0]).toBe("/api/v1/x");
  });

  it("parses the backend error envelope including field errors", async () => {
    mockFetch(422, { error: { code: "validation_error", message: "Invalid input", details: [{ field: "email", message: "Not a valid email" }] } });
    const err = await api.post("/auth/login", {}).catch((e: ApiError) => e) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(422);
    expect(err.code).toBe("validation_error");
    expect(err.fieldErrors).toEqual([{ field: "email", message: "Not a valid email" }]);
    expect(errorMessage(err)).toBe("Email: Not a valid email");
  });

  it("reports network failures clearly", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("fail"); }));
    const err = await api.get("/z").catch((e: ApiError) => e) as ApiError;
    expect(err.code).toBe("network_error");
  });
});
