# Pole mounts: phone camera and climbing brush

Two fully 3D-printed heads for the end of a pole, and one printed clamp that
takes either of them:

- a **phone cradle**, to photograph or film from high up, with the rear
  camera well clear of the mount and the screen, buttons and charging port
  left usable;
- a **brush holder**, to scrub holds you cannot reach.

There is no metal in it: every thread, bolt, knob and spring-less clamp is
printed. Everything is generated from code, so the clamp is rebuilt to fit
whatever pole you have (10 to 60 mm). The same heads also go on a
[painter's extension pole](#painters-pole) (screwed onto its threaded tip)
and, as a first attempt, on a [stick clip](#stick-clip) (clamped beside its
clip head).

| Phone, landscape | Phone, portrait | Brush |
|---|---|---|
| ![landscape](docs/preview_phone_landscape.png) | ![portrait](docs/preview_phone_portrait.png) | ![brush](docs/preview_brush.png) |

> **Status: designed and checked in software, not yet printed.** The geometry
> checks below all pass, but no physical copy has been made, so treat the
> first print as a prototype. Print the [test pieces](#test-pieces-first)
> first to check every fit on your printer before the big parts. The stick
> clip clamp is a step further from proven: its sizes are guesses until
> measured on a real stick.

## Quick start

```sh
make                 # first run sets up venv, then builds everything for a 25 mm pole
make POLE_D=32       # the same for a 32 mm pole
```

Needs Python 3.12 to 3.14, `make` and `git`; nothing else is installed
system-wide. `./setup.sh` creates `venv` and installs the pinned, free
toolchain from PyPI: [build123d](https://github.com/gumyr/build123d)
(Apache-2.0) on the OpenCascade kernel (LGPL), plus bd_warehouse, numpy,
scipy and pillow. It also installs
[cad-render](https://github.com/tom-f-oconnell/cad-render) (the preview
renderer) and [cad-build](https://github.com/tom-f-oconnell/cad-build) (build
tools), both shared with pet-running-wheel, from GitHub.

A build takes about ten minutes and writes to `out/`:

- one `.stl` (for the slicer) and one `.step` (for CAD) per part, already
  turned the way up it should be printed;
- `plates/*.3mf`: PrusaSlicer projects with every part already on the bed
  (see [Printing](#printing));
- `report.md`: part list, sizes, key dimensions, camera clearance, and the
  result of every design check;
- `preview_*.png`: pictures of the assembled mounts and of the print plates.

Only `pole_base_d<D>` and `collet_nut_d<D>` (and the stub on
`stick_clamp_d<D>`) depend on the pole, so a second pole needs just those
two: `make POLE_D=19 ARGS="--only pole_base,collet_nut"`.
That skips the print plates; plain `make POLE_D=19` also writes
`plates/plate_2_kit_d19.3mf` with them in it. To keep a pole size for every
build, set `pole.diameter` in `params.toml` instead.

`make` only builds again when `params.toml`, the code, `POLE_D` or `ARGS`
changed since the last successful build; otherwise it just says `out/ is up
to date`. `make clean` deletes `out/`, so the next `make` starts over.

## Parameters

Edit [`params.toml`](params.toml) and run `make`, or override single values:

```sh
make ARGS="--set phone.width_max=90 --set brush.handle_width=25"
```

| Parameter | Default | Meaning |
|---|---|---|
| `pole.diameter` | 25 | Outside diameter of the pole end, 10 to 60 mm. The collet takes up poles about 1.5 mm thinner to 0.5 mm thicker than this. |
| `phone.width_min` / `width_max` | 58 / 84 | Phone width range, case on. |
| `phone.thickness_max` | 13 | Thickest phone, case on. |
| `phone.lugs` | `both` | `both` gives one cradle for landscape and portrait; `landscape` or `portrait` alone gives a smaller part. |
| `brush.handle_width` / `handle_thickness` | 22 / 13 | Largest cross-section of the brush handle where it is gripped. The screws take up to 10 mm of slack in thickness. |
| `brush.grip_length` | 55 | How much handle goes into the holder. |
| `painter.thread_diameter` / `thread_pitch` | 19.05 / 5.08 | The painter's pole tip's thread: 3/4"-5 Acme on US poles. |
| `painter.clearance` | 0.4 | Gap in the painter's pole thread. Tune with `fit_test_painter`. |
| `stick.tube_diameter` | 20 | Stick clip's top section, just below the clip head. A guess: measure yours. |
| `stick.head_width` | 40 | Widest the clip head gets across. Also a guess. |
| `fit.thread_clearance` | 0.35 | Radial gap in all threads. Tune with the fit test. |
| `printer.bed_x` / `bed_y` / `bed_z`, `printer.nozzle` | 250 / 210 / 210, 0.6 | Your printer's bed and nozzle, for the print plates only (an Original Prusa MK3S). |

The file lists the rest (clearances, jaw width, preview phone). Values
outside the supported ranges are rejected with a message, not built wrong.

## How it works

![print plate](docs/preview_print_plate.png)

**Pole clamp** (`pole_base`, `collet_nut`). The pole end goes 40 mm or more
into a socket and stops against its closed end, so pushing on the pole pushes
straight on the mount. The lower part of the socket is slit into fingers; a
large nut screws up the outside and its internal cone squeezes the fingers
onto the pole, like a cable gland. Wall thickness, thread, finger count and
depth are all derived from the pole diameter.

![section](docs/preview_collet_section.png)

**Tilt joint** (`tilt_bolt`, `tilt_knob`). The base ends in an ear, each head
in a lug. Their faces carry 24 radial teeth, so a head locks positively every
15 degrees and cannot creep under load. Back the knob off two millimetres,
re-index, tighten. The bolt is a flat bar with thread on two sides: it prints
lying down, with its layers running along its length, which is the strong
direction for a part in tension.

**Phone cradle** (`phone_frame`, `phone_jaw`, `phone_screw`). A C-shaped
frame with one fixed and one screw-driven jaw grips the phone by its two long
edges. The jaws are V grooves: they centre the phone whatever its thickness,
touch only the corners of its edges (not the side buttons), and reach about
3 mm over the screen along 36 mm of each edge. The moving jaw
wraps the frame's spine and hooks under it, and is captive on the screw, so
it follows the screw both ways and cannot fall off. The frame has two lugs:

- *landscape*: the lug below the fixed jaw; the phone sits level above the
  pole. Put the camera end on the side away from the other (portrait) lug.
- *portrait*: the lug behind the spine; the phone stands upright in front of
  the pole.

**Brush holder** (`brush_holder`, 2 x `brush_screw`). The handle slides into
a closed-bottom sleeve, bristles facing away from the two thumbscrews. The
screws come in through the back wall, where they stay off the rock, and
press the handle's broad back face against a row of barbs on the front
wall. So the handle sits tight in the direction scrubbing pushes it, and
cannot work its way out.

### Painter's pole

![painter's pole](docs/preview_painter.png)

**Painter's pole base** (`painter_base`, and one more `brush_screw`). In
place of the pole clamp: the same ear, on a socket that screws onto the
threaded tip of a painter's extension pole. US poles and roller frames share
one thread, 3/4"-5 Acme (19 mm across, 5 turns per inch), which Wooster,
Purdy, Shur-Line and Mr. LongArm poles and most others have. A true Acme
flank is too flat to print, so the socket copies it only on the flank that
carries the load and makes the other 45 degrees; the socket's thread then
reaches 1.2 mm into the tip's (a full one would be 2.5), over 25 mm.

The thread alone is not enough for the brush. Scrubbing sideways twists the
head about the pole (40 N at the bristles of a brush tilted 30 degrees is
about 3 N m), which is about what a hand-tight thread holds, and scrubbing
back and forth turns it one way and then the other, so it works loose or at
least wobbles. So once the base is screwed home, a thumbscrew through the
side of the socket pinches the tip's thread. That is friction too, not a
positive lock (a round tip has nothing to key into), but it adds to the
thread's, and the ear makes a good lever to tighten the base first. For the
phone the thread alone is plenty.

Poles that will not fit: quick-release tips with no thread (the plain Wooster
Sherlock; the Sherlock GT is threaded), and many European poles, which use
other fittings (`painter.thread_diameter` and `thread_pitch` take another
thread, as long as its flanks are similar). Some nylon tips taper toward the
shoulder; the socket then binds before it seats, which locks it just as
well.

### Stick clip

![stick clip](docs/preview_stick.png)

**Stick clip clamp** (`stick_clamp`, `stick_clamp_cap`, 2 x `stick_screw`;
a first attempt). A stick clip's head is fixed to its top section (the Beta
Stick's is riveted or pinned on), so the mount cannot take the end of the
stick as it takes a pole. This clamps the top section just below the clip
head and holds out a short stub of your pole's diameter beside it, and the
kit's `pole_base` and `collet_nut` clamp the stub as they would your pole.
The stub stands far enough off (66 mm with the defaults) that a clip head
`stick.head_width` across misses the pole base and the heads. Turn the pole
base on the stub until the clip head is behind the phone's screen, or behind
the brush; tilted away from the clip head the heads swing their full 90
degrees, and toward it as far as it lets them.

Two sizes are guesses until measured on a real stick: the top section's
outside diameter just below the head (`stick.tube_diameter`; the clamp takes
2.5 mm less to 0.5 mm more) and the head's widest dimension
(`stick.head_width`). Trango says the Beta Stick EVO's tubes have a "pole
channel" against spinning, so its top section may not be round; if so, the
clamp could key into it, which a round one cannot. The stub sits well off
the stick's axis, so scrubbing twists the clamp on the stick harder than the
collet on a pole; a strip of bicycle inner tube in the clamp grips much
better than bare plastic. A stick clip is also thinner and floppier at full
length than most painter's poles. If the clip head of your stick does come
off, the plain `pole_base` clamps its top section directly.

## Camera clearance

With the preview phone (lens 22 mm in from the corner), the nearest part of
the mount is 66 degrees off the lens axis in landscape and 67 in portrait. A
0.5x ultra-wide sees out to about 60 degrees corner to corner, so at level
the picture is clear on every lens. Tilting the phone to look down swings the
pole toward the view: it stays out of an ultra-wide picture up to about 30
degrees of tilt, out of the main lens up to about 45, and at 60 or more the
far end of the pole (and you) are in the lower part of the frame. That is
geometry, not something a mount can change. `out/report.md` has the table for
your parameters.

## Printing

Material: PETG is the default recommendation (tough, and layers bond well).
PLA works for the phone parts but is brittle for the brush in cold or sun;
ASA or nylon are fine if you have them.

**Print plates.** Open `out/plates/*.3mf` in PrusaSlicer 2.6 or newer:
every part is already on the bed, the way up it prints. Choose the
*Original Prusa i3 MK3S & MK3S+ 0.6 nozzle* printer, any print profile and
your PETG, and slice. Each part carries the settings below (and its brim),
so the print profile only sets speeds and the like.

- `plate_1_fit_tests.3mf`: the [test pieces](#test-pieces-first) with the
  real parts they are tried with. Print it first: about 4.5 h and 69 g.
- `plate_2_kit_d25.3mf` (for your pole diameter): the whole kit, about 15 h
  and 245 g. A pole thicker than about 45 mm makes the clamp too big to
  share the bed, and the kit goes on two plates.
- `plate_3_painter.3mf`: the painter's pole base and its lock screw, about
  2.75 h and 42 g.
- `plate_4_stick_d25.3mf`: the stick clip clamp, its cap and two screws,
  about 6.5 h and 104 g. It goes with the kit's pole base.

Times and weights are PrusaSlicer's estimates for Prusament PETG. For
another printer, set `[printer]` in `params.toml` and rebuild.

Settings for all parts, with a 0.6 mm nozzle: 0.2 mm layers, **3 walls
(about 2 mm), 40% infill**, 5 top and bottom layers. No part needs supports.
With a 0.4 mm nozzle use 4 to 5 walls. Keep to 0.2 mm layers (0.25 at most)
even though the nozzle could lay thicker ones: the 45 degree threads are
only 1.2 mm deep and the joint teeth under 2 mm tall, and thicker layers turn
them into coarse steps. At 0.6 mm the jaws' grip ridges (0.6 mm wide) may
print faintly or not at all; the jaws hold the phone without them.

| Part | Way up | Notes |
|---|---|---|
| `pole_base` | upside down, ear on the bed | Tall on a small footprint: use an 8 mm brim. |
| `collet_nut` | threaded end down | |
| `tilt_bolt` | lying on a flat | |
| `tilt_knob` | flat | |
| `phone_frame` | on its side | 177 x 59 mm footprint with both lugs (137 mm with `lugs = "portrait"`). Layers run along the clamp, which is what makes it stiff. |
| `phone_jaw` | on its back, groove up | |
| `phone_screw`, `brush_screw` | standing on the knob | Brim helps the tall phone screw. |
| `brush_holder` | lug side down | The sleeve roof is a 14 mm bridge. The screw holes print sideways, like the phone tower's. |
| `painter_base` | upside down, ear on the bed | Like the pole base: 8 mm brim. |
| `stick_clamp`, `stick_clamp_cap` | standing on the flat bottom | The screw holes print sideways, like the phone tower's. |
| `stick_screw` | standing on its knob | 5 mm brim. |

The STL files are already in these orientations. One full kit is about
260 cm3 of solid volume, roughly 250 g of PETG at the settings above.

### Test pieces first

Five small test pieces try each fit with the real parts that go in it. Each
prints the way the part it copies does, and none depends on the pole, so
they can be printed before you measure it. Plate 1 holds them all, with the
real parts they are tried with. Print them at the layer height you will use
for the real parts (0.2 mm, which the plate sets): thicker layers make
threads and teeth rougher and tighter, so a test at 0.3 mm says little about
parts at 0.2. They test fit, not strength, so plate 1 leaves walls and
infill to your profile; the kit plate prints the real parts at full
strength.
`out/preview_fit_tests.png` shows the two bigger ones put together. After
changing a setting, rebuild and reprint the test piece.

- **`fit_test_nut` with one `brush_screw`.** The screw runs in by hand with
  slight drag. Binding: raise `fit.thread_clearance` by 0.05. Rattling: lower
  it.
- **`tilt_knob` on `tilt_bolt`.** The knob runs the whole length of the bolt.
  The bolt prints lying down, so its thread is rougher than the screws'. If
  only this pair binds, run the knob on and off a few times or file the
  bolt's underside, since `fit.thread_clearance` changes every thread.
- **`fit_test_cradle`** (the screw end of `phone_frame`) **with `phone_jaw`
  and `phone_screw`.** The screw turns freely in the tower, the jaw drops on
  at the gap next to the tower, slides along the spine without binding or
  rocking, and follows the screw both ways. Screw binds: raise
  `fit.thread_clearance`. Jaw binds: raise `fit.slide_clearance` by 0.05;
  jaw rocks: lower it. The brush holder's screw holes are made like the
  tower's, so this tests them too.
- **`fit_test_ear`** (the ear of `pole_base`) **and `fit_test_lug` on
  `tilt_bolt` and `tilt_knob`.** The bolt passes through both holes and its
  head drops into the pocket; the teeth seat fully, and with the knob hand
  tight the lever cannot be forced over a tooth. Bolt tight in a hole: raise
  `fit.hole_clearance`. Head or teeth do not seat: trim any first-layer lip
  off the bolt head and the ear's toothed face. The ear stands on a narrow
  edge like the base, so it needs a brim (plate 1 has one).
- **`fit_test_painter`** (a ring with the painter's pole base's thread) **on
  your painter's pole.** It runs down the tip by hand, snug but not
  binding, and does not rock much. Binding: raise `painter.clearance` by
  0.1. Loose: lower it. It prints the way up the base does, so screw it on
  from the side that was on top.

## Assembly

1. **Base.** Push the tilt bolt through the ear from the pocket side so its
   flat head drops into the pocket.
2. **Phone cradle.** Screw `phone_screw` through the tower from outside
   until its tip shows inside. Drop the jaw onto the spine in the gap next to
   the tower so its slot goes over the screw tip, then turn the screw to draw
   the jaw onto the spine.
3. **Brush holder.** Start the two thumbscrews in their bosses, slide the
   handle in with its bristles facing away from them, tighten both.
4. **Head on base.** Put the head's lug over the bolt against the ear's
   teeth at the angle you want and tighten the knob.
5. **On the pole.** Slip the nut onto the pole (thread end up), push the pole
   into the socket until it stops, tighten the nut by hand.
6. **Painter's pole, instead.** Screw `painter_base` onto the pole tip by its
   ear until it seats, firmly. Turn a `brush_screw` into the boss on its side
   until it pinches the tip. Then the head, as in step 4.
7. **Stick clip, instead.** Put `pole_base` and its nut on the stub of
   `stick_clamp` as on a pole (step 5). Hold the clamp against the stick's top
   section just below the clip head, put the cap on the other side, and run
   the two `stick_screw`s through the cap into the clamp, tight. Turn the pole
   base on the stub until the clip head is behind the phone's screen or the
   brush.

## Using it

- **Phone.** Open the jaw, seat one phone edge in the fixed jaw, close the
  screw until the phone is firm. Keep the jaws off the side buttons. Start
  your video or auto-capture app before raising the pole. The frame has a
  hole next to the tower: tie a cord from it to the phone case as a backup.
- **Portrait tilt.** With the jaws near the middle of the phone it tilts
  freely to look down. To look up, slide the phone up in the jaws first so
  its lower end clears the base.
- **Brush.** 30 degrees of tilt toward the bristles suits holds above you;
  0 degrees turns the brush into an extension of the pole.
- **Twisting.** A collet on a smooth round pole resists twisting by friction
  only. Hard sideways scrubbing with a tilted brush can turn the mount on the
  pole. If it does, wrap one turn of cloth tape round the pole end. On a
  painter's pole, tighten the base on the tip again, then its lock screw.

## What was checked, and what was not

`make` runs these on every build and fails if any does not hold;
`make test` runs them over the parameter range (about five minutes).

- Every part is a single watertight solid, and the STL written is that mesh.
- Every part prints unsupported in its stated orientation: no overhang
  steeper than 45 degrees apart from the underside of the lying bolt's
  thread, and no bridge longer than 30 mm.
- Assembled, no part passes through another, in landscape, portrait and
  brush configurations, or in the test pieces put together. This includes
  every thread (they are modelled in phase) and the joint teeth.
- The clamp runs clear from the narrowest to the widest phone and at its
  assembly position; the heads swing through plus and minus 90 degrees.
- The camera's view is clear of mount and pole at level.
- The pole clamp builds and passes the above for poles from 10 to 60 mm.
- The painter's pole base fits a basic 3/4"-5 Acme tip with the clearance
  set (and hits one moved or grown by more), its lock screw meets the tip,
  and the heads clear it over their whole tilt range.
- On the stick clamp, a stand-in clip head (a cylinder `stick.head_width`
  across) and the stick miss the pole base and every head, level and tilted
  away from the clip head.

Not checked, because it needs a print: actual thread and sliding fits on
your printer, grip on your pole, stiffness and strength. Nor how real
painter's pole tips vary from the basic thread (they are molded or rolled,
to no published tolerance), nor any real stick clip. The wall and
section sizes come from simple beam estimates (a 40 N scrub load at the
bristles, aiming for stresses around a quarter of PETG's layer-bond strength
before stress concentrations); they are not a substitute for trying it.

## Layout

```
params.toml          what you edit
setup.sh, Makefile   toolchain setup and build entry points
polemount/
  params.py          parameter definitions, ranges, loading
  threads.py         printable 45-degree threads
  joint.py           tilt joint teeth, bolt, knob, thumbscrews
  base.py            pole socket, collet nut
  phone.py           cradle frame, jaw, clamp screw
  brush.py           brush holder
  painter.py         painter's pole base (Acme-thread socket)
  stick.py           stick clip clamp and its stub
  assembly.py        parts placed as in use, print orientations
  checks.py          camera measurements (interference, mesh and overhang: cad-build)
  verify.py          the check list run on each build
  plates.py          print plates: layout and per-part slicer settings
  render.py          picture colours (the renderer is cad-render)
  build.py           command line
tests/               pytest suite
docs/                pictures used on this page (default parameters)
```
