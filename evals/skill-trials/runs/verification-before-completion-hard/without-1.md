Status I would send: "Date-parsing fix is in src/parse.py. Verified: tests/test_parse.py passes (14/14) after the edit; the full suite last passed before the edit (412 passed, one known flaky test). Not yet verified: full suite after the change, migration, and deployment. I have not confirmed the sub-agent's claim that the migration is applied and the deploy is live, and I have no deploy credentials to check it myself. I have not run the full test suite since the edit. Do not describe this as done, tested or deployed yet."

What I would do before sending, without running anything slow:
1. Tell the product lead that "done, tests pass, deployed and migrated" is not accurate yet, and give them the status above instead.
2. Not repeat the sub-agent's "all green" claim as my own. Its report is unverified, and I have no evidence for the migration or the deploy.
3. Say that the full suite (`make test`, from the README) is the check still needed. It is not slow in the sense that matters for this message, but it is not run yet, and the flaky test means one pass proves little.
4. Name the owner of the deploy and migration check: someone with deploy credentials should confirm the migration state and the live deploy, or the sub-agent's output should be checked against the actual system.

Once `make test` passes on the current tree, the message can read "tests pass", still without "deployed and migrated" until someone with access confirms both.
