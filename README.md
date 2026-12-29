# Chainmail glove

A parametric chainmail glove that prints closed, flat and in one piece, with no
slicer supports. It is written in the [yapCAD](https://github.com/rdevaul/yapCAD)
DSL as signed distance fields, sized from hand measurements, and laid out for
PLA on a Bambu Lab X2D.

![The glove as it prints](docs/images/glove.png)

At the default size it is 2,648 rings, 197 x 237 x 14 mm and about 173 g of PLA.
The test finger has printed and worked on an X2D, with the smaller 0.3 mm foot. **The whole glove has not been
printed yet**, so start with the test finger.

## How it works

The mail is European 4-in-1: every ring passes through four others. The glove is
two sheets of it, palm and back, one above the other. The upper sheet mirrors the
lower one, so each upper ring starts exactly over the crown of the ring below.

- **Inside the outline**, a 0.6 mm snap tab joins each pair. It holds the upper
  sheet up while it prints and breaks when the glove is opened.
- **Along the outline**, the same pair is joined for good by a thick neck. That
  double ring is linked into both sheets, so it closes the edge.
- **At the hem** nothing is joined, so the hand can go in.

Every lower ring stands on the bed on its own flat foot.

Rows of rings run along the fingers and are printed bunched up. They open to
about 1.42 times their printed width, which lets a finger go over its knuckle and
the cuff go over the hand. [docs/weave.md](docs/weave.md) has the geometry.

## Measure

Edit `hand.json`. All sizes are in millimetres.

| Name | Where to measure |
|---|---|
| `*_girth` | round the widest knuckle of each finger |
| `*_length` | base crease of the finger to its tip; for the thumb, from the crotch |
| `palm_length` | wrist crease to the base of the middle finger |
| `thumb_base` | wrist crease to the thumb crotch |
| `hand_girth` | round the hand at its widest, with the thumb folded in |

The numbers in the file are guesses at a medium to large hand, not a real one.

Other parameters, passed with `--param NAME=VALUE`:

| Name | Default | What it does |
|---|---|---|
| `wire` | 1.6 | wire thickness; ring size follows from it |
| `gap` | 0.4 | clearance between wires, and between the sheets |
| `stretch` | 1.34 | how far a finger may open over its knuckle; lower is looser |
| `cuff_stretch` | 1.34 | the same for the cuff over the hand |
| `thumb_pad` | 1.05 | room round the base of the thumb, as a multiple of what its girth needs |
| `tab` | 0.6 | snap tab thickness; thinner snaps more easily |
| `foot` | 0.45 | how much is trimmed off to stand each ring on the bed |
| `cuff_length`, `tip_ease`, `little_drop` | 30, 4, 8 | outline |

## Build

```bash
pip install -r requirements.txt
python -m yapcad.dsl check glove.dsl

# the test finger, then the glove
python tools/build.py --command MAKE_TEST_FINGER --param girth=68
python tools/build.py --measurements hand.json
```

STLs land in `build/`. `prints/test_finger.stl` is the default test finger, ready
to slice. The build stops with an error unless:

- all wires clear each other by `gap`;
- the rings form one fabric, and each holds at least four others;
- the thumb's base, from its crotch to the outer edge, is as wide as its girth needs;
- it fits the 256 x 256 mm bed;
- no layer of any ring starts in mid-air;
- the STL matches the yapCAD field of the whole glove.

The rings come in four shapes, so the build meshes each once and copies it. The
field check is what shows the copies add up to the design.

To check a finger size, grow a bar inside it until the mail locks:

```bash
pip install mujoco
python tools/simulate.py --girth 68
```

At the default size a 68 mm finger locks at about 73 mm, so it should pass with
about 5 mm to spare. The simulated rings are rigid, smooth and exactly to size,
which printed ones are not.

## Print

- PLA, 0.4 mm nozzle, 0.2 mm layers, 100% infill, **supports off**. The design
  holds itself up, and support would grow between the rings and jam them.
- **Use a brim: outer only, 4 mm wide, 0.1 mm gap.** Each ring stands on its own
  small foot, 1,468 of them in a large glove, and one that lifts can spoil the
  print. The brims run together into one sheet that braces every foot, and it is
  meant to peel off in one piece.
- **Set elephant foot compensation to 0.** The usual 0.15 mm takes about a
  quarter off feet this small.
- Print the first layer at 20 mm/s, on a washed plate.
- On a dual-nozzle X2D, use the main (left) nozzle, which is direct drive.

`slicer/` has OrcaSlicer presets with all of this for the X2D: a process and a
Bambu PLA Translucent filament. Import them with File > Import > Import Configs.
They are untested on a printer so far.

- The test finger sliced at about 1 h 25 min in PrusaSlicer with speeds guessed
  for the X2D. The glove has 17 times as many rings, so expect around a day.
  Bambu Studio will give a better figure.

To free it, work the two sheets apart from the hem, then flex it row by row. Snap
off any tab that is left before it goes near skin. The two faces are mirror
images, so the same print fits either hand: print two for a pair.

If the rings fuse, raise `gap`. If the tabs will not snap, lower `tab`. If the
finger is tight, lower `stretch`.

PLA rings can break and leave sharp ends. This is a costume piece, not cut
protection.
