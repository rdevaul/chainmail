module chainmail_glove

# =============================================================================
#  A chainmail glove, printed closed, flat, and in one piece
#
#  The fabric is European 4-in-1: every ring passes through four others.  The
#  glove is two sheets of it, palm and back, stacked with a one-or-two-layer
#  gap and mirrored about the plane between them, so the lowest point of every
#  upper ring sits exactly over the crown of the ring below it.
#
#    * Inside the outline a small snap tab joins the two.  It is the only
#      support the upper sheet needs, and it breaks when the glove is opened.
#    * Along the outline the same two rings are joined for good by a neck.
#      That double ring is linked into both sheets, so it closes the edge.
#    * At the hem nothing is joined, and that is where the hand goes in.
#
#  Every lower ring stands on a thin base sheet, on a thin
#  ridge that runs along the whole row.  The sheet is solid, so the first layer
#  is plain side-by-side lines that hold the bed, and it peels off afterwards.  Nothing
#  is printed in mid-air, and the slicer's own supports stay off.
#
#  Axes: x across the hand (thumb at low x), y from hem to fingertips, z up.
#  Rows of rings run along the fingers.  Neighbouring rows lean opposite ways
#  and are printed bunched up, which is why the glove stretches round the hand:
#  sizes are set by how far the rows may open over a knuckle (`stretch`).
#
#      python -m yapcad.dsl check glove.dsl
#      python tools/build.py --out build            # STL, checks and preview
#
#  All lengths are millimetres.
# =============================================================================

# ---- The weave --------------------------------------------------------------

# How far each ring leans up from the bed, in degrees.  The two formulas below
# are fitted at this angle; change them together (see docs/weave.md).
command lean() -> float:
    emit 40.0

# The smallest inside diameter that leaves `gap` between all the wires.
command ring_inside(wire: float, gap: float) -> float:
    emit 3.15 * wire + 4.25 * gap

# Radius of the ring's centreline.
command ring_radius(wire: float, gap: float) -> float:
    emit (ring_inside(wire, gap) + wire) / 2.0

# Spacing of rings along a row: they lie in one plane, edge to edge.
command ring_pitch(wire: float, gap: float) -> float:
    emit 2.0 * ring_radius(wire, gap) + wire + gap

# Spacing of rows as printed, which is as tight as `gap` allows.
command row_pitch(wire: float, gap: float) -> float:
    emit 0.59 * ring_radius(wire, gap)

# Height of one sheet, before the foot is trimmed.
command sheet_height(wire: float, gap: float) -> float:
    emit 2.0 * ring_radius(wire, gap) * sin(radians(lean())) + wire

# How far the rows can open, as a multiple of row_pitch, before every ring is
# pulled tight.  Fitted to a sweep of ring angle and spacing (docs/weave.md).
# Pushed together instead, they close to about 0.76.
command taut_stretch(wire: float, gap: float) -> float:
    emit 1.19 + 0.93 * gap / wire

# ---- Sizing -----------------------------------------------------------------

# Length round the middle of the mail when it is opened over `girth`: it stands
# about 0.66 of a ring radius off the skin.
command tube_midline(girth: float, wire: float, gap: float) -> float:
    emit girth + 2.0 * pi() * 0.66 * ring_radius(wire, gap)

# Rows from fold to fold for a tube that opens no further than `stretch` going
# over `girth`.  Always odd, so the folds on both edges lean
# outward and the edge wraps the finger.
command tube_rows(girth: float, stretch: float, wire: float, gap: float) -> int:
    let half: float = tube_midline(girth, wire, gap) / (2.0 * row_pitch(wire, gap) * stretch)
    emit 2 * ceil((half - 1.0) / 2.0) + 1

command nearest_even(v: float) -> int:
    emit 2 * round(v / 2.0)

# First (left) fold row of each finger: thumb, index, middle, ring, little.
# Two fold rows need two empty rows between them to clear each other.
command finger_starts(rows: list<int>) -> list<int>:
    let starts: list<int> = []
    let at: int = 0
    for n in rows:
        starts = append(starts, at)
        at = at + n + 3
    emit starts

# Height of the fingertip outline at `off` from the finger's centreline.
command tip_line(tip: float, half: float, off: float) -> float:
    let q: float = off / half
    emit tip - 0.7 * half * (1.0 - sqrt(max(1.0 - q * q, 0.0)))

# How far to the side of the thumb crotch the edge must stay, `drop` below it.
# Rows open by `stretch` across the hand and not at all along it, so the points
# `reach` from the crotch when worn lie on an ellipse in the flat pattern.  Past
# its steep part the edge leaves on a tangent, 2 across for 1 down, so that the
# thumb slides into its pad instead of catching on a shelf.
command pad_edge(drop: float, reach: float, stretch: float) -> float:
    let side: float = reach / stretch
    let tangent: float = sqrt(side * side + 4.0 * reach * reach)
    if drop > 2.0 * reach * reach / tangent:
        emit tangent - 2.0 * drop
    emit side * sqrt(1.0 - drop * drop / (reach * reach))

# ---- The pattern ------------------------------------------------------------
# One entry per ring site: [row, position, 1 for mail or 2 for a fold].

command glove_sites(rows: list<int>, tips: list<float>, crotch: float,
                    thumb_crotch: float, little_drop: float, cuff: float,
                    cuff_rows: int, thumb_reach: float, stretch: float,
                    wire: float, gap: float) -> list<list<int>>:
    let px: float = ring_pitch(wire, gap)
    let py: float = row_pitch(wire, gap)
    let starts: list<int> = finger_starts(rows)
    let last: int = starts[4] + rows[4]
    # Taper to the wrist, most of it on the thumb side.
    let lose: int = last - cuff_rows
    let cuff_left: int = nearest_even(0.68 * lose)
    let cuff_right: int = cuff_left + cuff_rows
    # Row of the thumb crotch, midway between the thumb and the index finger.
    let fork: float = rows[0] + 1.5
    let top: float = max(tips[0], tips[1], tips[2], tips[3], tips[4])
    let count: int = ceil(top / px) + 2

    # Is there mail here?  grid[row + 1][position + 1], with a border of 0.
    let grid: list<list<int>> = []
    for jj in range(last + 3):
        let j: int = jj - 1
        let shift: float = 0.5 if j % 2 != 0 else 0.0
        let line: list<int> = []
        for ii in range(count + 2):
            let y: float = (ii - 1 + shift) * px
            let on: int = 0
            if y >= 0.0:
                # The palm, from the hem to the finger crotches.
                let left: int = starts[1]
                if y <= thumb_crotch:
                    let t: float = min(max((y - cuff) / (thumb_crotch - cuff), 0.0), 1.0)
                    left = nearest_even(cuff_left * (1.0 - t))
                    # Keep the edge clear of the thumb's base, then ease into
                    # the cuff.
                    let out: float = pad_edge(thumb_crotch - y, thumb_reach, stretch)
                    left = min(left, 2 * floor((fork - out / py) / 2.0))
                    left = max(left, 0)
                let s: float = min(max((y - cuff) / (0.85 * crotch - cuff), 0.0), 1.0)
                let right: int = nearest_even(cuff_right + (last - cuff_right) * s - 1.0) + 1
                let ceiling: float = crotch
                if j >= starts[4] - 1:
                    ceiling = crotch - little_drop
                if j > left and j < right and y <= ceiling:
                    on = 1
                # The fingers.
                for f in range(5):
                    let from_y: float = thumb_crotch if f == 0 else ceiling
                    if j > starts[f] and j < starts[f] + rows[f] and y > from_y:
                        let half: float = rows[f] * py / 2.0
                        let off: float = (j - starts[f]) * py - half
                        if y <= tip_line(tips[f], half, off):
                            on = 1
            line = append(line, on)
        grid = append(grid, line)

    # A site just outside the mail that touches it becomes a fold.
    let sites: list<list<int>> = []
    for j in range(last + 1):
        let up: int = 1 if j % 2 != 0 else 0
        for i in range(count):
            if grid[j + 1][i + 1] == 1:
                sites = append(sites, [j, i, 1])
            elif (grid[j][i + up] + grid[j][i + up + 1]
                  + grid[j + 2][i + up] + grid[j + 2][i + up + 1]) > 0:
                sites = append(sites, [j, i, 2])
    emit sites

# ---- The rings --------------------------------------------------------------

# Room between the base sheet and the rings: one layer.
command base_gap() -> float:
    emit 0.2

# (box() is centred on the origin.)  One site's worth of printing: a lower ring with a flat foot, the mirrored
# ring above it, and the tab (kind 1) or neck (kind 2) between them.  `side` is
# +1 when the lower ring leans up towards +x.  With a base sheet the pair stands
# base + base_gap() up, on one of the sheet's ridges.
command ring_pair(kind: int, side: float, wire: float, gap: float, foot: float,
                  tab: float, base: float) -> solid:
    let pair: solid = bare_pair(kind, side, wire, gap, foot, tab)
    if base <= 0.0:
        emit pair
    emit translate(pair, 0.0, 0.0, base + base_gap())

command bare_pair(kind: int, side: float, wire: float, gap: float, foot: float,
                  tab: float) -> solid:
    let r: float = ring_radius(wire, gap)
    let w: float = wire / 2.0
    let h: float = sheet_height(wire, gap)
    let mid: float = h - foot + gap / 2.0
    let lower: solid = translate(rotate(torus(r, w), 0.0, 0.0 - side * lean(), 0.0),
                                 0.0, 0.0, h / 2.0 - foot)
    lower = intersection(lower, translate(box(4.0 * r, 4.0 * r, 2.0 * h), 0.0, 0.0, h))
    let upper: solid = translate(rotate(torus(r, w), 0.0, side * lean(), 0.0),
                                 0.0, 0.0, mid + gap / 2.0 + h / 2.0)
    let crown: float = side * r * cos(radians(lean()))
    if kind == 2:
        # As long as it can be: folds three rows apart, as on either side of a
        # gap between fingers, have crowns almost in line, half a pitch along.
        let reach: float = ring_pitch(wire, gap) / 4.0 - gap / 2.0 - 0.75 * wire
        let neck: solid = capsule(point(crown, 0.0 - reach, mid),
                                  point(crown, reach, mid), 0.65 * wire)
        emit smooth_union(union(lower, upper), neck, 0.3 * wire)
    if tab <= 0.0:
        emit compound(lower, upper)
    emit union(lower, upper, translate(box(tab, 4.0 * tab, gap + 0.5 * wire),
                                       crown, 0.0, mid))

# The base sheet: a tile under each foot, wide enough to run into its
# neighbours.  Each is [centre x, centre y, width, length].
command base_tiles(sites: list<list<int>>, wire: float, gap: float) -> list<list<float>>:
    let px: float = ring_pitch(wire, gap)
    let py: float = row_pitch(wire, gap)
    let heel: float = ring_radius(wire, gap) * cos(radians(lean()))
    let tiles: list<list<float>> = []
    for s in sites:
        let odd: float = 1.0 if s[0] % 2 != 0 else 0.0
        tiles = append(tiles, [s[0] * py + heel * (1.0 - 2.0 * odd),
                               (s[1] + 0.5 * odd) * px, 3.0 * py, 1.2 * px])
    emit tiles

# Length left open under the middle of each foot.  More makes the sheet easier
# to peel, less holds the rings better while they print.  At 2.0 a finger printed
# but the sheet was stubborn.
command base_notch() -> float:
    emit 2.6

# The ridges on the sheet.  They run from foot to foot along a row and stop short
# under the middle of each, so that a ring pair is held by both ends of its foot,
# on about a third of the area of its wire, and lets go before the ring breaks.
command base_ridges(sites: list<list<int>>, wire: float, gap: float) -> list<list<float>>:
    let notch: float = base_notch()
    let half: float = 1.05 * ring_pitch(wire, gap) / 2.0
    let off: float = (half + notch / 2.0) / 2.0
    let ridges: list<list<float>> = []
    for t in base_tiles(sites, wire, gap):
        ridges = append(ridges, [t[0], t[1] - off, 0.6, half - notch / 2.0])
        ridges = append(ridges, [t[0], t[1] + off, 0.6, half - notch / 2.0])
    emit ridges

command lay_rings(sites: list<list<int>>, wire: float, gap: float, foot: float,
                  tab: float, base: float) -> solid:
    let px: float = ring_pitch(wire, gap)
    let py: float = row_pitch(wire, gap)
    let mail_even: solid = ring_pair(1, -1.0, wire, gap, foot, tab, base)
    let mail_odd: solid = ring_pair(1, 1.0, wire, gap, foot, tab, base)
    let fold_even: solid = ring_pair(2, -1.0, wire, gap, foot, tab, base)
    let fold_odd: solid = ring_pair(2, 1.0, wire, gap, foot, tab, base)
    let rings: list<solid> = []
    for s in sites:
        let x: float = s[0] * py
        let y: float = s[1] * px
        if s[0] % 2 == 0:
            rings = append(rings, translate(mail_even if s[2] == 1 else fold_even, x, y, 0.0))
        else:
            rings = append(rings, translate(mail_odd if s[2] == 1 else fold_odd,
                                            x, y + px / 2.0, 0.0))
    if base > 0.0:
        for t in base_tiles(sites, wire, gap):
            rings = append(rings, translate(box(t[2], t[3], base), t[0], t[1], base / 2.0))
        let high: float = base_gap() + 0.05
        for t in base_ridges(sites, wire, gap):
            rings = append(rings, translate(box(t[2], t[3], high + 0.2), t[0], t[1],
                                            base + high / 2.0 - 0.1))
    emit union_all(rings)

# ---- What to build ----------------------------------------------------------

# The ring sites of the glove, for tools that want the pattern and not the
# solid.  Same parameters as MAKE_GLOVE.
command GLOVE_SITES(
    thumb_girth: float = 72.0, index_girth: float = 68.0,
    middle_girth: float = 68.0, ring_girth: float = 63.0,
    little_girth: float = 55.0,
    thumb_length: float = 60.0, index_length: float = 74.0,
    middle_length: float = 82.0, ring_length: float = 76.0,
    little_length: float = 60.0,
    palm_length: float = 108.0, thumb_base: float = 62.0,
    hand_girth: float = 255.0, little_drop: float = 8.0,
    cuff_length: float = 30.0, tip_ease: float = 4.0,
    stretch: float = 1.34, cuff_stretch: float = 1.34,
    thumb_pad: float = 1.05,
    wire: float = 1.6, gap: float = 0.4
) -> list<list<int>>:
    require wire >= 1.2 and gap >= 0.25
    require stretch >= 1.0 and stretch <= 0.96 * taut_stretch(wire, gap)
    require cuff_stretch >= 1.0 and cuff_stretch <= 0.96 * taut_stretch(wire, gap)
    require thumb_base > 0.0 and thumb_base < palm_length
    let rows: list<int> = [tube_rows(thumb_girth, stretch, wire, gap),
                           tube_rows(index_girth, stretch, wire, gap),
                           tube_rows(middle_girth, stretch, wire, gap),
                           tube_rows(ring_girth, stretch, wire, gap),
                           tube_rows(little_girth, stretch, wire, gap)]
    let crotch: float = cuff_length + palm_length
    let thumb_crotch: float = cuff_length + thumb_base
    let tips: list<float> = [thumb_crotch + thumb_length + tip_ease,
                             crotch + index_length + tip_ease,
                             crotch + middle_length + tip_ease,
                             crotch + ring_length + tip_ease,
                             crotch - little_drop + little_length + tip_ease]
    emit glove_sites(rows, tips, crotch, thumb_crotch, little_drop, cuff_length,
                     tube_rows(hand_girth, cuff_stretch, wire, gap),
                     thumb_pad * tube_midline(thumb_girth, wire, gap) / 2.0,
                     stretch, wire, gap)

# The glove.  Girths are taken round the widest knuckle of each finger; lengths
# from the finger's base crease to its tip; palm_length from the wrist crease to
# the base of the middle finger; thumb_base from the wrist crease to the thumb
# crotch; hand_girth round the hand at its widest with the thumb folded in.
command MAKE_GLOVE(
    thumb_girth: float = 72.0, index_girth: float = 68.0,
    middle_girth: float = 68.0, ring_girth: float = 63.0,
    little_girth: float = 55.0,
    thumb_length: float = 60.0, index_length: float = 74.0,
    middle_length: float = 82.0, ring_length: float = 76.0,
    little_length: float = 60.0,
    palm_length: float = 108.0, thumb_base: float = 62.0,
    hand_girth: float = 255.0, little_drop: float = 8.0,
    cuff_length: float = 30.0, tip_ease: float = 4.0,
    stretch: float = 1.34, cuff_stretch: float = 1.34,
    thumb_pad: float = 1.05,
    wire: float = 1.6, gap: float = 0.4, foot: float = 0.3, tab: float = 0.6,
    base: float = 0.4
) -> solid:
    let sites: list<list<int>> = GLOVE_SITES(
        thumb_girth, index_girth, middle_girth, ring_girth, little_girth,
        thumb_length, index_length, middle_length, ring_length, little_length,
        palm_length, thumb_base, hand_girth, little_drop, cuff_length,
        tip_ease, stretch, cuff_stretch, thumb_pad, wire, gap)
    emit lay_rings(sites, wire, gap, foot, tab, base)

# One finger with an open end, to print first.  It checks the bed grip, that the
# rings come free, that the tabs snap, and that the finger fits.
command FINGER_SITES(girth: float = 68.0, length: float = 50.0,
                     stretch: float = 1.34, wire: float = 1.6,
                     gap: float = 0.4) -> list<list<int>>:
    require stretch >= 1.0 and stretch <= 0.96 * taut_stretch(wire, gap)
    let px: float = ring_pitch(wire, gap)
    let py: float = row_pitch(wire, gap)
    let rows: int = tube_rows(girth, stretch, wire, gap)
    let half: float = rows * py / 2.0
    let count: int = ceil(length / px) + 2
    let sites: list<list<int>> = []
    for j in range(rows + 1):
        let shift: float = 0.5 if j % 2 != 0 else 0.0
        for i in range(count):
            if finger_on(j, i, rows, length, px, half, py) == 1:
                sites = append(sites, [j, i, 1])
            else:
                let up: int = 1 if j % 2 != 0 else 0
                if (finger_on(j - 1, i + up - 1, rows, length, px, half, py)
                    + finger_on(j - 1, i + up, rows, length, px, half, py)
                    + finger_on(j + 1, i + up - 1, rows, length, px, half, py)
                    + finger_on(j + 1, i + up, rows, length, px, half, py)) > 0:
                    sites = append(sites, [j, i, 2])
    emit sites

command finger_on(j: int, i: int, rows: int, length: float, px: float,
                  half: float, py: float) -> int:
    let y: float = (i + (0.5 if j % 2 != 0 else 0.0)) * px
    if i < 0 or j <= 0 or j >= rows:
        emit 0
    emit 1 if y <= tip_line(length, half, j * py - half) else 0

command MAKE_TEST_FINGER(girth: float = 68.0, length: float = 50.0,
                         stretch: float = 1.34, wire: float = 1.6,
                         gap: float = 0.4, foot: float = 0.3,
                         tab: float = 0.6, base: float = 0.4) -> solid:
    emit lay_rings(FINGER_SITES(girth, length, stretch, wire, gap),
                   wire, gap, foot, tab, base)
