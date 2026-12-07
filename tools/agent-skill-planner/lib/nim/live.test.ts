// Live smoke test against NVIDIA NIM. Skipped unless NVIDIA_NIM_LIVE=1 and a key is configured.
// It uses real quota, so it runs on demand only. Keys are never printed.
import { describe, expect, it } from "vitest";
import { callAgent } from "./agent";
import { NIM_MODELS } from "./models";

const LIVE = process.env.NVIDIA_NIM_LIVE === "1" && Boolean(process.env.NVIDIA_NIM_API_KEY_1?.trim());

describe.skipIf(!LIVE)("live NVIDIA NIM smoke", () => {
  for (const model of NIM_MODELS) {
    it(`returns a complete JSON reply from ${model}`, async () => {
      const reply = await callAgent(
        {
          role: "smoke",
          system: "Reply with one JSON object and nothing else. No markdown.",
          user: 'Return {"ok": true, "task": "planner smoke"}',
          cacheKey: "live-smoke",
          maxTokens: 200,
          temperature: 0,
        },
        { models: [model] },
      );
      console.log(`[live] model=${model} finish=${reply.finish} ms=${reply.ms} chars=${reply.text.length}`);
      expect(reply.finish).toBe("stop");
      expect(JSON.parse(reply.text.trim())).toMatchObject({ ok: true });
    }, 300_000);
  }
});
