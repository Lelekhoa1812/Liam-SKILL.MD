# Sources

Read this to see which standard backs a rule. Rules not listed here are the skill's own practice.

| Source | Backs |
| --- | --- |
| [NIST SP 800-40 Rev. 4, Guide to Enterprise Patch Management Planning](https://csrc.nist.gov/pubs/sp/800/40/r4/final) | Treating remediation as a planned, prioritised process with risk acceptance as an explicit, owned decision. |
| [NIST SP 800-61 Rev. 3, Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final) | Handing an actively exploited finding to incident response before a routine fix. |
| [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | Ranking flaws known to be exploited in the wild above their score. |
| [FIRST: Common Vulnerability Scoring System v4.0](https://www.first.org/cvss/v4-0/) and [Exploit Prediction Scoring System](https://www.first.org/epss/) | Base scores describe the class; environmental metrics and exploit probability adjust for the instance. |
| [MITRE CWE](https://cwe.mitre.org/) | Class identifiers in the ledger (for example CWE-89, CWE-639, CWE-798). |
| [OWASP Vulnerability Management Guide](https://owasp.org/www-project-vulnerability-management-guide/) | Triage, prioritisation, remediation deadlines and exceptions with expiry. |
| [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/) (Query Parameterization, Authorization, Cross Site Scripting Prevention, Server Side Request Forgery Prevention, Deserialization, Secrets Management) | The owning-boundary fix for each class in `fix-patterns.md`. |
| [OWASP Vulnerability Disclosure Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Vulnerability_Disclosure_Cheat_Sheet.html) | Coordinated disclosure, reporter communication and advisory contents. |
| [ISO/IEC 29147 Vulnerability disclosure](https://www.iso.org/standard/72311.html) and [ISO/IEC 30111 Vulnerability handling processes](https://www.iso.org/standard/69725.html) | Separating private handling from public disclosure for shipped products. |
| [CISA: Minimum Requirements for Vulnerability Exploitability eXchange (VEX)](https://www.cisa.gov/resources-tools/resources/minimum-requirements-vulnerability-exploitability-exchange-vex) | Recording "not affected" with a justification rather than ignoring an advisory. |
| [GitHub Docs: Removing sensitive data from a repository](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository) | History rewriting does not remove copies others hold; rotate the credential first. |
