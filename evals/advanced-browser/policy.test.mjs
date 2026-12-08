import test from "node:test";
import assert from "node:assert/strict";
import { checkAccess, originOf, confirmationReason, isSensitiveField, uploadPathAllowed, argsFingerprint, TOOL_TIER, HUMAN_ONLY } from "../../skills/advanced-browser/extension/lib/policy.js";

const grants = { "https://shop.example": "interact", "https://docs.example": "read" };

test("a granted origin allows tools up to its level", () => {
  assert.equal(checkAccess({ grants, origin: "https://shop.example", tool: "browser_click" }).allowed, true);
  assert.equal(checkAccess({ grants, origin: "https://shop.example", tool: "browser_snapshot" }).allowed, true);
});

test("an origin without a grant is refused", () => {
  const r = checkAccess({ grants, origin: "https://other.example", tool: "browser_snapshot" });
  assert.equal(r.allowed, false);
  assert.equal(r.code, "ORIGIN_NOT_GRANTED");
});

test("a grant that is too low is refused with the level needed", () => {
  const r = checkAccess({ grants, origin: "https://docs.example", tool: "browser_click" });
  assert.equal(r.code, "GRANT_TOO_LOW");
  assert.equal(r.required, "interact");
  assert.equal(checkAccess({ grants, origin: "https://shop.example", tool: "browser_evaluate" }).code, "GRANT_TOO_LOW");
});

test("tools that touch no page need no grant", () => {
  assert.equal(checkAccess({ grants: {}, origin: undefined, tool: "browser_status" }).allowed, true);
  assert.equal(checkAccess({ grants: {}, origin: undefined, tool: "browser_handoff" }).allowed, true);
});

test("human-only tools can never be called by the agent, even with a grant", () => {
  for (const tool of HUMAN_ONLY) {
    assert.equal(checkAccess({ grants, origin: "https://shop.example", tool }).code, "HUMAN_ONLY");
  }
  assert.equal(checkAccess({ grants, origin: "https://shop.example", tool: "browser_nope" }).code, "UNKNOWN_TOOL");
});

test("only plain http and https origins can be controlled", () => {
  assert.equal(originOf("https://a.example/path?q=1"), "https://a.example");
  assert.equal(originOf("file:///etc/passwd"), null);
  assert.equal(originOf("chrome://settings"), null);
  assert.equal(originOf("javascript:alert(1)"), null);
  assert.equal(originOf("https://user:pw@example.com/"), null);
  assert.equal(originOf("not a url"), null);
  assert.equal(checkAccess({ grants, origin: null, tool: "browser_snapshot" }).code, "ORIGIN_NOT_ALLOWED");
});

test("irreversible-looking clicks and every evaluate or upload need confirmation", () => {
  assert.ok(confirmationReason({ tool: "browser_click", role: "button", name: "Place order" }));
  assert.ok(confirmationReason({ tool: "browser_click", role: "button", name: "Delete account" }));
  assert.ok(confirmationReason({ tool: "browser_click", role: "link", name: "Send message" }));
  assert.ok(confirmationReason({ tool: "browser_evaluate" }));
  assert.ok(confirmationReason({ tool: "browser_upload_file" }));
  assert.ok(confirmationReason({ tool: "browser_type", role: "textbox", name: "Message", submit: true }));
  assert.equal(confirmationReason({ tool: "browser_click", role: "button", name: "Show details" }), null);
  assert.equal(confirmationReason({ tool: "browser_type", role: "textbox", name: "Search" }), null);
});

test("credential, card and code fields are sensitive", () => {
  assert.equal(isSensitiveField({ role: "textbox", type: "password", name: "x" }), true);
  assert.equal(isSensitiveField({ role: "textbox", name: "Card number" }), true);
  assert.equal(isSensitiveField({ role: "textbox", name: "Verification code" }), true);
  assert.equal(isSensitiveField({ role: "textbox", name: "x", autocomplete: "one-time-code" }), true);
  assert.equal(isSensitiveField({ role: "textbox", name: "Search products" }), false);
  assert.equal(isSensitiveField({ role: "button", name: "Password reset" }), false);
});

test("uploads must sit inside the approved folder and not look like credentials", () => {
  const dir = "/work/uploads";
  assert.equal(uploadPathAllowed("/work/uploads/report.pdf", dir).allowed, true);
  assert.equal(uploadPathAllowed("/work/uploads/../secret.txt", dir).allowed, false);
  assert.equal(uploadPathAllowed("/work/other/report.pdf", dir).allowed, false);
  assert.equal(uploadPathAllowed("/work/uploads", dir).allowed, false);
  assert.equal(uploadPathAllowed("/work/uploads/.env", dir).allowed, false);
  assert.equal(uploadPathAllowed("/work/uploads/id_rsa", dir).allowed, false);
  assert.equal(uploadPathAllowed("/work/uploads/server.pem", dir).allowed, false);
  assert.equal(uploadPathAllowed("/work/uploads/.ssh/config", dir).allowed, false);
  assert.equal(uploadPathAllowed("/work/uploads/report.pdf", "").allowed, false);
  assert.equal(uploadPathAllowed("/work/uploads-evil/report.pdf", dir).allowed, false);
  assert.equal(uploadPathAllowed("C:\\work\\uploads\\a.png", "C:\\work\\uploads").allowed, true);
});

test("an approval fingerprint changes when the action changes", () => {
  const a = argsFingerprint("browser_click", { tabId: 1, ref: "e4", snapshotId: "s1" });
  assert.equal(a, argsFingerprint("browser_click", { snapshotId: "s1", ref: "e4", tabId: 1 }));
  assert.equal(a, argsFingerprint("browser_click", { tabId: 1, ref: "e4", snapshotId: "s1", confirmId: "c_1" }));
  assert.notEqual(a, argsFingerprint("browser_click", { tabId: 1, ref: "e5", snapshotId: "s1" }));
  assert.notEqual(a, argsFingerprint("browser_type", { tabId: 1, ref: "e4", snapshotId: "s1" }));
});

test("every tool has a tier", () => {
  for (const [tool, tier] of Object.entries(TOOL_TIER)) assert.ok(tier === null || ["read", "interact", "upload", "evaluate"].includes(tier), tool);
});
