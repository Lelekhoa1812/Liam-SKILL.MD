// Detects pages that need a person: bot challenges, sign-in, one-time codes and payment forms.
//
// Motivation vs Logic: the agent must never try to get past a challenge or type a credential.
// Spotting these pages lets the tools stop and hand control to the human with a clear reason,
// instead of the agent looping on a wall it should not climb.

const CHALLENGE_FRAME = [
  /google\.com\/recaptcha/i, /recaptcha\.net/i, /hcaptcha\.com/i, /challenges\.cloudflare\.com/i,
  /arkoselabs\.com/i, /funcaptcha/i, /geetest\.com/i,
];
const TITLE_RULES = [
  { kind: "bot_check", re: /^(just a moment|attention required|access denied|verifying you are human|one more step)/i },
  { kind: "captcha", re: /captcha/i },
];
const TEXT_RULES = [
  { kind: "captcha", re: /(select all (images|squares)|i['’]m not a robot|verify you are (a )?human|complete the (security )?challenge)/i },
  { kind: "bot_check", re: /(unusual traffic|automated queries|checking your browser before accessing|enable javascript and cookies to continue)/i },
  { kind: "two_factor", re: /(enter (the )?(6|six)[- ]digit|verification code|one[- ]time (code|password)|authenticator app|two[- ]factor)/i },
  { kind: "payment", re: /(card number|cvv|cvc|security code|expiry date|billing address)/i },
];

const HINT = {
  captcha: "A CAPTCHA is showing. Ask the person to solve it in their own browser, then continue.",
  bot_check: "The site is checking whether a person is present. Ask the person to complete it, or use the site's official API instead.",
  login: "A sign-in form is showing. Ask the person to sign in themselves; never type their password.",
  two_factor: "A verification code is requested. Ask the person to enter it.",
  payment: "Payment details are requested. Ask the person to enter them and confirm the purchase.",
};

export function detectChallenge({ url = "", title = "", text = "", frameUrls = [], hasPasswordField = false } = {}) {
  for (const frame of frameUrls) {
    if (CHALLENGE_FRAME.some((re) => re.test(frame))) return result("captcha");
  }
  for (const rule of TITLE_RULES) if (rule.re.test(title)) return result(rule.kind);
  const sample = challengeSample(text);
  for (const rule of TEXT_RULES) if (rule.re.test(sample)) return result(rule.kind);
  if (hasPasswordField) return result("login");
  void url;
  return null;
}

// Snapshot body text arrives as "- text" lines. A real challenge interstitial is a short page, while
// an article that merely mentions "I'm not a robot" or a card number is long, so body text counts
// only when there is little of it. Control names (buttons, fields, headings) always count.
const SHORT_PAGE_TEXT = 1500;
export function challengeSample(text) {
  const lines = String(text).split("\n");
  const body = lines.filter((l) => l.trimStart().startsWith("- text "));
  const bodyChars = body.reduce((n, l) => n + l.length, 0);
  const kept = bodyChars > SHORT_PAGE_TEXT ? lines.filter((l) => !l.trimStart().startsWith("- text ")) : lines;
  return kept.join("\n").slice(0, 6000);
}

function result(kind) {
  return { kind, hint: HINT[kind], handoff: true };
}
