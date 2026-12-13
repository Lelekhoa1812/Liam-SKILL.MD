# AI layer assets

Read this before generating, splitting or cleaning any image for a parallax scene. The model landscape changes within weeks, so this reference gives a method that survives change rather than model names and prices.

## Contents

- Probe before you plan
- Cost approval
- Two ways to get layers
- Prompt recipes
- Transparency and its failure modes
- Depth maps for 2.5D
- Cleaning and matting
- Registration and disocclusion
- Provenance, licences and the manifest
- Checks to run

## Probe before you plan

Never trust a model ID, size limit, aspect ratio, price or transparency claim from memory or from this file. At run time:

1. List the models the account can use, read the current documentation page for the chosen model, and note the date you read it.
2. Find out whether it returns real transparency (an alpha channel), which output formats it supports, what sizes and aspect ratios it accepts, and whether it can split one image into several layers.
3. Test with one cheap image: ask for a subject on a transparent background and run `layer_check.py` on the result. A model that "supports transparency" can still return a painted checkerboard or a solid backdrop.
4. Record model ID, date, settings and the result of the probe in the manifest.

If no model with real alpha is available, make an opaque plate and cut foregrounds out with a matting model, or compose the depth effect from fewer, simpler layers.

## Cost approval

Image and video generation spends money. Before generating, show the model, the number of images, the size and the estimated cost from the current price page, and wait for a yes. Generate one scene first and show it before the rest. If you cannot find a price, say so; do not guess.

## Two ways to get layers

1. **Generate layers directly.** One opaque plate for the far background, then separate transparent images for the middle and near subjects, all with the same aspect ratio and the same described lighting. Good when the scene is simple and you control the story.
2. **Split one composed image.** Generate the full scene once, then ask a model that supports layer decomposition (or a segmentation and inpainting pipeline) to separate it into a small number of full-canvas layers. Good for visual coherence; risks are lost shadows and reflections, merged small objects, colour drift in the plate, and invented background where a foreground used to be.

Either way, aim for three to five layers.

## Prompt recipes

Write prompts as a layout brief, not a mood:

- State the exact number of layers and the content of each: "Layer 0: sky and distant hills, opaque. Layer 1: mid-ground headland and trees, transparent background. Layer 2: foreground boat and rocks, transparent background."
- Give one shared description of light, time of day, palette, lens and grain, and repeat it in every prompt.
- Ask for the same canvas size and aspect ratio for every layer, and for the subject to be placed so nothing is cut off at the edge.
- Ask for no text, no logos, no watermarks in the image, and for the foreground to have clean edges with no outline, glow or drop shadow baked in.
- Leave breathing room: ask for extra background beyond the visible frame so overscan has real pixels.
- Keep a seed or reference image where the model supports it, so later layers match the first.

Prompting evidence is thin and mostly single-run; treat any recipe as a starting point and keep the prompt in the manifest so it can be repeated.

## Transparency and its failure modes

Transparency is where generated layers most often fail:

- No alpha channel at all (JPEG, or RGB PNG). The layer is a rectangle.
- An alpha channel that is fully opaque. The layer is still a rectangle.
- A checkerboard or grey backdrop painted into the colour data, sometimes with alpha too.
- Trace alpha: nearly invisible values (1 to 5) scattered across the "empty" area. They show as a faint haze and break bounding-box maths.
- Green, white or dark fringes at edges where a matting step blended with the old background.
- Hard stair-stepped edges from a binary cut.
- A "layer" that is nearly the whole canvas, because the model painted the background into it.

`layer_check.py` detects each of these from the pixels (LC010 to LC017). It cannot judge taste. Open the layer over a dark and a light backdrop as well.

## Depth maps for 2.5D

When one image has to move in depth (a camera drift or a pointer tilt), a depth-estimation model can give a per-pixel depth map; the page then displaces pixels or slices the image into planes by depth.

- Slice into three to five planes, not a continuous mesh, unless you are using a proper renderer; slices are cheaper and easier to check.
- Each slice needs inpainted background behind it, or moving it opens holes (disocclusion).
- Check the licence of the depth model and its weights; some sizes carry non-commercial terms.
- Apply the same motion rules: transform and opacity, reduced-motion collapse, small travel.

## Cleaning and matting

- Keep the untouched original from the model in a separate folder. Work on copies.
- Remove trace alpha by zeroing alpha below a small threshold (the checker uses 16 as "empty").
- Defringe by estimating the true foreground colour under the edge, rather than eroding the subject. A documented route is to build a trimap from an alpha band (about 0.02 to 0.98, widened a few pixels) and run a foreground estimator such as PyMatting's `estimate_foreground_ml`. No published benchmark covers generated edges, so look at the result over three backdrops (black, mid-grey, white) and record the check.
- Upscale only when needed, and only the layers that need it. Upscaling can add artefacts; compare before and after.
- When using a background-removal model, record its licence. Some well-known models carry non-commercial terms on their weights even when the code is open source. The manifest check flags licence text that looks non-commercial (LC043); a person must read the actual terms.
- Do not remove a watermark, a visible credit or an embedded provenance marker from generated output. That includes content credentials and invisible watermarks. Record their state in the manifest.

## Registration and disocclusion

- Every layer in a scene has the same pixel dimensions and aspect ratio, so layers register when stacked. The plate may differ only if it is placed deliberately (`--plate-registers` makes the checker treat it as part of the set).
- Test the maximum travel: shift each foreground by the planned offset and look for transparent holes or a duplicated foreground in the plate. This needs a browser or an imaging library plus a person's eye; the stdlib checker does not do it.
- Add overscan so the edge of a layer never shows.

## Provenance, licences and the manifest

Provenance travels badly. Content credentials are bound to the file's hash, so resizing or converting to AVIF or WebP drops or invalidates them unless a tool re-signs the output; some CDNs can preserve them as a setting, not a default. Never claim a delivered derivative is signed unless a signing step ran, keep the originals untouched, and record the chain. An invisible watermark may or may not survive re-encoding; record its state as "unknown, not checked" unless you ran a detector.

Keep a manifest next to the layers (`assets/asset-manifest.example.json`). For each layer: file, role, model, date, prompt, licence, terms version, provenance state (for example whether a watermark or credential was left in place), and cost. Optional but useful: `sha256_original` and `sha256_delivered`, whether a manifest was present before processing and its validation result, the processing chain (tool, version, flags), and the invisible-watermark state (default "unknown, not checked"). `layer_check.py --manifest` checks that each layer has an entry, that the fields are present, that the licence is not obviously non-commercial, and that provenance was not removed (error LC044). Rules about who owns generated output differ by country and by model terms; this skill does not give legal advice. Say so, and ask a person to review terms for any commercial release.

## Checks to run

```bash
python3 <skill-folder>/scripts/layer_check.py layers/ --manifest layers/manifest.json --aspect 16:9
```

Add `--opaque <name>` for layers that should be opaque, `--plate-registers` if the plate shares the canvas, and `--strict` to fail on warnings and on layers the script could not analyse. An interlaced or exotic PNG is reported as incomplete, not as a pass.

## Layer sets without provenance (added in round 2)

A layer set with no manifest is incomplete on provenance, even when every image passes the pixel checks. `layer_check.py` reports the pixel result only; the person records provenance in the manifest before the set is marked complete.
