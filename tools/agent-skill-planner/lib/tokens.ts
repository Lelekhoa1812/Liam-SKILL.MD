/**
 * Conservative token estimate for budgeting prompts and enforcing the 200k-token request limit.
 *
 * Tokenisers vary by model, and code and non-English text cost more tokens per character than
 * English prose. Dividing characters by 3 (rather than the common 4) over-counts English and
 * roughly matches code, so a request accepted here is very unlikely to exceed the real limit.
 */
export const CHARS_PER_TOKEN = 3;

/**
 * The largest request the pipeline accepts. The smallest model in the pipeline has a 262,144-token hosted window.
 * Its fallback prompts add about 25k tokens (the skill catalogue, a 16k brief, and the draft and critique), and the
 * architect writes up to 9k tokens back. 200k leaves headroom under that window, and the estimate is conservative.
 */
export const MAX_REQUEST_TOKENS = 200_000;

export function estimateTokens(text: string): number {
  if (!text) return 0;
  return Math.ceil(text.length / CHARS_PER_TOKEN);
}

export function charBudgetFor(tokens: number): number {
  return tokens * CHARS_PER_TOKEN;
}
