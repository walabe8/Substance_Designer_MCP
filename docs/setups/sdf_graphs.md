# SDF graphs in Designer: what is built in

My notes from searching the node library of Designer 16.1.1 through the bridge
(2026-12-17). Nothing here is copied from another artist's graphs. A signed
distance field (SDF) is a function that returns, for any point in space, the
distance to the nearest surface (negative inside). Models are built by
combining such functions, and an image comes from marching a ray through them.

## What the library gives you

| Node | What it does | Notes |
|---|---|---|
| `lib::3d_viewer::3d_viewer` (3D viewer, tagged SDF) | Renders an SDF or intersection scene defined by a function graph, with camera and environment light | Its own description says it is for authoring and viewing SDF functions to use in Shape splatter v2. Inputs: environment, input_1, input_2. Parameters include `sdf_scene`, `scene`, `intersect_scene` (all Float, meant to be driven by function graphs), `ray_marching_steps`, `bounces`, camera settings, bounding frame, axis, grid and SDF isolines |
| `lib::shape_splatter::shape_splatter` (and blend, data extract, to mask) | Scatters shapes, which can come from SDF functions | Part of the Shape splatter v2 family |
| `sbs::compositing::pixelprocessor` | Runs a function graph for every pixel | Parameter `perpixel` (Float4). The place for hand-written maths |
| `sbs::compositing::valueprocessor` | Runs a function graph once and outputs the value | |
| `sbs::compositing::distance` | Distance from the nearest white pixel in a mask | A 2D field from an image. Parameters: `distance`, `combinedistance`, `distancemode` (enum, do not set by name) |
| `lib::height_extrude::height_extrude` | Orthographic 3D render of a height map, outputs depth and normal | Handy for turning a 2.5D height model into shaded depth/normal |
| `lib::3d_volume_mask::3d_volume_mask` | A primitive shape as a mask from a position map | Needs a position input |
| `lib::pattern_cube_3d::cube_3d_gbuffers` | G-buffers of a 3D cube | |

There is no ready-made "raymarcher" or "sphere" node separate from the 3D
viewer: the scene lives in a function graph.

## Function graphs through the API

Probed in a scratch package:

- A node property can own a function graph. `node.newPropertyGraph(prop, "SDSBSFunctionGraph")`
  worked on the 3D viewer's `sdf_scene`. The second argument is the graph class
  name as a string; passing a type object fails.
- The new function graph offers 85 node definitions, including constants
  (`const_float1..4`), vectors and swizzles, `get_float1..4`, `set`, maths
  (`add sub mul div neg mod dot abs floor ceil sin cos tan atan2 sqrt pow lerp min max`),
  comparisons, and `samplelum` / `samplecol` to read an input image.
- It starts empty. I have not yet added nodes, connected them or set an
  output node. That is the next step (queue item 16).

## What this means for building SDF models

An SDF model is mostly small maths: sphere = length(p) - r, box = max of
abs(p) - half-size, union = min, intersection = max, smooth union = a blend of
the two. All of these use nodes that exist in the function graph list. If
function graphs can be wired through the bridge, an SDF model is a short
graph, which fits the advice that it is easier than a full material.

If they cannot, the fallback is 2D: `Shape` + `Distance` for fields, blends
for union and subtract, then `height_extrude` for a lit 3D view.

## Hard-surface models with the library SDF nodes (study)

Designer's own `3d_functions` package holds about 40 SDF function nodes:
primitives (cube, sphere, cylinder, capsule, hexagonal prism, torus, cone,
pyramid, helix...), operators (union, subtraction, intersection, with smooth,
chamfer and stairs variants, shell, rounding, symmetry, repeat mirror) and
transforms (offset, rotate, scale, twist, bend, elongate, repeat). The 3D
viewer renders them natively, so this is the cheaper route than the unrolled
Pixel processor raymarcher in `sdf_raymarch_study.sbs`.

`src/sd_mcp/sdf.py` builds such a graph from a short spec and runs it through
the `python` op. Example: `examples/sdf_flange_housing.sbs` (spec in
`examples/sdf_flange_housing_spec.json`), a flanged bearing housing: a rounded
plate and a boss joined with a chamfer union, a centre bore and four bolt
holes subtracted, four hex bolt heads added. Mirroring one hole with the
symmetry node (`mirror_axis` [1,1,0]) gives all four. Build plus render takes
about a second.

![Flanged housing rendered by the 3D viewer](../images/sdf_flange_housing.png)

Lessons:

- **Constants are nodes.** A function node's inputs are connectors, not
  parameters. Setting an input value with `setInputPropertyValueFromId` hung
  Designer for over 200 seconds. Wire a `const_float1` / `const_float3` /
  `const_int3` node in instead (instant); `sdf.py` does this.
- Library function nodes live in subfolders of `3d_functions.sbs`; list them
  with `getChildrenResources(True)`.
- The viewer's up axis is Z, and cylinders stand along Z.
- Every node has a `p_input` for its position; leaving it unconnected uses the
  scene position, so shapes only need a shared offset node when they move
  together.

### Second model: open enclosure with screw standoffs

`examples/sdf_enclosure_tray.sbs` (spec: `examples/sdf_enclosure_tray_spec.json`):
a rounded box minus a slightly smaller rounded cavity that runs past the top
(open tray), four cylinder standoffs mirrored with `symmetry`, chamfer-joined
to the tray, with a screw hole subtracted from each, five vent slots on one end wall with `repeat_mirror`, then `set_color` and
`set_roughness` for a blue-grey painted look.

![Open enclosure tray](../images/sdf_enclosure_tray.png)

What did not work, so the next attempt can skip it:

- `3d_sdf_op_shell` on the body followed by a box subtraction left a stray
  lid-shaped piece. Cavity subtraction is the reliable way to hollow a box.
- Vent slots with `3d_sdf_op_repeat_mirror` only showed one copy when the slot
  was drawn away from the origin along the repeat axis. The repeated shape
  must be centred on that axis (cell 0 at the origin); then `amount_pos` and
  `amount_neg` spread copies either side. The final model uses y = 0 with two
  copies each way. Slots on the wall that faces away from the camera, or
  seen edge-on, also looked missing; the camera is fixed.
- Standoffs placed with a cylinder `height` and `center_position` stuck out
  below the base in one attempt; moving them up fixed it, but I did not pin
  down the size convention. The bolt study below shows the cylinder `height` is a half-height.
- The viewer's bounding frame fades anything outside it; a model that touches
  the frame edge shows a faded patch.

### Third model: threaded hex bolt with washer

`examples/sdf_hex_bolt.sbs` (spec: `examples/sdf_hex_bolt_spec.json`): a core
cylinder plus a `3d_sdf_helix` thread, clipped to the shaft length with an
intersection and joined with a smooth union; a hex prism intersected with a
capped cone for a chamfered head; a washer; then colour, metalness 1 and
roughness 0.35.

![Threaded hex bolt](../images/sdf_hex_bolt.png)

**Size convention found by this model.** With the cylinder `height` set to the
full shaft length, a peg stuck out above the head; halving it removed the peg.
So `3d_sdf_cylinder` `height` behaves as a half-height (the shape spans centre
plus or minus height). The same likely holds for other primitives'
`size`/`height` inputs, and it explains the standoffs that stuck out below the
tray base. I checked only the cylinder directly. Another surprise: the helix
`height` is also not a clipped length, so the thread ran well past the
intended shaft until I intersected it with a cylinder.

### `repeat_mirror` isolated

Tested on small spheres: `amount_pos` [N,0,0] gives N extra copies in the
positive direction (N+1 in all, counting the original), `amount_neg` adds
copies the other way, `spacing` is the distance between copies, and putting
numbers in two axes ([1,1,0] both ways) makes a grid. The viewer's camera does
not move to follow the model, so copies far from the origin can sit outside the
picture.

## Not covered

I have not read the 3D viewer's camera and material inputs in detail, the Shape splatter v2 SDF
interface, or any artist's SDF graphs.
