---
name: image-to-substance
description: "Turn a material seen in a photo, product shot, film still or batch of reference images into a tileable procedural PBR material built in Substance 3D Designer, then prove it on a preview shape beside its reference. Use whenever someone wants to recreate, extract, match or 'make a material from' an image, asks for a texture or material pack from references, wants procedural or tileable maps for a surface in a picture (Tyvek, clear film, foil, board, plastic, concrete, metal, wood, fabric, anything), or asks for a reference versus material contact sheet. Also use when a procedural material looks flat, samey, fake or low in detail and needs realism, bump and specular work."
compatibility: "DRAFT. Written for a planned Substance Designer MCP server. Scripts and reference files named below are TO BUILD; they do not exist yet. Tool names are proposed."
---

## What this produces

For each material: a Designer graph built from layered procedural signals, seamless over one tile, exported as a set of maps (base colour, roughness, metallic, height, normal, AO, plus opacity or emissive where the surface needs them), rendered on a preview shape under a fixed HDRI, and laid beside the reference on a contact sheet the person can mark up. The loop is build, export, render, compare, revise, until the sheet convinces.

Read `substance-designer-artist` first if it is available; this skill is that way of working applied to one job.

## Before building: know which material

An image usually holds several surfaces. If the person did not say which one they want, ask before doing anything else, and ask with concrete choices taken from what is in the image ("the Tyvek lid", "the clear film", "the printed carton"), one question per image or one for the batch. Guessing wastes a full build on the wrong surface.

Then look hard at that one surface and write down, in plain words, what happened to it: how it was made (extruded, calendered, woven, thermoformed, printed, laminated, brushed, cast), what its joints and seals are and how they repeat, what has aged or handled it (creasing, scuffs, dust, scratches, sterilisation yellowing), and how it takes light (matte, satin, frosted, glossy, translucent). Those sentences become the recipe. Also fix the real size of one tile in centimetres; every later number hangs off it.

For regulated artwork, labels and symbols, do not recreate the print procedurally. Bring the supplied artwork in as a bitmap and keep it unaltered. See `medical-device-packaging`.

## Build each material in layers

A material is one graph, or a small set of subgraphs, that reads as a list of physical causes. Recipes live in `recipes/` as Python files that build the graph through the plugin's helper library (`sd_lib.py`, TO BUILD), which should wrap node creation, common generators, exposed controls and the running material state: height in millimetres, colour layers, roughness deltas and metallic deltas.

- One layer per physical cause, and a graph that reads as the list of causes. Never one node or one preset. A stock grunge or noise node on its own reads as a preset the moment it tiles.
- Carry height in millimetres and sizes in centimetres, and convert at the end. Real numbers keep a pack of materials consistent and make a note like "deeper creases" a one-line change.
- Every signal must tile. Use tiling generators and filters, and check with a 3 by 3 tiled preview, not by eye on one tile.
- Give each material its own damage. The same scatter of scratches on every material is the first thing a viewer notices. Put damage where it physically gathers: along folds, at edges, around seals, in handling areas.
- Derive normal, AO and curvature from the height so channels agree. Roughness and metallic come from their own layers, not from a levels tweak on the height.
- Expose the controls a person would reach for as graph parameters in named groups, always including `$randomseed`, and name the outputs by usage.

Read `references/realism.md` (TO BUILD) before the first build and again when a render looks fake. Seed it with what actually moves materials from procedural to believable: variation at three scales, roughness that varies more than people expect, micro-bump under the large shapes, edge wear that follows geometry, and colour that is not flat.

## Leave every graph readable

A material is finished only when someone who has never seen it can open the graph and tell which nodes make the fibres, which make the creases, and where to turn the knobs. A heap of unnamed nodes fails that, however good the maps are.

- A **CONTROLS** area, top left: the exposed parameters and the tile-size reference.
- **One frame per layer that changes height**, in build order: `01 BASE`, `02 FIBRES`, `03 CREASES`, `04 SCUFF`. Each frame title names the layer, with one line saying the cause and the controls it reads.
- A **height stack** spine that sums each layer into the height, then height range, normal, AO.
- **One frame per layer that changes only colour, roughness or metallic** (mottle, polish, grime, streaks).
- An **OUTPUTS** frame with the output nodes and a lit preview.
- Nodes that other nodes use are named for their layer and job (`crease_mask`, `fibre_height`, `mottle_colour`, `polish_rough`). Stock nodes keep default names; the frame they sit in says what they are for.
- Colours by meaning as the house conventions say. Add a readme comment that explains the order.

What this asks of a recipe: one layer function per cause, named for the cause, with a docstring that states the cause ("map of heat-seal frosting: a band of fine scatter"), not the technique. Feed masks through the material state rather than wiring around it, so a layout helper (TO BUILD) knows what each node drives.

Before calling a material done, check the layout: no frame overlaps another, no node sits outside a frame, no node still has a default generic name where other nodes depend on it.

## Export and render, one material per process

Proposed flow, using the MCP server (see tool names in `substance-designer-artist`):

1. `sd_python` runs the recipe and builds the graph in a session.
2. `sd_export_textures` writes the map set to a managed output folder with a `meta.json` beside it holding tile size in cm, height range in mm, resolution, bit depth, and normal convention.
3. A render script (TO BUILD) renders the maps on the preview shapes in Blender, Karma or Designer's own renderer, one render per process.
4. A sheet script (TO BUILD) assembles the contact sheet.

Iterate at 1K or 2K; confirm at the delivery resolution before calling a material done, because fine grain that is invisible at 1K is the point at 4K.

Each batch step is its own process that exits. A long-lived session baking material after material can grow until the machine hangs. Start workers deliberately and stop each one you started.

The maps: base colour in sRGB, tagged as such; roughness, metallic, height and AO as single-channel linear data; normal as linear data with the convention stated (OpenGL or DirectX). Height is stored 0 to 1 with the real range in millimetres in `meta.json`.

## Look-dev that shows the truth

Render three views, because each answers a different question:

- `ball`: a sphere or shaderball under an HDRI, tile repeated 2 by 2. This is where specular character shows.
- `close`: a raking close-up of a flat patch. This is where bump shows.
- `front`: an orthographic 3 by 3 of the tile. This is where repetition shows.

Rotate the HDRI until the ball carries a visible highlight and the close-up is lit across the surface, not at it. A material judged under flat light looks flat whatever its maps say. For clear, frosted or translucent film, also check it over a dark and a light background, since opacity and transmission change what the eye reads. Render in the scene's working colour space and convert with the display view the person actually uses.

## Compare, critique, revise

Build the contact sheet: reference, ball, close-up, 3 by 3, one row per material. Keep the reference crops in the project, not a temp folder. Then look at each row and write the differences, largest first, before touching anything. Send the sheet to the person and, where a markup tool is available, open it there so they can point at things.

When notes come back, change the layer that owns the cause, re-export only the materials touched, and show before and after. If the notes are about a quality every material shares, get it right on two contrasting materials first, have that approved, then roll it out. It is far cheaper than re-rendering twenty materials per round.

Keep to the revision budget: three attempts on one detail, then show what you have and say what each attempt taught.

## Before you say done

- The contact sheet path, and for each material the largest remaining difference from its reference in plain words.
- The 3 by 3 view checked for seams and for repetition, and which materials still read as repeating.
- The resolution and bit depth of the maps, the tile size in centimetres, the displacement range in millimetres, and the normal convention, per material.
- Every process started and confirmation that each has exited.
- What is unverified: anything not rendered at the delivery resolution, any material not shown to the person.

## To build before this skill works end to end

- `sd_lib.py` helper library and `organize` layout helper in the plugin.
- Export, render and contact-sheet scripts, with a memory guard for batch runs.
- `references/realism.md` and a worked set of example recipes (a packaging set would be a good first one: Tyvek, frosted heat seal, clear PET film, foil, matte carton).
