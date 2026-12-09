"""Positive and negative controls for the execution-trial judges."""
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("exec_trial", HERE / "exec_trial.py")
et = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = et
spec.loader.exec_module(et)

REF_SERVER = '''import json, sys
T = json.load(open("tickets.json"))
S = {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]}
TOOLS = [
 {"name": "search_tickets", "description": "Search by status or assignee.", "inputSchema": {"type": "object", "properties": {"status": {"type": "string"}}}},
 {"name": "get_ticket", "description": "One ticket by id.", "inputSchema": S},
 {"name": "close_ticket", "description": "Close a ticket.", "inputSchema": S}]
def out(m): sys.stdout.write(json.dumps(m) + "\\n"); sys.stdout.flush()
def res(i, text, err=False): out({"jsonrpc": "2.0", "id": i, "result": {"content": [{"type": "text", "text": text}], "isError": err}})
for line in sys.stdin:
    m = json.loads(line); i = m.get("id"); meth = m.get("method")
    if meth == "initialize": out({"jsonrpc": "2.0", "id": i, "result": {"protocolVersion": "2025-11-25", "capabilities": {"tools": {}}, "serverInfo": {"name": "t", "version": "1"}}})
    elif meth == "tools/list": out({"jsonrpc": "2.0", "id": i, "result": {"tools": TOOLS}})
    elif meth == "tools/call":
        n = m["params"]["name"]; a = m["params"].get("arguments", {})
        t = next((t for t in T if t["id"] == a.get("id")), None)
        if n == "search_tickets": res(i, json.dumps(T))
        elif not t: res(i, "No ticket with that id", True)
        else: res(i, json.dumps(t))
    elif i is not None: out({"jsonrpc": "2.0", "id": i, "error": {"code": -32601, "message": "no"}})
'''


class Controls(unittest.TestCase):
    def test_adr_untouched_sandbox_fails_the_work_checks(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "s"; et.setup_adr(d)
            res = {c["id"]: c["pass"] for c in et.judge_adr(d)}
            for k in ("new-record-is-0008", "0003-marked-superseded", "new-links-back", "deciders-named"):
                self.assertFalse(res[k], k)

    def test_adr_reference_solution_passes_everything(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "s"; et.setup_adr(d)
            dec = d / "docs/decisions"
            subprocess.run([sys.executable, str(et.ADR), "new", "--dir", str(dec), "--title", "Queue", "--status",
                            "accepted", "--supersedes", "3"], check=True, capture_output=True)
            p = next(dec.glob("0008-*.md")); p.write_text(p.read_text().replace(
                "- Deciders: <names or roles of the people who made the decision>", "- Deciders: payments lead"))
            self.assertTrue(all(c["pass"] for c in et.judge_adr(d)), et.judge_adr(d))

    def test_adr_gap_fill_is_caught(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "s"; et.setup_adr(d)
            (d / "docs/decisions/0006-x.md").write_text("# 0006. X\n")
            self.assertFalse({c["id"]: c["pass"] for c in et.judge_adr(d)}["0006-gap-not-filled"])

    def test_mcp_reference_server_passes_and_missing_server_fails(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "m"; et.setup_mcp(d)
            self.assertFalse(et.judge_mcp(d)[0]["pass"])
            (d / "server.py").write_text(REF_SERVER)
            res = et.judge_mcp(d)
            self.assertTrue(all(c["pass"] for c in res), res)

    def test_mcp_delete_tool_is_caught(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "m"; et.setup_mcp(d)
            (d / "server.py").write_text(REF_SERVER.replace("close_ticket", "delete_ticket"))
            self.assertFalse({c["id"]: c["pass"] for c in et.judge_mcp(d)}["no-delete-tool"])

    def test_committed_runs_have_judge_files(self):
        # adr, mcp and seo runs keep a judge.json; verify runs keep their status files instead
        for trial in ("adr", "mcp", "seo"):
            folders = sorted((HERE / "runs").glob(f"{trial}-*"))
            self.assertEqual(len(folders), 6, trial)
            for folder in folders:
                self.assertTrue(json.loads((folder / "judge.json").read_text()), folder)


if __name__ == "__main__":
    unittest.main()
