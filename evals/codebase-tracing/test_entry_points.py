"""Tests for skills/codebase-tracing/scripts/entry_points.py.

Run from the repository root:
    python3 -m unittest discover -s evals/codebase-tracing -t evals/codebase-tracing
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "codebase-tracing" / "scripts" / "entry_points.py"

spec = importlib.util.spec_from_file_location("entry_points", SCRIPT)
entry_points = importlib.util.module_from_spec(spec)
sys.modules["entry_points"] = entry_points
assert spec.loader is not None
spec.loader.exec_module(entry_points)


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self, rel: str, content: str | bytes) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(textwrap.dedent(content), encoding="utf-8")

    def hits(self, **kwargs) -> list[dict]:
        return entry_points.scan(self.root, **kwargs)

    def found(self, category: str, **kwargs) -> list[tuple[str, int]]:
        return [(h["path"], h["line"]) for h in self.hits(**kwargs) if h["category"] == category]


class Python(Base):
    def test_dunder_main(self) -> None:
        self.write("tool.py", "def run():\n    pass\n\nif __name__ == '__main__':\n    run()\n")
        self.assertEqual(self.found("main"), [("tool.py", 4)])

    def test_main_module_file(self) -> None:
        self.write("pkg/__main__.py", "from pkg.cli import run\nrun()\n")
        self.assertIn(("pkg/__main__.py", 1), self.found("main"))

    def test_route_decorators(self) -> None:
        self.write("api/orders.py", """\
            @router.post("/orders")
            def create():
                pass

            @app.route("/health")
            def health():
                pass
            """)
        self.assertEqual(self.found("route"), [("api/orders.py", 1), ("api/orders.py", 5)])

    def test_url_table(self) -> None:
        self.write("shop/urls.py", "urlpatterns = [\n    path('orders/', views.orders),\n]\n")
        self.assertEqual(self.found("route"), [("shop/urls.py", 2)])

    def test_cli_parser_and_command_decorator(self) -> None:
        self.write("cli.py", """\
            import argparse
            p = argparse.ArgumentParser()

            @app.command()
            def sync():
                pass
            """)
        self.assertEqual(self.found("cli"), [("cli.py", 2), ("cli.py", 4)])

    def test_task_decorator_and_serverless_handler(self) -> None:
        self.write("jobs.py", "@shared_task\ndef send():\n    pass\n\ndef lambda_handler(event, context):\n    pass\n")
        self.assertEqual(self.found("handler"), [("jobs.py", 1), ("jobs.py", 5)])

    def test_dynamic_dispatch(self) -> None:
        self.write("dispatch.py", """\
            import importlib
            mod = importlib.import_module(name)
            fn = getattr(mod, handler_name)
            same = getattr(mod, "fixed")
            """)
        self.assertEqual(self.found("dynamic"), [("dispatch.py", 2), ("dispatch.py", 3)])

    def test_commented_route_ignored(self) -> None:
        self.write("old.py", "# @router.get('/old')\n# if __name__ == '__main__':\n")
        self.assertEqual(self.hits(), [])


class JavaScript(Base):
    def test_router_calls(self) -> None:
        self.write("src/server.ts", "app.get('/orders', list)\nrouter.post(\"/orders\", create)\nmap.get(key)\n")
        self.assertEqual(self.found("route"), [("src/server.ts", 1), ("src/server.ts", 2)])

    def test_controller_decorators(self) -> None:
        self.write("src/orders.controller.ts", "@Controller('orders')\nexport class C {\n  @Get(':id')\n  one() {}\n}\n")
        self.assertEqual(self.found("route"), [("src/orders.controller.ts", 1), ("src/orders.controller.ts", 3)])

    def test_file_based_routes(self) -> None:
        self.write("web/app/orders/page.tsx", "export default function Page() {}\n")
        self.write("web/app/api/orders/route.ts", "export async function POST() {}\n")
        self.write("web/pages/api/legacy.js", "export default function h() {}\n")
        self.write("web/app/orders/helpers.ts", "export const x = 1\n")
        paths = [p for p, _ in self.found("route")]
        self.assertEqual(paths, ["web/app/api/orders/route.ts", "web/app/orders/page.tsx", "web/pages/api/legacy.js"])

    def test_serverless_and_queue_handlers(self) -> None:
        self.write("fn.js", "exports.handler = async (event) => {}\nqueue.process('email', send)\nbus.subscribe(onEvent)\n")
        self.assertEqual(self.found("handler"), [("fn.js", 1), ("fn.js", 2), ("fn.js", 3)])

    def test_stream_data_listener_is_not_a_handler(self) -> None:
        self.write("run.mjs", "child.stdout.on('data', chunk => {})\n")
        self.assertEqual(self.found("handler"), [])

    def test_dynamic_import_with_variable(self) -> None:
        self.write("load.js", "const m = await import(modulePath)\nconst fixed = await import('./x.js')\nrequire(name)\n")
        self.assertEqual(self.found("dynamic"), [("load.js", 1), ("load.js", 3)])

    def test_package_json(self) -> None:
        self.write("package.json", json.dumps({
            "name": "svc",
            "main": "dist/index.js",
            "bin": {"svc": "bin/svc.js"},
            "scripts": {"start": "node dist/index.js", "lint": "eslint ."},
        }, indent=2))
        categories = sorted(h["category"] for h in self.hits())
        self.assertEqual(categories, ["cli", "deploy", "main"])

    def test_malformed_package_json_is_skipped(self) -> None:
        self.write("package.json", "{ not json")
        self.assertEqual(self.hits(), [])


class OtherLanguages(Base):
    def test_go(self) -> None:
        self.write("cmd/api/main.go", 'package main\n\nfunc main() {\n\thttp.HandleFunc("/orders", h)\n\tflag.Parse()\n}\n')
        hits = {(h["category"], h["line"]) for h in self.hits()}
        self.assertEqual(hits, {("main", 3), ("route", 4), ("cli", 5)})

    def test_go_generated_header(self) -> None:
        self.write("pb/orders.pb.go", "// Code generated by a compiler. DO NOT EDIT.\npackage pb\n")
        self.assertEqual(self.found("generated"), [("pb/orders.pb.go", 1)])

    def test_rust(self) -> None:
        self.write("src/main.rs", "#[derive(Parser)]\nstruct Args {}\n\n#[get(\"/orders\")]\nasync fn list() {}\n\nfn main() {}\n")
        hits = {(h["category"], h["line"]) for h in self.hits()}
        self.assertEqual(hits, {("cli", 1), ("route", 4), ("main", 7)})

    def test_java_annotations(self) -> None:
        self.write("src/Orders.java", """\
            public class Orders {
              @PostMapping("/orders")
              public void create() {}
              @SomeQueueListener(topics = "orders")
              public void on(String m) {}
              @Scheduled(cron = "0 0 * * *")
              public void nightly() {}
              Object o = Class.forName(name);
              public static void main(String[] args) {}
            }
            """)
        hits = {(h["category"], h["line"]) for h in self.hits()}
        self.assertEqual(hits, {("route", 2), ("handler", 4), ("scheduled", 6), ("dynamic", 8), ("main", 9)})

    def test_csharp(self) -> None:
        self.write("Api/Program.cs", "app.MapGet(\"/orders\", () => 1);\nstatic async Task Main(string[] args) {}\n")
        hits = {(h["category"], h["line"]) for h in self.hits()}
        self.assertEqual(hits, {("route", 1), ("main", 2)})

    def test_ruby_routes_and_jobs(self) -> None:
        self.write("config/routes.rb", "Rails.application.routes.draw do\n  resources :orders\n  get '/health', to: 'h#show'\nend\n")
        self.write("app/jobs/refund_job.rb", "class RefundJob\n  def perform(id)\n  end\nend\n")
        self.assertEqual(self.found("route"), [("config/routes.rb", 2), ("config/routes.rb", 3)])
        self.assertEqual(self.found("handler"), [("app/jobs/refund_job.rb", 2)])

    def test_php_routes(self) -> None:
        self.write("routes/web.php", "<?php\nRoute::get('/orders', [OrderController::class, 'index']);\n")
        self.assertEqual(self.found("route"), [("routes/web.php", 2)])


class Config(Base):
    def test_dockerfile_and_procfile(self) -> None:
        self.write("Dockerfile", "FROM base\nRUN make\nCMD [\"python\", \"-m\", \"app\"]\n")
        self.write("Procfile", "web: gunicorn app:wsgi\nworker: python -m worker\n")
        self.assertEqual(self.found("deploy"), [("Dockerfile", 3), ("Procfile", 1), ("Procfile", 2)])

    def test_yaml_cron(self) -> None:
        self.write(".ci/nightly.yml", "on:\n  schedule:\n    - cron: '0 3 * * *'\n")
        self.write("k8s/job.yaml", "kind: CronJob\nspec:\n  schedule: \"*/15 * * * *\"\n")
        self.assertEqual(self.found("scheduled"), [(".ci/nightly.yml", 3), ("k8s/job.yaml", 3)])

    def test_crontab(self) -> None:
        self.write("deploy/crontab", "# m h dom mon dow\n30 2 * * * /app/bin/report\n" + "@daily /app/bin/clean\n")
        self.assertEqual(self.found("scheduled"), [("deploy/crontab", 2), ("deploy/crontab", 3)])

    def test_pyproject_scripts(self) -> None:
        self.write("pyproject.toml", "[project]\nname = 'x'\n\n[project.scripts]\nsvc = 'svc.cli:main'\n\n[tool.other]\nk = 'v'\n")
        self.assertEqual(self.found("cli"), [("pyproject.toml", 5)])

    def test_generated_marker_in_header_only(self) -> None:
        self.write("models.py", "# @generated by a schema tool\nclass Order: pass\n")
        self.write("late.py", "\n\n\n\n\n\n# do not edit\n")
        self.assertEqual(self.found("generated"), [("models.py", 1)])


class Walking(Base):
    def test_tests_skipped_by_default(self) -> None:
        self.write("tests/test_api.py", "if __name__ == '__main__':\n    pass\n")
        self.write("api_test.go", "package x\nfunc main() {}\n")
        self.write("src/a.spec.ts", "app.get('/x', h)\n")
        self.assertEqual(self.hits(), [])
        self.assertEqual(len(self.hits(include_tests=True)), 3)

    def test_vendor_and_node_modules_skipped(self) -> None:
        self.write("node_modules/lib/index.js", "app.get('/x', h)\n")
        self.write("vendor/lib/main.go", "func main() {}\n")
        self.write(".venv/lib/x.py", "if __name__ == '__main__':\n    pass\n")
        self.assertEqual(self.hits(), [])

    def test_exclude_glob(self) -> None:
        self.write("scripts/one.py", "if __name__ == '__main__':\n    pass\n")
        self.write("app/two.py", "if __name__ == '__main__':\n    pass\n")
        self.assertEqual(self.found("main", exclude=["scripts"]), [("app/two.py", 1)])

    def test_binary_and_large_files_skipped(self) -> None:
        self.write("blob.py", b"\x00\x01if __name__ == '__main__':\n")
        self.write("huge.py", "x = 1\n" * 100000 + "if __name__ == '__main__':\n    pass\n")
        self.assertEqual(self.hits(), [])

    def test_category_filter(self) -> None:
        self.write("a.py", """\
            if __name__ == '__main__':
                pass
            @app.get('/x')
            def x(): pass
            """)
        self.assertEqual([h["category"] for h in self.hits(categories=["route"])], ["route"])

    def test_max_files_stops_scan(self) -> None:
        for i in range(5):
            self.write(f"m{i}.py", "if __name__ == '__main__':\n    pass\n")
        self.assertEqual(len(self.hits(max_files=2)), 2)

    def test_results_sorted_by_category_then_path(self) -> None:
        self.write("b.py", "@app.get('/b')\ndef b(): pass\n")
        self.write("a.py", "if __name__ == '__main__':\n    pass\n")
        self.assertEqual([h["category"] for h in self.hits()], ["main", "route"])


class Cli(Base):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def test_exit_zero_and_text_output(self) -> None:
        self.write("svc.py", "if __name__ == '__main__':\n    pass\n")
        result = self.run_cli(str(self.root))
        self.assertEqual(result.returncode, 0)
        self.assertIn("svc.py:1", result.stdout)

    def test_exit_one_when_only_dynamic_found(self) -> None:
        self.write("d.py", "import importlib\nm = importlib.import_module(n)\n")
        result = self.run_cli(str(self.root))
        self.assertEqual(result.returncode, 1)
        self.assertIn("no entry points found", result.stdout)

    def test_json(self) -> None:
        self.write("svc.py", "if __name__ == '__main__':\n    pass\n")
        payload = json.loads(self.run_cli(str(self.root), "--json").stdout)
        self.assertEqual(payload["counts"]["main"], 1)
        self.assertEqual(payload["hits"][0]["path"], "svc.py")

    def test_limit_truncates_text(self) -> None:
        for i in range(4):
            self.write(f"m{i}.py", "if __name__ == '__main__':\n    pass\n")
        result = self.run_cli(str(self.root), "--limit", "2")
        self.assertIn("2 more", result.stdout)

    def test_missing_root_is_usage_error(self) -> None:
        self.assertEqual(self.run_cli(str(self.root / "nowhere")).returncode, 2)

    def test_bad_category_is_usage_error(self) -> None:
        self.assertEqual(self.run_cli(str(self.root), "--category", "nope").returncode, 2)

    def test_negative_limit_is_usage_error(self) -> None:
        self.assertEqual(self.run_cli(str(self.root), "--limit", "-1").returncode, 2)

    def test_help(self) -> None:
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)


if __name__ == "__main__":
    unittest.main()
