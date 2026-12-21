// @vitest-environment jsdom
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import App from "./App";
import { fetchHealth } from "./api";

afterEach(cleanup);

describe("App", () => {
  it("shows API health from the backend", async () => {
    render(<App load={async () => ({ status: "ok", version: "0.1.0", mode: "fake" })} />);
    expect(await screen.findByText("ok · v0.1.0 · fake mode")).toBeTruthy();
  });

  it("shows unavailable when the API fails", async () => {
    render(<App load={async () => Promise.reject(new Error("down"))} />);
    expect(await screen.findByText("API unavailable")).toBeTruthy();
  });
});

describe("fetchHealth", () => {
  it("calls the same-origin health route only", async () => {
    const urls: string[] = [];
    const fake = (async (input: RequestInfo | URL) => {
      urls.push(String(input));
      return new Response(JSON.stringify({ status: "ok", version: "x", mode: "fake" }), { status: 200 });
    }) as typeof fetch;
    await fetchHealth(fake);
    expect(urls).toEqual(["/api/health"]);
  });
});
