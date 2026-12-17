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

## Not covered

I have not read the 3D viewer's inputs in detail, the Shape splatter v2 SDF
interface, or any artist's SDF graphs.
