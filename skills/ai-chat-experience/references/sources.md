# Sources

Read this to see which standard or documentation backs a rule. Rules not listed here are the skill's own practice. Platform links are examples of where to check current limits; the rules apply to any chat platform.

| Source | Backs |
| --- | --- |
| [W3C WAI-ARIA 1.2: aria-live, aria-busy, role status and alert](https://www.w3.org/TR/wai-aria-1.2/) | Polite and assertive live regions, a status region separate from the streamed message, and `aria-busy` while a message streams. |
| [W3C Understanding WCAG 2.2: Status Messages (4.1.3)](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) | State changes such as "Reply complete" or "Reply failed" are announced without moving focus. |
| [W3C Understanding WCAG 2.2: Pause, Stop, Hide (2.2.2)](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html) | Looping and auto-updating content can be paused or stopped; loaders stop when the work ends. |
| [W3C Understanding WCAG 2.2: Animation from Interactions (2.3.3)](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html) | Typewriter, shimmer and pulse effects are removable. |
| [MDN: prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion) | Detecting the user's reduced-motion setting. |
| [MDN: KeyboardEvent.isComposing](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/isComposing) | Enter during input-method composition confirms the text instead of sending. |
| [MDN: AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController) | Aborting the client stream; on its own it does not cancel work on the server. |
| [WHATWG HTML: Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html) | Event identifiers and the `Last-Event-ID` header for resuming a stream after reconnect. |
| [RFC 9110: HTTP Semantics, Retry-After](https://www.rfc-editor.org/rfc/rfc9110) and [RFC 6585: 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585) | Reading the retry time from a rate-limit response and showing it as a countdown. |
| [OWASP Top 10 for LLM Applications 2025: LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) | Retrieved pages and tool results can carry instructions; output is rendered as untrusted. |
| [OWASP Top 10 for LLM Applications 2025: LLM05 Improper Output Handling](https://genai.owasp.org/llmrisk/llm052025-improper-output-handling/) | Model output passed to HTML sinks or code execution leads to cross-site scripting and worse; the render scan targets these sinks. |
| [OWASP Top 10 for LLM Applications 2025: LLM06 Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/) | Human approval for side-effecting tools, and limiting what runs without it. |
| [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) | Escaping by default, dangerous sinks, sanitising HTML with an allow-list, safe URL schemes. |
| [Slack API: chat.update](https://api.slack.com/methods/chat.update), [chat.postEphemeral](https://api.slack.com/methods/chat.postEphemeral) and [rate limits](https://api.slack.com/apis/rate-limits) | An example platform's edit-in-place, private error messages and per-method limits. |
| [Discord developer documentation: rate limits](https://discord.com/developers/docs/topics/rate-limits) | An example platform's rate-limit responses and retry headers. |
| [Microsoft Teams: update and delete bot messages](https://learn.microsoft.com/en-us/microsoftteams/platform/bots/how-to/update-and-delete-bot-messages) | An example platform's support for updating a bot message and its cards. |
| [Telegram Bot API](https://core.telegram.org/bots/api) | An example platform that can edit messages but has no ephemeral messages, so errors go to the thread or a direct chat. |
| [Turn-taking across languages](https://doi.org/10.1073/pnas.0903616106) | Observational human conversation varies by language and context; it does not establish a universal voice-agent silence threshold. |
| [Realtime conversation interruption](https://developers.openai.com/api/docs/guides/realtime-conversations) | A concrete provider documents transport-specific playback interruption and conversation truncation; other providers may differ. |
| [W3C captions and subtitles](https://www.w3.org/WAI/media/av/captions/) | Captions and transcripts support access to audio; check the applicable requirements for the actual medium rather than assuming all live calls share one rule. |
| [MDN microphone capture](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia) | Browser capture has permission, secure-context and failure modes; browser details do not automatically apply to native apps. |
