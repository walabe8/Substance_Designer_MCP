# How working artists set up their graphs

Notes from public portfolios and the materials Designer ships with. Written in
my own words, with the source of each point. Nothing here is a copy of anyone's
graph; the pictures I looked at show layout and node families, not parameters.

Sources read: Stan Brown's "History Hewn in Stone" write-up on Behance and his
concrete tutorial PDF; Louise Melin's "Project Lepidora" project on ArtStation
(all 14 graph and technique images in the project were opened, not the renders); Daniel Thiger's ArtStation (Dete Trim Toolkit and node pack posts);
the Behance "Substance 3D Designer" gallery (almost all renders, no setups);
and the .sbs files in Designer's `resources/packages` (see
[bundled_materials.md](bundled_materials.md)).

## Shared habits

1. **Height first, in grayscale, large to small.** Every source builds the
   height map before any colour, big forms first and fine detail last.
2. **Colour and roughness are derived from height.** Albedo is gradient maps and
   masks taken from the height stack, with one uniform base colour running
   through detail and HSL passes. Roughness starts from a constant, then gets
   small add and subtract steps driven by albedo detail, pebbles, gaps and dirt.
3. **Frames and colour coding organise a graph.** Stan Brown boxes the height
   sections in blue. Louise Melin's stone slab graph is a handful of labelled,
   colour-coded frames (Floodfill, Slab profile, Normal, Colors, Grass, Roughness,
   Material Blend, Masks, Opacity) wired left to right. This is why frame tools
   matter, but see the open question in the roadmap: they are on hold.
4. **One big graph beats many subgraphs for a hero material.** Stan Brown reuses
   masks and noises inside one graph rather than exposing parameters, and avoids
   pre-built pitting, edge damage and pebble nodes to stay flexible. Subgraphs
   and custom nodes are for tools that many graphs share (Daniel Thiger's trim
   sheet tool is a hub node with many inputs, fed by helper nodes).
5. **Reuse noises and limit expensive nodes.** For a parametric 4K material the
   biggest cost control was reusing one noise in several places and minimising
   flood fills.
6. **Specific materials with few parameters.** Expose tiling, colour scheme,
   damage and overall feel. Too many controls make a material worse.
7. **Reference first.** Own photos, scan albedo and normal data, and PBR value
   charts for colour.
8. **Time.** A well parameterised detailed material takes roughly 3 to 5 days;
   a repeat of a known type 1 to 2; a very complex one up to two weeks.

## Splines and paths (Designer 15 and later)

Louise Melin's Lepidora project was made to show Designer 15 features, and Stan
Brown used the Spline system for brushstrokes and the mask-to-path function for
brick lines along a curve. Her stylized pipeline is quantize, Kuwahara and
anisotropic Kuwahara filtering, swirly grass from vector fields and custom cell
patterns. None of these have MCP support yet beyond `sd_python`.

## Louise Melin's Lepidora project in detail

Two packages with 9 commented graphs (Meadow, Stylized Normal, Bush, Fountain
Mouth, Stone Edge, Stone Slab, Waterfall, plus Fish and Luminescent Stream in
the second). The meadow graph is the master: it covers every technique reused
elsewhere, and annotation gets sparser down the list.

**How she lays graphs out.** Long graphs are split so each step is separate and
reads left to right. No parameters are exposed; instead the spots where she
thinks one would make sense are highlighted in blue. Each graph also ships with
a simplified frame-level sketch: the screenshots are coloured, labelled boxes
(Height, Normal, Colors, Material Blend, Masks, Roughness, Translucency,
Emissive, Opacity) joined by wires. Frames are colour-coded by channel: purple
for normal, orange for colours, red for blends, black for masks.

**Techniques shown**
- Custom cell pattern: a tile sampler plots points, random values and a mask
  thin them, then distance and edge detect give stone-like cells. Fewer points
  make bigger cells. Reducing position randomness avoids the Voronoi cliche.
- Stylized cracks in the normal: do not only subtract a crack pattern from
  height. Also give each crack island a random angle through a flood fill, so
  the crack becomes the meeting line of two tilted slopes.
- Stylize a normal with the Kuwahara node (anisotropic Kuwahara); rotating the
  anisotropy angle breaks up the smoothed contours.
- Quantize Color turns soft normals into sharp facets; raise contour smoothing
  and switch the colour space to RGB for normal data. Anisotropic Kuwahara and
  MLV Color fix normal artifacts.
- Swirly grass: scatter a blade shape with a tile sampler (colour per blade from
  a random discrete normal), then a non-uniform directional warp with a clouds
  noise for the swirl.
- Colour like a painter: start from a few flat palette colours, average them with
  non-uniform directional warp, flatten with MLV Color, then bring detail back
  with a second warp at max.
- Directional (anisotropic) noise: set the node's output size to a non-square
  ratio, then square it back by switching the next node to an absolute size,
  rather than squashing with a 2D transform. It is faster and does not break
  tiling.

**Optimisation tips (inheritance of output size)**
- A gradient only needs about 16 pixels along its driving axis (16x512, or 1
  pixel on the GPU engine).
- Uniform colour nodes can be set to an absolute 16x16.
- Patterns that will be scattered need no higher resolution than the pixels they
  occupy (a 64x64 shape inside a tile generator).

## Dete's tools

The Dete Node Pack is ten custom nodes (sbsar) for repetitive jobs; the preview
names Cracks Gen, Blend Multi (many inputs using the one blend node), Cables
and Polish. The Pipe tool screenshot shows the pattern: several grid-aligned
inputs fan into one hub node, whose side panel exposes grid size, overlay,
tiling, flip and mode. Setups are hub-and-spoke rather than long chains. The
tutorial posts (bark, plaster wall, spaghetti and others) are video products
with no graph images to read.

## What the shipped materials teach

Counts come from `scripts/sbs_summary.py`.

| Graph | Nodes | Longest chain | Notes |
| --- | --- | --- | --- |
| pbr_base_material | 46 | 6 | Mostly `switch` blends: it is a shell that picks between workflows (metal/rough, spec/gloss, diffuse) and feeds 9 outputs. |
| metal_weathering | 146 | 31 | 49 blends (multiply 14, add 8, add_sub 8, max 6), 21 levels, 16 gradients, 4 outputs. Exposes dust, dirtiness, edge wear, paint peeling, rust, rust peeling, verdigris, paint cracks and scratches. |
| painted_metal_weathering | 170 | 27 | Same stack with 9 outputs and 19 `switch` blends for the workflow selection. |
| fabric_weathering | 164 | 35 | 56 blends, 26 levels, blur x5, noise upscale x3, wear/age/creases parameters. |

Pattern: these are **filters, not generators**. They take the base material's
diffuse, specular, height, normal, AO and curvature as inputs, and every effect
(dust, rust, wear) is a mask built from curvature, AO and noise, blended over
the input. Blends dominate (about a third of all nodes), levels and gradients
come next, and the heavy nodes (high-pass, warp, directional warp) appear a
handful of times each.

## Recipe: the concrete slab study

`examples/concrete_slabs_study.sbs` follows the published method in the steps
above, built entirely through the MCP: 2x2 tile sampler with bevels, directional
warp and per-slab offsets, two fractal sum noises blended through grunge,
slope-blur edge damage, gaps from a white-minus-slab mask, pebbles and cracks,
albedo from gradient maps, roughness as a constant 0.62 plus small steps
(about 0.7 after the adds). It is a study inspired by that method, not his work.

## What this changed in the MCP

- `sd_inspect` can now return each node's own parameter values (`params`), so a
  graph can be read back, not only built.
- Sheet captures compute the graph once, not once per output, and no longer drop
  a texture whose alpha is not 1 (a roughness map showed up black).
- Colour and vector parameters keep their decimals (colours were truncated to
  integers).
- `scripts/sbs_summary.py` summarises any .sbs file without Designer.

## Not done, and why

- Frames, comments and pins: the Designer API supports them
  (`SDGraphObjectFrame`), and every source above uses frames to organise
  graphs. The request was put on hold, so nothing is built.
- Spline and path nodes, and Designer 15 nodes such as Kuwahara and Quantize
  Color: reachable only through `sd_python` today.
- The size-inheritance tips are untested here: setting a node's output size to
  an absolute value goes through `sd_set_param` on `$outputsize`, and I have not
  verified that route live.
- Pages on Behance for most gallery projects show renders only, so there is no
  setup information to extract from them.
