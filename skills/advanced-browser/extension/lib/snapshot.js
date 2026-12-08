// Turns Chrome's accessibility tree into a compact text snapshot with short refs.
// Pure function over CDP Accessibility.getFullAXTree nodes, so it is testable without a browser.
//
// Motivation vs Logic: a snapshot is the agent's eyes. Keeping only interactive and labelled
// nodes keeps it cheap, and refs are scoped to one snapshot so a stale one fails loudly instead
// of clicking whatever now sits at that position. Names are JSON-encoded so page text cannot
// forge extra snapshot lines, and sensitive values are never emitted.

import { isSensitiveField } from "./policy.js";

const INTERACTIVE = new Set([
  "button", "link", "textbox", "searchbox", "combobox", "checkbox", "radio", "switch", "slider",
  "spinbutton", "menuitem", "menuitemcheckbox", "menuitemradio", "tab", "option", "listbox",
  "treeitem", "cell", "gridcell", "columnheader", "rowheader",
]);
const STRUCTURE = new Set(["heading", "main", "navigation", "banner", "contentinfo", "form", "dialog", "alertdialog", "alert", "region", "search", "table", "list", "img", "status", "complementary"]);
const SKIP = new Set(["none", "presentation", "generic", "InlineTextBox", "LineBreak", "StaticText", "paragraph", "RootWebArea"]);

const MAX_NAME = 200;
const MAX_VALUE = 120;

function prop(node, name) {
  const found = (node.properties || []).find((p) => p.name === name);
  return found ? found.value && found.value.value : undefined;
}

// Page-derived text is flattened to one line. Control, bidirectional-override and zero-width
// characters are removed so text cannot be reordered or hidden, and square brackets become round
// ones so a name cannot imitate a "[ref=eN]" marker.
const STRIP = /[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2060-\u2064\u2066-\u2069\ufeff]+/g;

function clean(text, limit) {
  const flat = String(text ?? "").replace(STRIP, " ").replace(/\[/g, "(").replace(/\]/g, ")").replace(/\s+/g, " ").trim();
  return flat.length > limit ? `${flat.slice(0, limit)}…` : flat;
}

// domAttrs maps backendDOMNodeId -> { type, autocomplete }. The service worker fills it from the DOM
// for text-like fields, because the accessibility tree alone is not a reliable source for
// type="password" (UNVERIFIED), so a password field is recognised by its real attribute.
export function renderSnapshot(axNodes, { maxNodes = 400, prefix = "e", domAttrs = {} } = {}) {
  const byId = new Map();
  for (const node of axNodes) byId.set(node.nodeId, node);
  const roots = axNodes.filter((n) => !n.parentId || !byId.has(n.parentId));
  const lines = [];
  const refs = {};
  let counter = 0;
  let truncated = false;

  const visit = (node, depth) => {
    if (truncated) return;
    const role = node.role && node.role.value;
    const name = clean(node.name && node.name.value, MAX_NAME);
    const keep = !node.ignored && role && !SKIP.has(role) && (INTERACTIVE.has(role) || (STRUCTURE.has(role) && (name || role === "main" || role === "navigation" || role === "form" || role === "dialog")));
    let childDepth = depth;
    if (keep) {
      if (counter >= maxNodes) { truncated = true; return; }
      counter += 1;
      const ref = `${prefix}${counter}`;
      const dom = domAttrs[node.backendDOMNodeId] || {};
      const sensitive = isSensitiveField({ role, type: dom.type, name, autocomplete: dom.autocomplete }) || prop(node, "protected") === true;
      let line = `${"  ".repeat(depth)}- ${role}`;
      if (name) line += ` ${JSON.stringify(name)}`;
      line += ` [ref=${ref}]`;
      const level = prop(node, "level");
      if (level) line += ` level=${level}`;
      for (const flag of ["checked", "disabled", "expanded", "selected", "required", "invalid"]) {
        const v = prop(node, flag);
        if (v === true || v === "true" || v === "mixed") line += ` ${flag}`;
      }
      if (node.value && node.value.value !== undefined && node.value.value !== "") {
        line += sensitive ? ` value=<redacted>` : ` value=${JSON.stringify(clean(node.value.value, MAX_VALUE))}`;
      }
      if (sensitive) line += " sensitive";
      lines.push(line);
      refs[ref] = { backendNodeId: node.backendDOMNodeId, role, name, sensitive };
      childDepth = depth + 1;
    }
    for (const childId of node.childIds || []) {
      const child = byId.get(childId);
      if (child) visit(child, childDepth);
    }
  };

  for (const root of roots) visit(root, 0);
  if (truncated) lines.push(`- (snapshot truncated at ${maxNodes} nodes; scope it with a selector or use browser_find)`);
  return { text: lines.join("\n"), refs, count: counter, truncated };
}

// Re-check a ref right before acting on it. Role and name must still match.
export function refStillMatches(expected, actual) {
  if (!expected || !actual) return false;
  return expected.role === actual.role && clean(expected.name, MAX_NAME) === clean(actual.name, MAX_NAME);
}
