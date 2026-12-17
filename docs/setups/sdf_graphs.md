# SDF graphs and function graphs in Designer (study)

A study, not a finished material. Written from a live check in Designer 16.1.1 and a
search of the node library; the ideas are the general "signed distance field" idea
(a function that returns the distance to a shape), not anyone's published graph.

## What is built in

Search results from `sd_node_types`:

- `sbs::compositing::pixelprocessor` runs a function graph once per pixel.
  The function reads `$pos` (a float2 from 0 to 1) and returns a colour. This is where
  real equations go.
- `sbs::compositing::valueprocessor` is the same idea for one value (no image).
- `sbs::compositing::fxmaps` is the iterative quad-drawing node (needs its own graph).
- `sbs::compositing::distance` turns a mask into a distance gradient (a raster SDF).
- `lib::3d_viewer::3d_viewer` (tag SDF): renders an SDF or intersection scene that is
  defined by a function graph, with camera and light. This is Designer's built-in
  raymarcher, so a hand-built raymarcher is not needed to see an SDF model.
- `lib::reaction_diffusion::reaction_diffusion` (and `_iteration`): feedback pattern.
- Shapes and gradients: `lib::pattern_shape::shape`, `lib::gradient_radial`,
  `gradient_circular`, `gradient_axial`, `cartesian_to_polar*`, `polar_to_cartesian*`.
- 3D helpers worth a look: `3d_volume_mask`, `3d_worley_noise`, `3d_texture_jump_flood`.
- Not found: nothing named raymarch or metaball.

## Function graphs through the bridge (item 16): works

The bridge has no tool for it, but the `python` op is enough.

1. Make the node: `new_node` with `sbs::compositing::pixelprocessor`.
2. Get its function graph: `fg = node.newPropertyGraph(prop, "SDSBSFunctionGraph")`
   where `prop = node.getPropertyFromId("perpixel", SDPropertyCategory.Input)`.
   Afterwards `node.getPropertyGraph(prop)` returns it. (The property value itself
   stays `None`; `sd_inspect` shows `perpixel: null` even when a graph exists.)
3. Add nodes with `fg.newNode("sbs::function::<name>")` and wire them with
   `a.newPropertyConnectionFromId("unique_filter_output", b, "<input id>")`.
   Constants use the input `__constant__`; `get_float2` reads a name from a string
   constant (`"$pos"`).
4. Finish with `fg.setOutputNode(node, True)`. The output must be a float4 when the
   Pixel processor is in colour mode (the default).
5. A new graph has `$outputsize` [0, 0], which is a 1x1 image. Set it with
   `set_param $outputsize [8, 8]` before capturing.

Function node ids exist for `const_float1..4`, `vector2..4`, `swizzle1..4`, `sub`,
`mul`, `dot`, `sqrt`, `abs`, `lerp`, `samplelum`, `samplecol`, `get_float1..4` and more
(85 in all, `fg.getNodeDefinitions()`). Input ids: arithmetic uses `a`, `b`;
`vector2/3/4` use `componentsin` (the leading part) and `componentslast` (the last
component), so a float4 is `vector4(vector3(vector2(x, y), z), w)`.

Gotcha: `tofloat4` is a type conversion, not a broadcast. Feeding it a float returned
all zeros (transparent black) in the capture. Build the float4 with `vector4`.

Verified: circle distance `abs(length($pos - 0.5) - 0.3)` rendered as a ring-shaped
gradient (centre pixel 73/255 = 0.29, corner 89/255), so `$pos`, arithmetic and the
output node all work. The 3D viewer's function graph was not built yet.

## 2D SDF kit (item 19)

`src/sd_mcp/fgraph.py` holds a small expression builder (`circle`, `box` with optional
corner rounding, `union`, `intersect`, `subtract`, `smooth_union`, `height_from_distance`)
and `install()`, which sends the plan to a Pixel processor through the `python` op.
`examples/sdf_shapes.sbs` (study): a circle smooth-unioned with a rounded box, a hole
cut out, as a height and a world-units normal; plus the node-only version below.

Findings from the live checks:
- `min`, `max`, `abs`, `sub`, `dot`, `sqrt`, `lerp`, `div`, `neg`, `swizzle1` (constant is
  an int, 0 = x, 1 = y) all work and act per component on a float2.
- `mulscalar` returned 0 everywhere; use `mul` with a float constant.
- The Pixel processor in colour mode gives RGBA. A grayscale node after it (the
  height-to-normal node here) saw a flat result until a Grayscale conversion node sat in
  between. Put one after every colour Pixel processor that feeds grayscale nodes.
- A distance shown as grey looks soft; for a height use a steep ramp
  (`height_from_distance` scale 10-30) so the edge is a short slope. A box's inside
  distance has a ridge along its middle (the medial axis), which is correct, not a bug.

The node-only route is the recipe `sdf_smooth_union` (max blend, blur, levels
threshold): verified live on a circle and a rounded box, the join gets a fillet.

## Raymarched model (item 20, study)

`examples/sdf_raymarch_study.sbs`: a sphere and a rounded box, sphere-traced inside one
Pixel processor, output as hit depth (height) and a normal made from it. The camera is
orthographic: each pixel is a ray from (u, v, 0) along +z. 12 unrolled steps, about 440
function nodes; capture at 256 px took a few seconds.

How: variables with `set`/`get_float1` (name in the string constant), `sequence` to
order the steps, `ifelse` to separate hit from miss, and the 3D distance functions in
`fgraph.py` (`sphere3`, `box3`, `march_depth`). `set` and `get` work; `ifelse`, `lr`
and `gt` return a bool, so `mul` of a comparison gives 0 (wrap it in `ifelse`).

The `while` node (inputs init, cond, loop, plus an int constant) returned black in
five variants I tried (constant-true condition, `t<5`, preset variable); I do not know
its contract, so the march is unrolled. Worth reading Designer's function-node docs.
Edges of the silhouette are rough with 12 steps; more steps or a smaller eps help
but multiply the node count. It is a one-view depth map, not a 3D model.

## Iterated warp swirl (item 15, study)

`examples/iterated_swirl_study.sbs` (graph `iterated_swirl`; the same file also holds the
raymarch graph): Perlin noise into a Pixel processor that reads the noise 6 times at moving
positions: `p -> p + 0.04 * (cos a, sin a)`, `a = 4 pi * noise(p)`; the final
sample goes through levels (0.2-0.75) and a 5-stop blue/orange/cream gradient map.
It is one Pixel processor with about 80 function nodes (`fgraph.iterated_warp`), not six
Warp nodes. Result: marbled eddies, a feedback look; mid tones dominate. Tiling across
the edge was not checked.

Hazard found: `samplelum`'s `__constant__` is a float2 (reads "x: 0, y: 0"), not an input
index. Setting an int on it stalled the bridge for over a minute (a type mismatch on a
function node constant); leave it at the default. Same family as the enum hazards: set
only the type a node's constant really has (read it first).

## Julia set orbit trap (item 21, study)

`examples/julia_orbit_trap_study.sbs` (graph `julia_study`; the file also carries the
other two study graphs): per pixel, `z -> z^2 + c` with c = (-0.8, 0.156), 20 unrolled
iterations (`fgraph.julia_trap`, 261 function nodes), keeping the smallest |z| seen
(an orbit trap), then a 5-stop violet/orange/cream gradient map. It renders the
familiar branching Julia shape with a soft glow. This is a dynamical system, not a
reaction-diffusion run. No inputs, so it is a pure formula:
change `c`, `view` or `iters` and call `install()` again.

### Reaction diffusion node (study, tried 2026-12-17)

`lib::reaction_diffusion::reaction_diffusion` ("Reaction diffusion fast", a Filter) takes
one grayscale input and has only `radius` and `contrast`. Fed with Perlin noise at 256 px
it gave a black and white Turing-style labyrinth in about 1 s per capture (not slow).
`radius` 3 gives fine worms, 8 gives thicker ones; a 2x2 tiled capture showed no seam.
It is an approximation of the process, not a solver with feed/kill rates, so it suits
a pattern source, not a simulation. Checked in a scratch graph only, not saved.

## Limits and open questions

- Unproven: whether the 3D viewer node takes a function graph that I can fill the same
  way (its input is described as an SDF scene function).
