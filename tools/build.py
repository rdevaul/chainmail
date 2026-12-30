"""Build the glove (or the test finger): STL, checks and a preview.

    python tools/build.py [--command MAKE_GLOVE|MAKE_TEST_FINGER]
                          [--param NAME=VALUE ...] [--measurements hand.json]
                          [--out DIR] [--name NAME] [--cell MM] [--preview]

Every ring pair in the design is one of four shapes, set down on a lattice.  So
each shape is meshed once from its yapCAD field and copied to its sites, which
takes seconds where contouring the whole glove would take hours.  The copies
never touch, so together they are the same solid; to prove it, points on
the finished STL are checked against the field of the whole design.

Needs yapCAD 1.2 or later, numpy, scipy and trimesh.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import fast_simplification
import manifold3d
import numpy as np
import trimesh
from shapely.geometry import box
from shapely.ops import unary_union
from yapcad.dsl import compile_and_run
from yapcad.render.api import as_parts
from yapcad.sdf import to_solid
from yapcad.sdf.evaluate import evaluate

sys.path.insert(0, str(Path(__file__).parent))
import check  # noqa: E402

DSL = Path(__file__).resolve().parent.parent / "glove.dsl"
SITES = {"MAKE_GLOVE": "GLOVE_SITES", "MAKE_TEST_FINGER": "FINGER_SITES"}
TRIANGLES = 1400                 # per pair of rings
RING_ONLY = ("foot", "tab", "base")


def run(command, params):
    res = compile_and_run(DSL.read_text(), command, params,
                          representation="sdf", sdf_mesh=False,
                          source_path=str(DSL))
    if not res.success:
        sys.exit(f"{command}: {res.error_message}")
    return res.geometry


def node_of(solid):
    return as_parts(solid)[0].node


def fit(params, wg, py, sites, pos):
    """How far each tube has to open over the girth it was sized for."""
    r, taut = run("ring_radius", wg), run("taut_stretch", wg)
    girths = {"thumb": 72.0, "index": 68.0, "middle": 68.0, "ring": 63.0,
              "little": 55.0, "hand": 255.0}           # the defaults in glove.dsl
    for part, default in girths.items():
        girth = params.get(f"{part}_girth", default)
        limit = params.get("cuff_stretch" if part == "hand" else "stretch", 1.34)
        rows = run("tube_rows", dict(wg, girth=girth, stretch=limit))
        need = (girth + 2 * np.pi * 0.66 * r) / (2 * rows * py)
        print(f"  {part:6s} {girth:5.0f} mm: {rows} rows, opens {need:.2f}x "
              f"of {taut:.2f}x")
        if part == "thumb":
            thumb, thumb_rows, across = girth, rows, limit

    # The thumb also has to fit where it leaves the hand: from its crotch to
    # the nearest point on the glove's outer edge, opened as far as allowed.
    crotch = params.get("cuff_length", 30.0) + params.get("thumb_base", 62.0)
    fold = sites[:, 2] == 2
    fork = fold & (sites[:, 0] >= thumb_rows) & (sites[:, 0] <= thumb_rows + 3)
    fork = pos[fork & (pos[:, 1] > crotch - 12)]
    fork = fork[fork[:, 1] < fork[:, 1].min() + 6]
    edge = pos[fold & (pos[:, 0] < fork[:, 0].min() - 15) & (pos[:, 1] < crotch)]
    gap = edge[None] - fork[:, None]
    flat = np.linalg.norm(gap, axis=2).min()
    worn = np.linalg.norm(gap * (across, 1.0), axis=2).min()
    half = (thumb + 2 * np.pi * 0.66 * r) / 2
    return check.line("the thumb's base is wide enough", worn >= half,
                      f"{flat:.1f} mm flat, {worn:.1f} opened, {half:.1f} needed")


def ring_mesh(kind, side, ring, cell):
    solid = to_solid(node_of(run("ring_pair", dict(ring, kind=kind, side=side))),
                     cell_mm=cell, refine=False, check=False)
    from yapcad.io.stl import write_stl
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        write_stl(solid, f"{d}/ring.stl")
        mesh = trimesh.load(f"{d}/ring.stl", process=True)
    # Thin the triangles out: a glove holds over a thousand copies of these.
    # The field check below says how far that strays.
    v, f = fast_simplification.simplify(np.asarray(mesh.vertices, np.float32),
                                        np.asarray(mesh.faces, np.int32),
                                        target_count=TRIANGLES)
    mesh = trimesh.Trimesh(v, f, process=True)
    if not mesh.is_watertight:
        sys.exit("a ring did not mesh watertight; try a smaller --cell")
    return mesh


def solid_of(mesh):
    s = manifold3d.Manifold(manifold3d.Mesh(np.asarray(mesh.vertices, np.float32),
                                            np.asarray(mesh.faces, np.uint32)))
    if s.status() != manifold3d.Error.NoError:
        sys.exit(f"not a clean solid: {s.status()}")
    return s


def base_sheet(sites, wg, thick):
    """The peel-off sheet and the ridges on it, as one mesh."""
    def slab(command, z0, z1):
        tiles = run(command, dict(wg, sites=sites.tolist()))
        flat = unary_union([box(x - w / 2, y - l / 2, x + w / 2, y + l / 2)
                            for x, y, w, l in tiles])
        parts = list(getattr(flat, "geoms", [flat]))
        m = trimesh.util.concatenate(
            [trimesh.creation.extrude_polygon(p, z1 - z0) for p in parts])
        return solid_of(m).translate((0, 0, z0)), len(parts), flat.area

    sheet, pieces, area = slab("base_tiles", 0, thick)
    ridges, lines, _ = slab("base_ridges", thick - 0.1, thick + run("base_gap", {}) + 0.05)
    return sheet + ridges, pieces, lines, area


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--command", default="MAKE_GLOVE", choices=SITES)
    ap.add_argument("--param", action="append", default=[], metavar="NAME=VALUE")
    ap.add_argument("--measurements", help="JSON file of parameters")
    ap.add_argument("--out", default="build")
    ap.add_argument("--name")
    ap.add_argument("--cell", type=float, default=0.2, help="mesh cell, mm")
    ap.add_argument("--preview", action="store_true", help="also trace a PNG (minutes for a whole glove)")
    a = ap.parse_args()

    params = json.loads(Path(a.measurements).read_text()) if a.measurements else {}
    for p in a.param:
        k, v = p.split("=", 1)
        params[k] = float(v)
    params = {k: float(v) for k, v in params.items()}
    ring = {"wire": 1.6, "gap": 0.4, "foot": 0.3, "tab": 0.6, "base": 0.4}
    ring.update({k: params[k] for k in ring if k in params})

    t = time.time()
    sites = np.array(run(SITES[a.command],
                         {k: v for k, v in params.items() if k not in RING_ONLY}))
    wg = {"wire": ring["wire"], "gap": ring["gap"]}
    px, py = run("ring_pitch", wg), run("row_pitch", wg)
    pos = np.column_stack([sites[:, 0] * py,
                           (sites[:, 1] + 0.5 * (sites[:, 0] % 2)) * px])
    print(f"pattern: {len(sites)} ring pairs, {(sites[:, 2] == 1).sum()} mail, "
          f"{(sites[:, 2] == 2).sum()} fold ({time.time() - t:.1f}s)")

    model = check.Model(sites, pos, px, py, run("ring_radius", wg), run("lean", {}),
                        run("sheet_height", wg), **ring)
    ok = model.report()
    if a.command == "MAKE_GLOVE":
        ok &= fit(params, wg, py, sites, pos)

    parts, volume = [], 0.0
    for kind in (1, 2):
        for parity in (0, 1):
            here = pos[(sites[:, 2] == kind) & (sites[:, 0] % 2 == parity)]
            if not len(here):
                continue
            m = ring_mesh(kind, 1.0 if parity else -1.0, ring, a.cell)
            ok &= check.printable(m, kind, parity)
            volume += m.volume * len(here)
            for x, y in here:
                c = m.copy()
                c.apply_translation((x, y, 0.0))
                parts.append(c)
    whole = trimesh.util.concatenate(parts)
    if ring["base"] > 0:
        sheet, pieces, lines, area = base_sheet(sites, wg, ring["base"])
        ok &= check.line("base sheet is one piece", pieces == 1,
                         f"{area / 100:.0f} cm2, {ring['base']} mm thick, {lines} ridges")
        rings3 = solid_of(whole)
        hold = (rings3 ^ sheet).volume() / 0.05 / len(sites)
        wire_area = np.pi * wg["wire"] ** 2 / 4
        ok &= check.line("base holds the rings, and lets go before they break",
                         0.25 < hold / wire_area < 0.45,
                         f"about {hold:.1f} mm2 a pair, against {wire_area:.1f} of wire")
        both = rings3 + sheet
        ok &= check.line("glove and base are one solid", len(both.decompose()) == 1, "")
        volume = both.volume()
        out = both.to_mesh()
        whole = trimesh.Trimesh(out.vert_properties[:, :3], out.tri_verts, process=False)

    field = node_of(run(a.command, params))
    pick = np.random.default_rng(0).choice(len(whole.vertices),
                                           min(4000, len(whole.vertices)), False)
    probe = np.concatenate([whole.vertices[pick], whole.triangles_center[pick]])
    off = np.abs(evaluate(field, probe)).max()
    ok &= check.line("STL matches the design's field", off < 0.05 * ring["wire"], f"{off:.3f} mm off at most")

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    name = a.name or ("glove" if a.command == "MAKE_GLOVE" else "test_finger")
    whole.export(out / f"{name}.stl")
    size = whole.extents
    print(f"{out / name}.stl: {len(whole.faces)} triangles, "
          f"{size[0]:.0f} x {size[1]:.0f} x {size[2]:.1f} mm, "
          f"{volume / 1000:.0f} cm3, about {volume * 1.24 / 1000:.0f} g of PLA")
    if a.preview:
        from yapcad.render.api import image
        image(field, view=(0.35, -1, 1.5), pixels=(1100, 1100),
              path=str(out / f"{name}.png"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
