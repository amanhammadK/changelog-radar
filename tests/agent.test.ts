import { describe, it, expect } from "vitest";
import { research, run } from "../src/agent.js";

describe("Market Research Agent", () => {
  it("research returns results", async () => {
    const r = await research({ topic: "AI" });
    expect(r).toBeDefined();
  });

  it("run returns execution result", async () => {
    const r = await run({ query: "market trends" });
    expect(r).toBeDefined();
  });
});
