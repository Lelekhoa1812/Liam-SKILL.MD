import { describe, expect, it } from "vitest";
import { charBudgetFor, estimateTokens, MAX_REQUEST_TOKENS } from "./tokens";

describe("estimateTokens", () => {
  it("returns zero for empty text", () => {
    expect(estimateTokens("")).toBe(0);
  });
  it("rounds up and stays conservative (3 characters per token)", () => {
    expect(estimateTokens("abc")).toBe(1);
    expect(estimateTokens("abcd")).toBe(2);
  });
  it("accepts about 200k tokens of text and rejects clearly larger text", () => {
    expect(estimateTokens("x".repeat(charBudgetFor(MAX_REQUEST_TOKENS)))).toBe(MAX_REQUEST_TOKENS);
    expect(estimateTokens("x".repeat(charBudgetFor(MAX_REQUEST_TOKENS) + 1))).toBe(MAX_REQUEST_TOKENS + 1);
  });
});
