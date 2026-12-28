# Geometry of the weave

Rows run along y, the length of the fingers. A row's rings lie in one plane,
tilted 40 degrees from the bed about y, and the next row tilts the other way and
sits half a pitch along.

With wire thickness `w`, clearance `g` and centreline radius `R`:

| Quantity | Formula | At w 1.6, g 0.4 |
|---|---|---|
| Inside diameter | 3.15 w + 4.25 g | 6.74 mm |
| Ring pitch along a row | 2R + w + g | 10.34 mm |
| Row pitch as printed | 0.59 R | 2.46 mm |
| Sheet height | 2R sin 40° + w | 6.96 mm |
| Widest the rows open | 1.19 + 0.93 g/w | 1.42 x |
| Tightest they close | | about 0.76 x |

The pitch along a row is exact: rings in one plane, edge to edge. The inside
diameter and row pitch are fits to a search for the smallest ring that keeps `g`
between all wires at 40 degrees. The last two are a sweep of tilt and row spacing
at fixed ring pitch, keeping only positions where no wires overlap. They treat
the mail as an even sheet, so they are a guide to fit rather than a promise.

## Sizing

A tube that fits a girth `G` has to have a mid-line of `G + 2π(0.66 R)`, since the
mail stands off the skin by about 0.66 R when it is opened out. The number of rows
from fold to fold is the smallest odd number that gets there without opening past
`stretch`. It is odd so that the fold rows on both edges lean outward and wrap the
finger.

Width goes up two rows at a time, about 13 mm of girth when fully opened, so
the fit is a little loose more often than not.

Below its crotch the thumb is no longer a tube, but it still has to pass. Rows
open across the hand and hardly at all along it, so the points far enough from the
crotch to let the thumb through lie on an ellipse in the flat pattern: wide by
`reach / stretch`, tall by `reach`, where `reach` is half the thumb's mid-line. The
outer edge stays outside it, then runs into the cuff on a tangent.

`tools/simulate.py` tests the finger sizes with a different method. It lets every ring of a
test finger move as a rigid body in MuJoCo and swells a bar inside until the mail
locks:

| Sized for | Rows | Formula says it locks at | Simulation |
|---|---|---|---|
| 55 mm | 11 | 60 mm | 58 to 60 mm |
| 68 mm | 13 | 74 mm | 72 to 74 mm |
| 72 mm | 15 | 88 mm | 86 to 88 mm |

## Known compromises

- The palm is roomy. Each finger brings two walls of mail, and four of them side
  by side are wider than the hand. The slack gathers in folds.
- Fingers are parallel, as in a machine-knitted work glove, because the rows have
  to stay on one lattice.
- Double rings at the fingertips and crotches are rigid V shapes, and some of
  their necks face inward.
