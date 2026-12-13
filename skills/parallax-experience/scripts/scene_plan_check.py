#!/usr/bin/env python3
"""Check a parallax scene plan before any page is built.

Usage:
    python3 scene_plan_check.py <plan.json> [--strict] [--json]

The plan is a short JSON file written during the brief (format in
references/scene-plan-format.md). The checker finds the mistakes that are cheap to fix on
paper and expensive after the page is built: text on a moving plane, text baked into a
generated image, layers that move in the wrong order, no static fallback, no reduced-motion
behaviour, a scroll mechanism that takes the scroll away from the user, and layer sizes
that will not fit a phone.

Every finding has a rule id, a severity and a basis:
    S  backed by a standard or primary documentation page
    P  a published practitioner figure (useful, not independent evidence)
    J  this skill's judgement: a starting value to tune, never proof

Exit codes: 0 no errors (and no warnings with --strict), 1 findings, 2 the file cannot be read
or is not a plan. Standard library only; no network access.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

MECHANISMS = {"css-scroll-timeline", "css-sticky", "pointer-tilt", "js-library", "canvas-sequence",
              "video-scrub", "none"}
NEEDS_REASON = {"js-library", "canvas-sequence", "video-scrub"}
HIJACK_WORDS = ("wheel", "scroll-jack", "scrolljack", "virtual-scroll", "virtual scroll", "fullpage",
                "full-page", "snap-hijack")
PLANE_ORDER = {"far": 0, "mid": 1, "near": 2}
ROLES = {"decorative", "informative", "text"}

DEFAULTS = {
    "max_scenes": 8,
    "max_layers_warn": 5,
    "max_layers_error": 7,
    "min_speed_gap": 0.15,
    "max_layer_megapixels": 4.0,
    "max_layer_bytes": 200_000,
    "max_scene_bytes": 1_000_000,
    "max_scene_decoded_mib": 96.0,
    "max_total_viewport_heights": 15.0,
    "idea_viewport_heights": (0.8, 1.5),
}


def finding(rule: str, severity: str, where: str, message: str, basis: str) -> dict:
    return {"rule": rule, "severity": severity, "where": where, "message": message, "basis": basis}


def blank(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def check_page(page: dict, out: list[dict]) -> None:
    for key, label in (("audience", "who browses this page"), ("message", "the one thing the page must say")):
        if blank(page.get(key)):
            out.append(finding("PL001", "error", f"page.{key}", f"missing {label}; write the brief first", "J"))
    mechanism = page.get("mechanism")
    if blank(mechanism):
        out.append(finding("PL004", "error", "page.mechanism",
                           f"name the motion mechanism ({', '.join(sorted(MECHANISMS))})", "J"))
    else:
        text = str(mechanism).strip().lower()
        if any(word in text for word in HIJACK_WORDS):
            out.append(finding("PL004", "error", "page.mechanism",
                               f"'{mechanism}' takes the scroll away from the user; keep native document scroll", "S"))
        elif text not in MECHANISMS:
            out.append(finding("PL004", "error", "page.mechanism",
                               f"unknown mechanism '{mechanism}'; use one of {', '.join(sorted(MECHANISMS))}", "J"))
        elif text in NEEDS_REASON and blank(page.get("mechanism_reason")):
            out.append(finding("PL005", "warning", "page.mechanism_reason",
                               f"'{mechanism}' needs a written reason native CSS timelines are not enough", "J"))
    if page.get("native_scroll") is False:
        out.append(finding("PL004", "error", "page.native_scroll",
                           "native_scroll is false: the page replaces the browser's own scrolling", "S"))
    if blank(page.get("static_fallback")):
        out.append(finding("PL002", "error", "page.static_fallback",
                           "describe the page with no JavaScript and no motion; build that first", "S"))
    reduced = page.get("reduced_motion")
    if blank(reduced) or str(reduced).strip().lower() in {"none", "n/a", "na", "no", "ignore", "ignored"}:
        out.append(finding("PL003", "error", "page.reduced_motion",
                           "say what changes under prefers-reduced-motion: reduce", "S"))
    moving = text_mechanism_moves(mechanism)
    if moving and page.get("motion_switch") is not True:
        out.append(finding("PL006", "warning", "page.motion_switch",
                           "scroll-linked motion with no in-page motion switch for people who cannot change "
                           "the system setting", "S"))
    if page.get("task_led") is True and moving:
        out.append(finding("PL007", "warning", "page.task_led",
                           "task-led audience: keep parallax to peripheral imagery, never on the path to the task",
                           "S"))
    layers_generated = page.get("has_generated_layers")
    if layers_generated is True and blank(page.get("asset_manifest")):
        out.append(finding("PL040", "warning", "page.asset_manifest",
                           "generated layers need a manifest: model, date, prompt, licence, provenance", "J"))


def text_mechanism_moves(mechanism) -> bool:
    return isinstance(mechanism, str) and mechanism.strip().lower() not in {"", "none", "css-sticky"}


def check_scenes(plan: dict, budgets: dict, out: list[dict]) -> None:
    scenes = plan.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        out.append(finding("PL010", "error", "scenes", "the plan has no scenes", "J"))
        return
    if len(scenes) > budgets["max_scenes"]:
        out.append(finding("PL011", "warning", "scenes",
                           f"{len(scenes)} scenes; more than {budgets['max_scenes']} usually means decoration "
                           "without a story", "J"))
    total_heights = 0.0
    seen: set[str] = set()
    for index, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            out.append(finding("PL010", "error", f"scenes[{index}]", "a scene must be an object", "J"))
            continue
        sid = str(scene.get("id") or f"#{index + 1}")
        where = f"scene {sid}"
        if sid in seen:
            out.append(finding("PL010", "error", where, "duplicate scene id", "J"))
        seen.add(sid)
        if blank(scene.get("idea")):
            out.append(finding("PL012", "error", where, "no idea: say in one sentence what this scene tells the reader", "J"))
        if blank(scene.get("focal")):
            out.append(finding("PL015", "warning", where,
                               "no focal subject: name the one object or moment the eye should land on in this scene", "J"))
        steps, backdrops = number(scene.get("steps")), number(scene.get("backdrops"))
        if steps is not None and steps >= 3 and (backdrops is None or backdrops < 2) and blank(scene.get("single_backdrop_reason")):
            out.append(finding("PL016", "warning", where,
                               f"{steps:g} steps share one backdrop; a story whose picture never changes reads as text on a "
                               "wallpaper. Plan a backdrop per beat (backdrops: n) or write single_backdrop_reason", "J"))
        heights = number(scene.get("viewport_heights"))
        if heights is None:
            out.append(finding("PL013", "warning", where, "viewport_heights is missing; plan the scroll length", "J"))
        else:
            total_heights += heights
            low, high = budgets["idea_viewport_heights"]
            if not scene.get("pinned") and not low <= heights <= high:
                out.append(finding("PL013", "warning", where,
                                   f"{heights:g} viewport heights for one idea; {low:g} to {high:g} keeps the pace", "J"))
        check_layers(scene, where, budgets, out)
    if total_heights > budgets["max_total_viewport_heights"]:
        out.append(finding("PL014", "warning", "scenes",
                           f"{total_heights:g} viewport heights in total; long pages tire phone readers. Write the reason in the plan "
                           f"if a longer narrative is deliberate (default budget {budgets['max_total_viewport_heights']:g})", "J"))


def check_layers(scene: dict, where: str, budgets: dict, out: list[dict]) -> None:
    layers = scene.get("layers")
    if not isinstance(layers, list) or not layers:
        out.append(finding("PL020", "error", where, "no layers listed", "J"))
        return
    moving = [layer for layer in layers if isinstance(layer, dict) and layer.get("role") != "text"]
    if len(moving) > budgets["max_layers_error"]:
        out.append(finding("PL024", "error", where, f"{len(moving)} image layers; at most {budgets['max_layers_error']}", "J"))
    elif len(moving) > budgets["max_layers_warn"]:
        out.append(finding("PL024", "warning", where, f"{len(moving)} image layers; {budgets['max_layers_warn']} or fewer reads cleaner and weighs less", "J"))
    scene_bytes = 0
    decoded_mib = 0.0
    sized = True
    plane_speeds: dict[int, list[tuple[str, float]]] = {}
    speeds: list[tuple[float, str]] = []
    for index, layer in enumerate(layers):
        if not isinstance(layer, dict):
            out.append(finding("PL020", "error", where, f"layers[{index}] must be an object", "J"))
            continue
        name = str(layer.get("name") or f"layer {index + 1}")
        lwhere = f"{where} layer {name}"
        role = layer.get("role")
        if role not in ROLES:
            out.append(finding("PL020", "error", lwhere, f"role must be one of {', '.join(sorted(ROLES))}", "J"))
            continue
        speed = number(layer.get("speed"))
        if speed is None:
            out.append(finding("PL020", "error", lwhere, "speed is missing (1.0 means the layer scrolls with the page)", "J"))
        if role == "text":
            if speed is not None and abs(speed - 1.0) > 1e-9:
                out.append(finding("PL020", "error", lwhere,
                                   f"text moves at speed {speed:g}; text stays on the 1.0 plane so it can be read "
                                   "and its contrast measured", "J"))
            continue
        if layer.get("contains_text") is True:
            out.append(finding("PL021", "error", lwhere,
                               "text baked into an image cannot be resized, searched, translated or read aloud; "
                               "set it as live HTML", "S"))
        alt = layer.get("alt")
        if role == "informative" and blank(alt):
            out.append(finding("PL022", "error", lwhere, "informative image needs a text alternative", "S"))
        if role == "decorative" and not blank(alt):
            out.append(finding("PL023", "warning", lwhere, "decorative layer should have empty alt text (alt=\"\")", "S"))
        plane = layer.get("plane")
        if plane in PLANE_ORDER and speed is not None:
            plane_speeds.setdefault(PLANE_ORDER[plane], []).append((name, speed))
        if speed is not None:
            speeds.append((speed, name))
        width, height, size = number(layer.get("width")), number(layer.get("height")), number(layer.get("bytes"))
        if width and height:
            megapixels = width * height / 1e6
            decoded_mib += width * height * 4 / (1024 * 1024)
            if megapixels > budgets["max_layer_megapixels"]:
                out.append(finding("PL030", "warning", lwhere,
                                   f"{megapixels:.1f} megapixels decoded; {budgets['max_layer_megapixels']:g} or fewer "
                                   "keeps phone memory safe", "J"))
        else:
            sized = False
        if size is not None:
            scene_bytes += size
            if size > budgets["max_layer_bytes"]:
                out.append(finding("PL031", "warning", lwhere,
                                   f"{size / 1000:.0f} KB; about {budgets['max_layer_bytes'] / 1000:.0f} KB per layer "
                                   "keeps the scene light on mobile", "J"))
        else:
            sized = False
    ordered = [plane_speeds[key] for key in sorted(plane_speeds)]
    for left, right in zip(ordered, ordered[1:]):
        far_name, far_speed = max(left, key=lambda item: item[1])
        near_name, near_speed = min(right, key=lambda item: item[1])
        if far_speed >= near_speed:
            out.append(finding("PL026", "error", where,
                               f"'{far_name}' (speed {far_speed:g}) moves as fast as or faster than the nearer layer "
                               f"'{near_name}' (speed {near_speed:g}); farther layers must move less, or depth reads backwards",
                               "S"))
    speeds.sort()
    for (low_speed, low_name), (high_speed, high_name) in zip(speeds, speeds[1:]):
        if 0 < high_speed - low_speed < budgets["min_speed_gap"]:
            out.append(finding("PL025", "warning", where,
                               f"'{low_name}' ({low_speed:g}) and '{high_name}' ({high_speed:g}) differ by less than "
                               f"{budgets['min_speed_gap']:g}; the difference will not read as depth", "J"))
    if sized:
        if scene_bytes > budgets["max_scene_bytes"]:
            out.append(finding("PL031", "warning", where,
                               f"{scene_bytes / 1000:.0f} KB of layers in one scene (budget "
                               f"{budgets['max_scene_bytes'] / 1000:.0f} KB)", "J"))
        if decoded_mib > budgets["max_scene_decoded_mib"]:
            out.append(finding("PL030", "warning", where,
                               f"about {decoded_mib:.0f} MiB of decoded pixels in one scene (budget "
                               f"{budgets['max_scene_decoded_mib']:g} MiB); phones can run out of memory", "J"))


def check_plan(plan) -> list[dict]:
    out: list[dict] = []
    if not isinstance(plan, dict):
        return [finding("PL000", "error", "plan", "the plan must be a JSON object", "J")]
    budgets = dict(DEFAULTS)
    custom = plan.get("budgets")
    if isinstance(custom, dict):
        for key, value in custom.items():
            if key in DEFAULTS and key != "idea_viewport_heights" and number(value) is not None:
                budgets[key] = number(value)
    page = plan.get("page")
    if not isinstance(page, dict):
        out.append(finding("PL001", "error", "page", "the plan needs a page object with the brief", "J"))
    else:
        check_page(page, out)
    check_scenes(plan, budgets, out)
    return out


def render(findings: list[dict]) -> str:
    if not findings:
        return "OK    the plan has no findings\n"
    lines = [f"{f['severity'].upper():7} {f['rule']} ({f['basis']}) {f['where']}: {f['message']}" for f in findings]
    errors = sum(f["severity"] == "error" for f in findings)
    warnings = sum(f["severity"] == "warning" for f in findings)
    lines.append(f"{errors} error(s), {warnings} warning(s)")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a parallax scene plan.")
    parser.add_argument("plan", help="path to the scene plan JSON file")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--json", action="store_true", help="print the findings as JSON")
    args = parser.parse_args(argv)
    try:
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        print(f"cannot read {args.plan}: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"{args.plan} is not valid JSON: {exc}", file=sys.stderr)
        return 2
    findings = check_plan(plan)
    if args.json:
        print(json.dumps({"findings": findings}, indent=2))
    else:
        sys.stdout.write(render(findings))
    errors = any(f["severity"] == "error" for f in findings)
    warnings = any(f["severity"] == "warning" for f in findings)
    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
