"""Checks on the ring pattern: is it mail, is it loose, and will it print?"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

BED = (256.0, 256.0, 260.0)      # Bambu Lab X2D, main nozzle


def line(what, ok, detail=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {what}: {detail}")
    return bool(ok)


def crossings(loop, centre, normal, radius):
    """Signed crossings of a closed polyline through a disc: the linking number."""
    q = loop - centre
    h = q @ normal
    k = np.roll(h, -1)
    hit = np.nonzero((h > 0) != (k > 0))[0]
    t = h[hit] / (h[hit] - k[hit])
    at = q[hit] + t[:, None] * (np.roll(q, -1, axis=0)[hit] - q[hit])
    inside = np.linalg.norm(at, axis=1) < radius
    return int(np.sum(np.sign(k[hit] - h[hit]) * inside))


class Model:
    """Ring centrelines, rebuilt from the pattern independently of the solid."""

    def __init__(self, sites, pos, px, py, r, lean, h, wire, gap, foot, tab, base=0.0):
        self.sites, self.pos, self.px, self.py = sites, pos, px, py
        self.r, self.wire, self.gap = r, wire, gap
        th, n = np.radians(lean), 240
        a = np.linspace(0, 2 * np.pi, n, endpoint=False)
        self.loops, self.centres, self.normals, self.body = [], [], [], []
        mid = h - foot + gap / 2
        for b, ((j, _, kind), (x, y)) in enumerate(zip(sites, pos)):
            side = 1.0 if j % 2 else -1.0
            for up, z in ((1.0, h / 2 - foot), (-1.0, mid + gap / 2 + h / 2)):
                s = side * up
                c = np.array([x, y, z])
                u = np.array([np.cos(th), 0.0, s * np.sin(th)])
                self.loops.append(c + r * (np.cos(a)[:, None] * u
                                           + np.sin(a)[:, None] * np.array([0, 1.0, 0])))
                self.centres.append(c)
                self.normals.append(np.array([-s * np.sin(th), 0.0, np.cos(th)]))
                # a mail pair is two bodies once its tab is snapped; a fold is one
                self.body.append((b, up < 0 and kind == 1))
        ids = {k: i for i, k in enumerate(dict.fromkeys(self.body))}
        self.body = np.array([ids[k] for k in self.body])
        self.necks = [np.column_stack([
            np.full(25, x + (1 if j % 2 else -1) * r * np.cos(th)),
            y + np.linspace(-1.0, 1.0, 25) * (px / 4 - gap / 2 - 0.75 * wire),
            np.full(25, mid)])
            for (j, _, kind), (x, y) in zip(sites, pos) if kind == 2]

    def report(self):
        n = len(self.loops)
        centres = np.array(self.centres)
        near = cKDTree(centres).query_pairs(2 * self.r + self.wire + self.gap + 0.1,
                                            output_type="ndarray")
        near = near[self.body[near[:, 0]] != self.body[near[:, 1]]]
        links, degree = [], np.zeros(n, int)
        for p, q in near:
            if crossings(self.loops[q], centres[p], self.normals[p], self.r):
                links.append((p, q))
                degree[p] += 1
                degree[q] += 1

        # Clearance between separate bodies: wires against wires, then necks.
        pts = np.concatenate(self.loops)
        owner = np.repeat(np.arange(n), len(self.loops[0]))
        tree = cKDTree(pts)
        close = tree.query_pairs(self.wire + 1.0, output_type="ndarray")
        a, b = owner[close[:, 0]], owner[close[:, 1]]
        apart = self.body[a] != self.body[b]
        d = np.linalg.norm(pts[close[apart, 0]] - pts[close[apart, 1]], axis=1)
        free = d.min() - self.wire
        kinds = np.repeat(self.sites[:, 2], 2)
        fold_body = np.unique(self.body[np.nonzero(kinds == 2)[0]])
        for neck, body in zip(self.necks, fold_body):
            hits = {i for h in tree.query_ball_point(neck, 1.15 * self.wire + 1.5) for i in h}
            other = [i for i in hits if self.body[owner[i]] != body]
            if other:
                gap = cKDTree(neck).query(pts[other])[0].min() - 1.15 * self.wire
                free = min(free, gap)

        necks = np.concatenate(self.necks)
        whose = np.repeat(np.arange(len(self.necks)), 25)
        side = cKDTree(necks).query_pairs(1.3 * self.wire + 1.0, output_type="ndarray")
        side = side[whose[side[:, 0]] != whose[side[:, 1]]]
        if len(side):
            d = np.linalg.norm(necks[side[:, 0]] - necks[side[:, 1]], axis=1)
            free = min(free, d.min() - 1.3 * self.wire)

        links = np.array(links)
        bodies = self.body.max() + 1
        graph = coo_matrix((np.ones(len(links)),
                            (self.body[links[:, 0]], self.body[links[:, 1]])),
                           shape=(bodies, bodies))
        pieces = connected_components(graph, directed=False)[0]
        # Rings well clear of the hem must hold four others in their own sheet.
        mail = (kinds == 1) & (centres[:, 1] > 0.6 * self.px)
        size = np.ptp(pts, axis=0) + self.wire

        print(f"rings: {n} rings in {bodies} moving pieces, {len(links)} links")
        ok = line("wires stay clear of each other", free >= self.gap - 0.03,
                  f"{free:.2f} mm at the tightest, {self.gap:.2f} asked for")
        ok &= line("one fabric", pieces == 1, f"{pieces} separate piece(s)")
        ok &= line("every ring holds four others", (degree[mail] >= 4).all(),
                   f"{int((degree[mail] < 4).sum())} of {int(mail.sum())} fall short")
        ok &= line("fits the X2D bed", all(s <= m for s, m in zip(size, BED)),
                   f"{size[0]:.0f} x {size[1]:.0f} mm of {BED[0]:.0f} x {BED[1]:.0f}")
        return ok


def printable(mesh, kind, parity, layer=0.2):
    """Slice one ring pair: every island above the foot must start on
    the layer below it, so the slicer has nothing to support."""
    from shapely.ops import unary_union
    z = np.arange(mesh.bounds[0][2] + layer / 2, mesh.bounds[1][2], layer)
    below, floating, first = None, 0, 0.0
    for k, s in enumerate(mesh.section_multiplane((0, 0, 0), (0, 0, 1), z)):
        polys = [] if s is None else list(s.polygons_full)
        if k == 0:
            first = sum(p.area for p in polys)
        else:
            floating += sum(not p.intersects(below) for p in polys)
        below = unary_union(polys)
    what = f"{'fold' if kind == 2 else 'mail'} pair, row {'odd' if parity else 'even'}"
    return line(f"{what} prints unsupported", floating == 0 and first > 0,
                f"{floating} floating islands, {first:.1f} mm2 of foot")
