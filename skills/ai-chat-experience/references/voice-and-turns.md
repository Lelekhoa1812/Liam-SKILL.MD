# Voice, turn-taking and session coordination

Read when designing, building or reviewing spoken dialogue, voice-plus-text sessions, or transitions between voice and text. This is an engineering contract and set of design hypotheses, not proof that a voice feels human. Measure with consenting participants and accessible alternatives before choosing defaults.

## Visible controls and consent

Make microphone permission, microphone on/off, active capture, recording and upload distinct. Explain when audio leaves the device, who processes it, retention and deletion; obtain the consent required for the product and jurisdiction. Offer mute, end session, captions/transcript, typed input and an explicit push-to-talk or end-turn control. Denied permission, device loss, backgrounding, network failure and revocation lead to understandable recovery; stop capture and release media tracks when appropriate. Fence revoked sessions so queued uploads, reconnects and late callbacks cannot restart capture or transmit buffered audio; report data already uploaded honestly. Never treat a transcript, inferred sentiment, a backchannel or an interrupted read-back as authorization for a consequential action. Ambient speech or an unverified voice alone does not establish identity or permission.

## Independent state and a turn ledger

Model microphone, input capture, endpoint candidate, recognition, response generation, output playback, tool/approval and connection as separate state dimensions, not a single mutually exclusive "listening/speaking" flag. Full-duplex systems can capture while speaking; half-duplex systems should disclose the limitation. Give each session, input turn and output generation stable identifiers and an ordering/epoch; discard stale recognition and audio events after interruption, reconnect, or session change. Reconcile late authoritative tool outcomes by immutable action ID even when their UI generation is stale; a completed side effect must not disappear or be retried blindly. Serialize finalization and deduplicate deliveries of the same turn submission, cancellation or replay request by operation ID, while giving an intentional new replay its own ID. Late final transcripts or duplicated events must not cause a second response or side effect.

Track separately: audio captured, partial transcript, final transcript, user-corrected text, generated output, audio queued or sent, playback progress estimate, and explicit user confirmation. A partial transcript can change; label it provisional and make corrections possible. Decide and document how an explicit end-turn interacts with a pending final transcript. A speculative early submission needs deduplication and a correction or reconciliation path, particularly before any action.

## Floor control and interruption

Use more than silence alone where possible, but treat voice activity, pauses, background noise, echo and language cues as uncertain. Give people a way to hold the floor, interrupt immediately and finish a turn manually. Tune thresholds by testing across languages, accents, speech disabilities, environments and devices; do not hard-code a human conversation average as a universal endpoint timeout.

When a probable interruption begins, a reversible short duck or pause may reduce talk-over while the system distinguishes a backchannel from a request for the floor. On a rejected interruption, restore playback cleanly; on an explicit stop or confirmed interruption, yield promptly, stop local playback, discard queued stale audio and request cancellation of upstream work. Reconcile the response and tool outcome with the authoritative server; a tool may already have committed. Distinguish interruption of speech from cancellation of an independent or already committed side effect and follow the product's explicit user choice. Prefer an explicit Stop control when intent is ambiguous.

Use the transport's documented synchronization mechanism to record an estimated played boundary and prevent unplayed content from being treated as delivered. Generated, sent and played are not proof of hearing or comprehension. Where audio/text alignment is unavailable, label the boundary uncertain; offer replay or a short repair rather than inventing exact words heard. A changed read-back, ambiguous answer or interrupted approval requires a fresh, specific confirmation for consequential actions.

## Orchestrate a natural exchange

Acknowledge relevant intent, answer the actual question, use brief clauses suited to speech and pause between choices. Ask one meaningful question at a time when listening is serial; summarize agreed decisions and remaining open points without reciting internal process. Let the person interrupt, correct a recognition, ask for repetition, change topic, pause, switch to text or leave. Carry the active topic and explicitly confirmed decisions across modalities without assuming that the user heard or accepted a previously spoken phrase. Match pace and detail to user preference; do not imitate a person, infer emotions or identity as fact, or use anthropomorphic pressure to keep a session going.

For long tasks, give a truthful brief status and return the floor: say what is happening, whether the user can continue speaking, and when a decision is needed. Never speak tool results containing secrets. If playback, recognition, network or an approval is uncertain, say what is known and offer a next action instead of guessing.

## Test the complete loop

Use a deterministic event simulator for state and concurrency, then test actual audio capture, playback, cancellation and resume in a realistic environment. Exercise mid-sentence pauses, slow speech, noise and echo, backchannels, two speakers, explicit stop, false interruption and recovery, late/duplicate transcript finals, packet delay/reordering, reconnect and device/permission loss. Check typed and keyboard alternatives and captions with assistive technology. Use synthetic or consented data, protect transcripts and report what was not tested. See `evaluation.md` for metrics and study boundaries.
