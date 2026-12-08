import test from "node:test";
import assert from "node:assert/strict";
import { parseRobots, isAllowed, robotsUrlFor, checkRobots } from "../../skills/advanced-browser/bridge/robots.mjs";
import { encodeFrame, FrameDecoder, LineDecoder, MAX_TO_BROWSER } from "../../skills/advanced-browser/bridge/framing.mjs";

const TXT = `
User-agent: *
Disallow: /private/
Allow: /private/public.html
Disallow: /*.json$

User-agent: advanced-browser
Disallow: /blocked
`;

test("most specific group applies and * is the fallback", () => {
  assert.equal(isAllowed(TXT, "advanced-browser/1.0", "/blocked/x").allowed, false);
  assert.equal(isAllowed(TXT, "advanced-browser/1.0", "/private/a").allowed, true); // its own group has no rule for it
  assert.equal(isAllowed(TXT, "other-bot", "/private/a").allowed, false);
});

test("longest match wins and Allow wins a tie", () => {
  assert.equal(isAllowed(TXT, "other-bot", "/private/public.html").allowed, true);
  assert.equal(isAllowed("User-agent: *\nDisallow: /a\nAllow: /a", "x", "/a").allowed, true);
});

test("wildcards and end anchors are honoured", () => {
  assert.equal(isAllowed(TXT, "other-bot", "/data/list.json").allowed, false);
  assert.equal(isAllowed(TXT, "other-bot", "/data/list.json?x=1").allowed, true);
  assert.equal(isAllowed(TXT, "other-bot", "/index.html").allowed, true);
});

test("an empty Disallow and a missing file allow everything", () => {
  assert.equal(isAllowed("User-agent: *\nDisallow:", "x", "/anything").allowed, true);
  assert.equal(isAllowed("", "x", "/anything").allowed, true);
  assert.deepEqual(parseRobots("# just a comment"), []);
});

test("private and local hosts, credentials and odd schemes are never fetched", () => {
  for (const url of ["http://localhost/a", "http://127.0.0.1/a", "http://10.0.0.5/", "http://192.168.1.2/", "http://169.254.169.254/latest", "http://printer.local/", "http://[::1]/", "ftp://a.example/", "https://u:p@example.com/", "nope"]) {
    assert.equal(robotsUrlFor(url).ok, false, url);
  }
  assert.deepEqual(robotsUrlFor("https://a.example/x?y=1"), { ok: true, robots: "https://a.example/robots.txt", path: "/x?y=1" });
});

const fake = (status, body = "") => async () => ({ status, text: async () => body });

test("a fetch result maps to a verdict the caller can honour", async () => {
  assert.equal((await checkRobots("https://a.example/blocked", { userAgent: "advanced-browser", fetchImpl: fake(200, TXT) })).allowed, false);
  assert.equal((await checkRobots("https://a.example/ok", { userAgent: "advanced-browser", fetchImpl: fake(200, TXT) })).allowed, true);
  assert.equal((await checkRobots("https://a.example/x", { fetchImpl: fake(404) })).allowed, true);
  assert.equal((await checkRobots("https://a.example/x", { fetchImpl: fake(503) })).allowed, false);
  assert.equal((await checkRobots("https://a.example/x", { fetchImpl: fake(302) })).allowed, false);
  assert.equal((await checkRobots("https://a.example/x", { fetchImpl: async () => { throw new Error("boom"); } })).allowed, false);
  assert.equal((await checkRobots("http://localhost/x")).checked, false);
});

test("native messaging frames round-trip, including split chunks", () => {
  const frame = encodeFrame({ a: "héllo", n: [1, 2] });
  const dec = new FrameDecoder();
  assert.deepEqual(dec.push(frame.subarray(0, 3)), []);
  assert.deepEqual(dec.push(frame.subarray(3, 9)), []);
  assert.deepEqual(dec.push(frame.subarray(9)), [{ a: "héllo", n: [1, 2] }]);
  assert.deepEqual(new FrameDecoder().push(Buffer.concat([encodeFrame({ x: 1 }), encodeFrame({ y: 2 })])), [{ x: 1 }, { y: 2 }]);
});

test("oversize and malformed frames are refused", () => {
  assert.throws(() => encodeFrame({ a: "x".repeat(MAX_TO_BROWSER) }), /1 MiB/);
  const header = Buffer.alloc(4); header.writeUInt32LE(1000, 0);
  assert.throws(() => new FrameDecoder(100).push(header), /exceeds/);
  const bad = Buffer.concat([Buffer.from([3, 0, 0, 0]), Buffer.from("{x}")]);
  assert.throws(() => new FrameDecoder().push(bad), /valid JSON/);
});

test("line decoding handles partial lines and rejects junk", () => {
  const dec = new LineDecoder();
  assert.deepEqual(dec.push(Buffer.from('{"a":1}\n{"b"')), [{ a: 1 }]);
  assert.deepEqual(dec.push(Buffer.from(":2}\n\n")), [{ b: 2 }]);
  assert.throws(() => new LineDecoder().push(Buffer.from("not json\n")), /valid JSON/);
});
