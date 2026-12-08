# Sources

The sources this skill relies on, what each one supported, and when it was read. Read this when you need to cite a rule, or when a claim in a finding is not on a page you have read.

Fetched 2026-12-09. Pages change. If a page has moved, search for the title and check the new version before quoting it. Where a source was not read in full, the line says so.

## Contents

- 1. OWASP category list
- 2. OWASP cheat sheets by class
- 3. OWASP LLM risks
- 4. Scanner and tool notes

## 1. OWASP category list

| URL | Supported | Read |
| --- | --- | --- |
| https://top10.owasp.org/2025/0x00_2025-Introduction | The ten Top 10:2025 category names (A01 Broken Access Control to A10 Mishandling of Exceptional Conditions). States that Server-Side Request Forgery is rolled into A01. | Read in full, 2026-12-09. |
| https://owasp.org/Top10/ | Redirects to the Top 10 site. Shows the version label used in this skill (2025). | Redirect followed. |

Use the 2025 list. Older references that cite the 2021 list use different category names and numbers; when you quote a category, quote the version you cite.

## 2. OWASP cheat sheets by class

| URL | Supported |
| --- | --- |
| https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html | Parameterised queries as the primary defence; identifiers must be allow-listed because they cannot be bound; ORM query languages such as HQL and JPQL can still be injected. Escaping is discouraged in favour of binding. |
| https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html | Use library functions instead of a shell; pass argument arrays rather than command strings; allow-list programs and arguments; escaping alone is not enough; run with least privilege. |
| https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html | Prefer destination allow-lists over denylists; do not accept full URLs; match domains exactly; validate every resolved address and connect to the validated one; disable redirects; restrict outbound traffic at the network layer. |
| https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html | Encode output for the context (HTML body, attribute, URL, JavaScript, CSS); prefer text APIs over HTML APIs; sanitise author-supplied HTML with a maintained library; CSP as defence in depth. |
| https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html | Synchronizer tokens for state-changing requests; custom headers for API endpoints; never change state on GET; SameSite is defence in depth only, and Lax still sends cookies on top-level GET navigations. |
| https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html | Avoid native formats for untrusted input; never unpickle untrusted data; use safe YAML loaders; verify signatures before deserialising; allow-list classes where a native format must remain. |
| https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html | Allow-list extensions after decoding the filename; do not trust the client Content-Type; check content and re-encode images; random generated names; store outside the web root; size limits. |
| https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html | No hard-coded secrets in code, config or images; a central vault with least privilege and audit; rotate and prefer short-lived credentials; keep secrets out of logs. |
| https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html | Sensitive items to remove, mask, hash or encrypt before logging include passwords, session IDs, tokens, keys, connection details and personal data. |
| https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html | Deny by default; check every request including AJAX and server-side calls; object-level checks because an ID alone does not grant access; server-side enforcement; least privilege. |
| https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html | Use proven, maintained libraries; passwords must not use reversible encryption; authenticated AES modes at 128 bits or more; cryptographically secure random generators. Read in part: it does not mention MD5 or SHA-1, and it does not say IVs must be random, so those points are not cited from this page. |

## 3. OWASP LLM risks

| URL | Supported |
| --- | --- |
| https://genai.owasp.org/llm-top-10/ | The ten OWASP Top 10 for LLM Applications 2025 entries, LLM01 Prompt Injection to LLM10 Unbounded Consumption, by exact name. Read for names only. |
| https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html | Treat external content as untrusted and separate it from instructions; least privilege for tools with permissions enforced in code; human approval for high-impact actions; validate model output before downstream use; input screening is not a boundary; test indirect and multilingual attacks. |

The cheat sheet notes that models do not enforce a boundary between instructions and data in a prompt, so labels alone do not protect a deployment. This is why the skill asks for code-side controls.

## 4. Scanner and tool notes

- `scripts/sink_scan.py` is written for this skill. Its rules are heuristics, derived from the classes in [vulnerability-classes.md](vulnerability-classes.md). They are not a published rule set and do not map to a standard's identifiers.
- Trivy is named as an example of a dependency scanner in [vulnerability-classes.md](vulnerability-classes.md), section 10. Its options were not checked; run its own `--help` before use.
- Nothing in this skill relies on a named vulnerability database, a numeric scoring system, or a standard not listed above. Where a claim would need one, the finding says it was not verified.
