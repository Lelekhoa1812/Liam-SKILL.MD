/**
 * Conservative token estimate for budgeting prompts and enforcing the 20k-token request limit.
 *
 * Tokenisers vary by model, and code and non-English text cost more tokens per character than
 * English prose. Dividing characters by 3 (rather than the common 4) over-counts English and
 * roughly matches code, so a request accepted here is very unlikely to exceed the real limit.
 */
export const CHARS_PER_TOKEN = 3;

export const MAX_REQUEST_TOKENS = 20_000;

export function estimateTokens(text: string): number {
  if (!text) return 0;
  return Math.ceil(text.length / CHARS_PER_TOKEN);
}

export function charBudgetFor(tokens: number): number {
  return tokens * CHARS_PER_TOKEN;
}
