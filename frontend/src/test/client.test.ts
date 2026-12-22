import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, api } from "../api/client";

function problem(status: number, title: string, detail: string): Response {
  return new Response(JSON.stringify({ title, detail, request_id: "req-1" }), {
    status,
    headers: { "Content-Type": "application/problem+json" },
  });
}

afterEach(() => vi.unstubAllGlobals());

describe("API errors", () => {
  it.each([
    [429, "Rate Limit Exceeded", "Wait a minute and try again."],
    [504, "Request Timeout", "The calculation took longer than 30 seconds and was stopped."],
  ])("shows the reason of a %i at once instead of retrying", async (status, title, detail) => {
    const fetchMock = vi.fn(() => Promise.resolve(problem(status, title, detail)));
    vi.stubGlobal("fetch", fetchMock);
    const error = await api.getHealth().catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status, title, detail, requestId: "req-1" });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
