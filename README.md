# Paths and Paving

A free Blender add-on: click a path and it is paved, stone by stone. Click a closed outline and the whole area is paved. Cobbles, bricks, herringbone, slabs, flagstones, hexagons and stepping stones, with kerbs, on flat ground and on hills.

![A house with a flagstone terrace, a brick path, stepping stones and a cobbled street](docs/hero.jpg)

## Install

Blender 4.2 or newer.

1. Download [`paths_paving-1.0.0.zip`](release/paths_paving-1.0.0.zip) (don't unpack it).
2. Drag it into Blender, or use *Edit > Preferences > Get Extensions > ⌄ > Install from Disk*.

## Use

1. Press **N** in the 3D Viewport and open the **Paving** tab.
2. Press **Draw with Clicks** and click from point to point.
3. Press Enter for a path. Or click the first point again: the area inside is paved.

Pattern, stone size, joints, colour, width and kerb can be changed at any time. The panel shows the number of stones and the square metres.

| Button | What it does |
|---|---|
| Draw with Clicks | Points near a corner of an object snap to it. Hold the button to drag a point. Backspace goes one back, Esc cancels. |
| Along Selection | Paves along the selected curves or edges. Closed curves and selected faces are paved as an area. |
| Straight Path | 4 m of path at the 3D cursor. |
| Edit Line | Moves the points later. The stones follow when you leave Edit Mode. |
| Make Plain Mesh | Ends the link to the line, to model on by hand. |

![Eight patterns: cobbles in rows and in arcs, bricks, herringbone, slabs, broken flagstones, hexagons, stepping stones](docs/styles.jpg)

Draw on terrain and every stone lies on it:

![A cobbled path over grassy hills](docs/hills.jpg)

## Good to know

- Every stone is real geometry. A path of 10 x 1.5 m has about 1,300 cobbles and 35,000 faces, or 750 bricks and 8,000 faces. For a whole town use larger stones or a texture.
- 200 m² of cobbles take about 5 seconds for each change. Above 40,000 stones the add-on stops and asks for larger ones.
- *Lie on* is the object the stones follow. Drawing on an object sets it. Stones tilt but do not bend, so large slabs on a small hill leave steps, as in real life.
- *Round corners* needs room: where the path is too wide for the bend, the corner stays sharp.
- In narrow bends the stones get smaller on the inner side. Large turned slabs are cut at the edge instead.
- Outlines that cross themselves are not supported.
- Put your own material in the slots (stones, kerb, joints) and it stays when you change settings. The attribute `stone` holds a random number for each stone, the UV map is in metres.
- Sizes assume real units: 1 Blender unit is 1 m at the default unit scale.

The other things in the pictures come from free add-ons too: [Roofs](https://github.com/magfg2020-sudo/roofs), [Doors and Windows](https://github.com/magfg2020-sudo/doors-windows), [Railings and Fences](https://github.com/magfg2020-sudo/railings-fences) and [Scale People](https://github.com/magfg2020-sudo/scale-people). More of them: [String Lights and Garlands](https://github.com/magfg2020-sudo/string-lights) and [Books on Shelves](https://github.com/magfg2020-sudo/books-on-shelves). New: [Curtains and Blinds](https://github.com/magfg2020-sudo/curtains-blinds) hangs curtains at your windows.

## Tests

`bash test/run.sh` builds the zip and runs all tests in two Blender versions, with real mouse clicks. The paths to Blender are at the top of `run.sh`.

The code was written with the help of AI. License: GPL-3.0-or-later. Found a fault? [Open an issue](https://github.com/magfg2020-sudo/paths-paving/issues).
