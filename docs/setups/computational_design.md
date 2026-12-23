# Computational design in Designer: math, mechanics and printing

Notes in my own words. Nothing here is copied from anyone's graphs.

## The source

- 80 Level, 31 October 2025: a short news piece on Andrei Zelenco's Substance
  3D Designer sketches inspired by a course on dynamical systems (David
  Feldman). The page has no graph breakdown, only a few lines of text and
  images that I could not read as text.
- What the article says he cares about: differential equations, dynamical
  systems, iterated functions and feedback loops, seen as compact systems that
  generate a lot of visual information from very little. It also points to his
  procedural drawing practice and an FX-Map node guide on ArtStation, which I
  have not studied.

So the notes below are a reading of that idea, not a description of his graphs.

## The idea, in Designer terms

A dynamical system repeats one rule: take a state, apply a function, feed the
result back in. An image can be the state. Designer has no loop node, so the
loop is **unrolled**: the same operation placed several times in a chain, or
done inside one node that iterates for you.

| Idea | Way to do it in Designer |
|---|---|
| Iterated function | A chain of the same filter (warp, blur, levels) with the same settings, N copies in a row |
| Feedback with a vector field | `Vector warp` or `Warp` driven by a noise or by the image itself, chained; each pass bends the last one |
| Per-pixel formula | `Pixel processor` (a function graph that runs once per pixel; this is where real equations live) |
| Scattered, iterated drawing | `FX-Map` (draws shapes into a canvas over several iterations with random size, position and rotation per level) |
| Reaction and diffusion | The library's `Reaction diffusion` node (a ready-made iterated system) |
| Symmetry | `Symmetry slice`, `Mirror`, `Cartesian to polar` and back |

## Where mechanical and printing ideas fit

- **Gears and teeth:** `Stripes` gives evenly spaced bars; `Cartesian to polar`
  wraps them round a centre. A ring of teeth is then a mask, combined with
  discs from `Shape` for the body and bore.
- **Layers for FDM:** a printer builds in steps, so a heightmap meant for
  printing should be `Quantize`d to a whole number of layers (for example 3 mm
  at 0.2 mm per layer is 15 levels). That also shows the stepped look the
  print will have.
- **Things a heightmap cannot say:** overhangs and undercuts. A heightmap is a
  surface seen from above, so it only suits relief, plates and lithophane-like
  prints.
- **Minimum feature size:** features thinner than the nozzle width will not
  print. In a graph this means keeping stripes, gaps and walls above a
  minimum in output pixels (convert with the graph's pixel size).

## Worked example: `examples/gear_plate_fdm.sbs`

`Stripes` (Shift 0) turned 90 degrees, `Cartesian to polar` for 16 spokes, a
tip disc and a root disc for the tooth ring, a raised hub, a groove ring and a
bore, then `Quantize` to 15 layers. Two lessons from building it: the polar
node maps the horizontal axis to the angle, so spokes need vertical bars, and
the `Stripes` default Shift of 10 makes the bars diagonal.

## What is not covered here

- **Pixel processor and function graphs** are where the maths is. This project
  can create compositing graphs but has no tool for function graphs yet. See
  the queue.
- **Gyroid and other lattice fields** need sine terms in a pixel processor;
  there is no ready node for them.
- I have not seen the author's graphs, so I do not claim to reproduce his look.
