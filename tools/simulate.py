"""Grow a finger inside the test finger until the mail locks.

    python tools/simulate.py --girth 68

Every ring moves as a rigid body in MuJoCo, with the snap tabs gone and no
gravity.  A round bar starts as a wire between the two sheets and swells.  While
the mail can open it just floats out of the way; once it is taut the rings press
on the bar and into each other, and the girth where that starts is the most the
size will take.  It checks the sizing formulas in glove.dsl by other means.

Needs `pip install mujoco` on top of requirements.txt.
"""
import argparse
import sys

import mujoco
import numpy as np

import check
from build import run

SEGMENTS = 14            # straight pieces in each ring
PRESSED = 0.05           # mm of overlap that counts as locked


def text(*points):
    return " ".join(f"{v:.4f}" for p in points for v in p)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--girth", type=float, default=68.0)
    ap.add_argument("--length", type=float, default=50.0)
    ap.add_argument("--stretch", type=float, default=1.34)
    ap.add_argument("--wire", type=float, default=1.6)
    ap.add_argument("--gap", type=float, default=0.4)
    a = ap.parse_args()

    wg = {"wire": a.wire, "gap": a.gap}
    foot, w = 0.45, a.wire / 2
    sites = np.array(run("FINGER_SITES", dict(wg, girth=a.girth, length=a.length,
                                              stretch=a.stretch)))
    px, py, r, h = (run(c, wg) for c in ("ring_pitch", "row_pitch",
                                         "ring_radius", "sheet_height"))
    pos = np.column_stack([sites[:, 0] * py,
                           (sites[:, 1] + 0.5 * (sites[:, 0] % 2)) * px])
    mail = check.Model(sites, pos, px, py, r, run("lean", {}), h, a.wire, a.gap,
                       foot, 0.6)
    rows, mid = sites[:, 0].max(), h - foot + a.gap / 2

    bodies = {}
    for ring, body in enumerate(mail.body):
        bodies.setdefault(body, []).append(ring)
    necks = iter(mail.necks)
    grow = 1 / np.cos(np.pi / SEGMENTS) ** 0.5     # keep the polygon's mean size
    xml = ['<mujoco><option timestep="0.0005" gravity="0 0 0" cone="elliptic" '
           'integrator="implicitfast" iterations="30"><flag midphase="disable"/>'
           '</option><size memory="600M"/><default><geom density="0.00124" '
           'friction="0.2" solref="0.002 1"/></default><worldbody>']
    for rings in bodies.values():
        c = np.mean([mail.centres[k] for k in rings], axis=0)
        xml.append(f'<body pos="{text(c)}"><freejoint/>')
        for k in rings:
            at = np.linspace(0, len(mail.loops[k]), SEGMENTS, endpoint=False).astype(int)
            pts = mail.centres[k] - c + (mail.loops[k][at] - mail.centres[k]) * grow
            for p, q in zip(pts, np.roll(pts, -1, axis=0)):
                xml.append(f'<geom type="capsule" size="{w}" fromto="{text(p, q)}"/>')
        if len(rings) == 2:
            n = next(necks) - c
            xml.append(f'<geom type="capsule" size="{0.65 * a.wire}" '
                       f'fromto="{text(n[0], n[-1])}"/>')
        xml.append("</body>")
    xml.append(f'<body pos="{rows * py / 2} 18 {mid}"><geom name="bar" type="capsule" '
               'size="0.1 26" euler="90 0 0"/></body></worldbody></mujoco>')
    m = mujoco.MjModel.from_xml_string("".join(xml))
    d = mujoco.MjData(m)
    m.dof_damping[:] = np.tile([0.004] * 3 + [0.048] * 3, len(bodies))
    bar = m.geom("bar").id

    taut = 2 * rows * py * run("taut_stretch", wg) - 2 * np.pi * 0.66 * r
    print(f"{rows} rows for a {a.girth:.0f} mm finger, {m.nbody - 2} moving pieces. "
          f"The formula says it locks at {taut:.0f} mm.")
    radius = 0.1
    for girth in np.arange(20.0, taut + 25.0, 2.0):
        while radius < girth / (2 * np.pi):
            radius += 0.0045
            m.geom_size[bar, 0] = radius
            m.geom_rbound[bar] = radius + 26
            m.geom_aabb[bar] = (0, 0, 0, radius, radius, radius + 26)
            mujoco.mj_step(m, d)
        mujoco.mj_step(m, d, 60)
        overlap = -d.contact.dist.min() if d.ncon else 0.0
        print(f"  girth {girth:5.1f} mm: overlap {max(overlap, 0):.3f} mm", flush=True)
        if overlap > PRESSED:
            print(f"Locks between {girth - 2:.0f} and {girth:.0f} mm.")
            sys.exit(0 if girth > a.girth and abs(girth - 1 - taut) < 5 else 1)
    sys.exit("never locked: a ring has passed through another")


if __name__ == "__main__":
    main()
