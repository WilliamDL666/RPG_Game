"""Models the skyline: SM_Tower_01..10 (110-330 m) and SM_Mid_01..08 (5-22 storeys) into SourceArt/City/Towers.

  .\\Scripts\\test\\blender.ps1 blender_build_towers.py -- SM_Tower_01,SM_Mid_03 [render|look|count]      (no name: all of them)

render (default) exports the FBX and draws three previews, look draws without exporting, count only prints the size.

Plans are drawn in Unreal's axes: X along the street, the street on the -Y side, the building fills y = 0..depth, centimetres. The
importer mirrors Y, so the mesh is written mirrored and looks mirrored in Blender. Everything is a pile of quads in five material slots;
behind the walls lies one large sheet of glass per side, so nothing opens up when Nanite drops small parts in the distance.

UV0 walls: metres along the wall and up (wrapped every 4.8 m).           glass: rooms across, floors up (whole numbers are partitions and slabs)
UV1 walls: metres below the ledge above (rain streaks), tone 0..1        glass: panes across, panes up
UV2                                                                      glass: room width in m + 10 * kind, room height in m
Glass kinds: 0 office, 1 home or hotel, 2 spandrel (nothing behind), 3 lobby, 4 lamp (height = colour: 1 red, 2 cool, 3 warm), 5 frosted.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "SourceArt", "City", "Towers")
GLASS, WALL, TRIM, METAL, ROOF = "Glass", "Wall", "Trim", "Metal", "Roof"
OFFICE, HOME, SPANDREL, LOBBY, LAMP, FROST = range(6)
RED, COOL, WARM = 1, 2, 3
WRAP = 480.0


def flat(*values):
    return [a.reshape(-1).astype(float) for a in np.broadcast_arrays(*[np.asarray(v, float) for v in values])]


def grid(a, b):
    """All pairs of two lists, flattened."""
    x, y = np.meshgrid(np.asarray(a, float), np.asarray(b, float), indexing="ij")
    return x.reshape(-1), y.reshape(-1)


def rect(x0, x1, y0, y1):
    return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float)


def inset(poly, by):
    """Moves every side of a plan inwards."""
    f = Face(poly, closed=True)
    return f.P[:-1] - f.V[:-1] * by


def rounded(x0, x1, y0, y1, r, bay, arc=6):
    """A rectangle with round corners, with a vertex at every bay."""
    pts = []
    for cx, cy, a0, x, y in ((x0 + r, y0 + r, 180, x1 - r, y0), (x1 - r, y0 + r, 270, x1, y1 - r), (x1 - r, y1 - r, 0, x0 + r, y1), (x0 + r, y1 - r, 90, x0, y0 + r)):
        for i in range(arc):
            a = math.radians(a0 + 90 * i / arc)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        a = math.radians(a0 + 90)
        s = np.array((cx + r * math.cos(a), cy + r * math.sin(a)))
        e = np.array((x, y), float)
        n = max(1, round(np.linalg.norm(e - s) / bay))
        pts += [tuple(s + (e - s) * i / n) for i in range(n)]
    return np.array(pts)


class Face:
    """A wall seen from outside: u runs to the right along it, z up, d outwards. The path may bend; warp(z, xy) turns and scales it on the way up."""
    made = 0

    def __init__(self, pts, closed=False, warp=None):
        P = np.array(pts, float)
        if closed:
            P = np.vstack([P, P[:1]])
        seg = np.diff(P, axis=0)
        L = np.linalg.norm(seg, axis=1)
        n = np.stack([seg[:, 1], -seg[:, 0]], 1) / L[:, None]
        a = np.vstack([n[-1:] if closed else n[:1], n])
        b = np.vstack([n, n[:1] if closed else n[-1:]])
        self.V = (a + b) / (1 + (a * b).sum(1))[:, None]
        self.P, self.cum, self.n, self.closed, self.warp = P, np.concatenate([[0], np.cumsum(L)]), n, closed, warp
        self.length = self.cum[-1]
        self.id = Face.made = Face.made + 1

    def at(self, u, z, d):
        i = np.clip(np.searchsorted(self.cum, u + 1e-6, "right") - 1, 0, len(self.P) - 2)
        t = (u - self.cum[i]) / (self.cum[i + 1] - self.cum[i])
        xy = self.P[i] + (self.P[i + 1] - self.P[i]) * t[:, None] + (self.V[i] + (self.V[i + 1] - self.V[i]) * t[:, None]) * d[:, None]
        if self.warp:
            xy = self.warp(z, xy)
        return np.concatenate([xy, z[:, None]], 1)

    def split(self, bay):
        """Bay edges: the path's own corners if it bends, else equal parts of about this width."""
        return self.cum if len(self.P) > 2 else np.linspace(0, self.length, max(1, round(self.length / bay)) + 1)


def sides(poly, warp=None):
    return [Face([poly[i], poly[(i + 1) % len(poly)]], warp=warp) for i in range(len(poly))]


class Body:
    def __init__(self, name, width, depth, skins, seed=1):
        self.name, self.width, self.depth, self.skins = name, width, depth, skins       # a skin "=Wall" shares that slot: five slots at most
        self.q, self.boxes, self.hulls, self.roofs, self.rng = {}, [], [], [], np.random.default_rng(seed)
        self.soft = 0                                       # degrees below which walls shade round: for buildings with curves

    # ---- raw quads
    def quads(self, slot, P, uv0, uv1=None, uv2=None, smooth=False):
        n = len(P)
        A = np.zeros((n, 4, 6))
        A[:, :, 0:2] = uv0
        A[:, :, 2:4] = (9.0, 0.5) if uv1 is None else uv1
        if uv2 is not None:
            A[:, :, 4:6] = uv2
        if self.skins.get(slot, "").startswith("="):
            slot = self.skins[slot][1:]
        self.q.setdefault(slot, []).append((P, A, np.full(n, smooth)))

    def patch(self, slot, face, u, z, d, along, up, ledge=None, tone=0.5, smooth=False):
        """Quads from four corner arrays each of u, z, d; (along, up) are the texture coordinates in centimetres."""
        P = np.stack([face.at(u[i], z[i], d[i]) for i in range(4)], 1)
        low = np.floor(np.minimum.reduce(up) / WRAP + 1e-6) * WRAP
        uv0 = np.stack([np.stack([along[i], up[i] - low], 1) for i in range(4)], 1) / 100
        below = np.full_like(np.stack(z, 1), 900.0) if ledge is None else np.broadcast_to(np.asarray(ledge, float).reshape(-1, 1), (len(z[0]), 4)) - np.stack(z, 1)
        uv1 = np.stack([below / 100, np.broadcast_to(np.asarray(tone, float).reshape(-1, 1), below.shape)], 2)
        self.quads(slot, P, uv0, uv1, smooth=smooth)

    def bars(self, slot, face, u0, u1, z0, z1, d0, d1, show="FLRTB", ledge=None, tone=0.5, cut=None):
        """Boxes standing on a wall between depths d0 and d1; show picks front, left, right, top, bottom and back."""
        u0, u1, z0, z1, d0, d1, le, to = flat(u0, u1, z0, z1, d0, d1, np.nan if ledge is None else ledge, tone)
        if cut:                                             # long posts in pieces of a few storeys: better clusters and texture precision
            parts = np.maximum(1, np.ceil((z1 - z0) / cut)).astype(int)
            k = np.repeat(np.arange(len(z0)), parts)
            i = np.concatenate([np.arange(p) for p in parts])
            h = (z1 - z0)[k] / parts[k]
            le = np.where(np.isnan(le), z1, le)[k]
            z0, z1 = z0[k] + i * h, z0[k] + (i + 1) * h
            u0, u1, d0, d1, to = u0[k], u1[k], d0[k], d1[k], to[k]
        le = np.where(np.isnan(le), z1, le)
        # An end at the corner of the building would lie in the plane of the next wall: keep it a hair inside, each material its own.
        hair = {WALL: 0.3, TRIM: 0.5, METAL: 0.8}.get(slot, 1.1)
        v0, v1 = np.where((u0 < 0.01) & (not face.closed), hair, u0), np.where((u1 > face.length - 0.01) & (not face.closed), face.length - hair, u1)
        if "F" in show: self.patch(slot, face, (u0, u1, u1, u0), (z0, z0, z1, z1), (d1, d1, d1, d1), (u0, u1, u1, u0), (z0, z0, z1, z1), le, to)
        if "L" in show: self.patch(slot, face, (v0, v0, v0, v0), (z0, z0, z1, z1), (d0, d1, d1, d0), (d0, d1, d1, d0), (z0, z0, z1, z1), le, to)
        if "R" in show: self.patch(slot, face, (v1, v1, v1, v1), (z0, z0, z1, z1), (d1, d0, d0, d1), (d1, d0, d0, d1), (z0, z0, z1, z1), le, to)
        if "T" in show: self.patch(slot, face, (u0, u1, u1, u0), (z1, z1, z1, z1), (d1, d1, d0, d0), (u0, u1, u1, u0), (-d1, -d1, -d0, -d0), None, to)
        if "B" in show: self.patch(slot, face, (u0, u1, u1, u0), (z0, z0, z0, z0), (d0, d0, d1, d1), (u0, u1, u1, u0), (d0, d0, d1, d1), z0 + 60, to)
        if "K" in show: self.patch(slot, face, (u1, u0, u0, u1), (z0, z0, z1, z1), (d0, d0, d0, d0), (u1, u0, u0, u1), (z0, z0, z1, z1), le, to)

    def glass(self, face, ub, z0, z1, d, high, per=1, nu=1, nv=1, kind=OFFICE, floor=0, cut=False):
        """A sheet of glass behind bays ub. Rooms are `per` bays wide and `high` tall, panes are a bay / nu by high / nv."""
        ub = np.asarray(ub, float)
        k = np.arange(len(ub))
        w = np.diff(ub)
        even = np.ptp(w) < 0.5 and len(face.P) == 2 and not face.warp
        if even:
            a, b = np.array([0]), np.array([len(ub) - 1])
        else:
            a, b = k[:-1], k[1:]
        zs = np.array([z0, z1], float) if not (cut or face.warp) else np.linspace(z0, z1, max(1, round((z1 - z0) / high)) + 1)
        i, j = [v.astype(int) for v in grid(np.arange(len(a)), np.arange(len(zs) - 1))]
        ka, kb = a[i], b[i]
        Z0, Z1 = zs[j], zs[j + 1]
        dd = np.full(len(i), float(d))
        P = np.stack([face.at(ub[ka], Z0, dd), face.at(ub[kb], Z0, dd), face.at(ub[kb], Z1, dd), face.at(ub[ka], Z1, dd)], 1)
        U = np.stack([ka, kb, kb, ka], 1).astype(float)
        V = (np.stack([Z0, Z0, Z1, Z1], 1) - z0) / high + floor
        wide = np.broadcast_to(((ub[kb] - ub[ka]) / (kb - ka) * per / 100)[:, None], U.shape)
        off = 23 * (face.id % 11)
        self.quads(GLASS, P, np.stack([U / per + off, V], 2), np.stack([U * nu + off, V * nv], 2), np.stack([np.minimum(wide, 9.9) + 10 * kind, np.full_like(U, high / 100)], 2))

    def sheet(self, face, u0, u1, z0, z1, d, kind=SPANDREL, bay=150.0, colour=0.0):
        """Plain glass quads with nothing behind them: spandrels, frosted railings and lamps."""
        u0, u1, z0, z1, d = flat(u0, u1, z0, z1, d)
        P = np.stack([face.at(u0, z0, d), face.at(u1, z0, d), face.at(u1, z1, d), face.at(u0, z1, d)], 1)
        U = np.stack([u0, u1, u1, u0], 1) / bay + 23 * (face.id % 11)
        V = np.stack([z0, z0, z1, z1], 1) / 400
        self.quads(GLASS, P, np.stack([U, V], 2), np.stack([U, V], 2), np.broadcast_to((10.0 * kind + 1, colour), U.shape + (2,)))

    def block(self, slot, x0, x1, y0, y1, z0, z1, yaw=0.0, show="NESWTB", tone=0.5, kind=LAMP, colour=WARM):
        """Boxes in plan coordinates, turned about their own middle."""
        x0, x1, y0, y1, z0, z1, yaw, to = flat(x0, x1, y0, y1, z0, z1, yaw, tone)
        cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
        c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))

        def at(a, b, z):
            return np.stack([cx + a * hx * c - b * hy * s, cy + a * hx * s + b * hy * c, z], 1)
        for side, (a, b) in dict(S=((-1, -1), (1, -1)), E=((1, -1), (1, 1)), N=((1, 1), (-1, 1)), W=((-1, 1), (-1, -1))).items():
            if side in show:
                P = np.stack([at(*a, z0), at(*b, z0), at(*b, z1), at(*a, z1)], 1)
                w = (hx if side in "SN" else hy) * 2
                self.plan(slot, P, (0 * w, w, w, 0 * w), (z0 * 0, z0 * 0, z1 - z0, z1 - z0), (z1 - z0, z1 - z0, 0 * z0, 0 * z0), to, kind, colour)
        if "T" in show:
            P = np.stack([at(-1, -1, z1), at(1, -1, z1), at(1, 1, z1), at(-1, 1, z1)], 1)
            self.plan(slot, P, (x0, x1, x1, x0), (y0, y0, y1, y1), None, to, kind, colour)
        if "B" in show:
            P = np.stack([at(-1, 1, z0), at(1, 1, z0), at(1, -1, z0), at(-1, -1, z0)], 1)
            self.plan(slot, P, (x0, x1, x1, x0), (y1, y1, y0, y0), None, to, kind, colour)

    def plan(self, slot, P, a, b, below, tone, kind=LAMP, colour=WARM, smooth=False):
        uv0 = np.stack([np.stack(a, 1), np.stack(b, 1)], 2) / 100
        uv1 = np.stack([np.full(uv0.shape[:2], 9.0) if below is None else np.stack(below, 1) / 100, np.broadcast_to(np.asarray(tone, float).reshape(-1, 1), uv0.shape[:2])], 2)
        self.quads(slot, P, uv0, uv1, np.broadcast_to((10.0 * kind + 1, float(colour)), uv0.shape) if slot == GLASS else None, smooth)

    def band(self, slot, poly, profile, at=(0.0,), warp=None, tone=0.5, face=None, skip=()):
        """Runs a profile of (d, z) points around a plan with mitred corners, once per height in `at`. Upwards = facing out."""
        f = face or Face(poly, closed=True, warp=warp)
        i, h = grid([k for k in range(len(f.P) - 1) if k not in skip], at)
        i = i.astype(int)
        for (d0, z0), (d1, z1) in zip(profile, profile[1:]):
            u0, u1 = f.cum[i], f.cum[i + 1]
            D0, D1 = np.full_like(u0, d0), np.full_like(u0, d1)
            run = z0 if abs(z1 - z0) > abs(d1 - d0) else 0
            up = (h + z0, h + z0, h + z1, h + z1) if run or abs(z1 - z0) > abs(d1 - d0) else (-D0, -D0, -D1, -D1)
            # The end of a side belongs to that side, so look its corner up just before the bend.
            self.patch(slot, f, (u0, u1 - 1e-7, u1 - 1e-7, u0), (h + z0, h + z0, h + z1, h + z1), (D0, D0, D1, D1), (u0, u1, u1, u0), up,
                       h + max(z0, z1) if abs(z1 - z0) > 1 else None, tone)

    def cap(self, slot, poly, z, up=True, tone=0.5):
        """A flat floor, roof or soffit of any simple shape."""
        poly = np.asarray(poly, float)
        T = np.array([t if up else t[::-1] for t in triangles(poly)])
        P = np.concatenate([poly[T], np.full(T.shape + (1,), float(z))], 2)
        P = np.concatenate([P, P[:, 2:3]], 1)
        self.quads(slot, P, P[:, :, :2] / 100, np.broadcast_to((9.0, tone), P.shape[:2] + (2,)), np.broadcast_to((21.0, 0.0), P.shape[:2] + (2,)))

    def tube(self, slot, a, b, r0, r1=None, n=12, caps=True, smooth=True, kind=LAMP, colour=RED):
        a, b, r1 = np.array(a, float), np.array(b, float), r0 if r1 is None else r1
        axis = (b - a) / np.linalg.norm(b - a)
        side = np.cross(axis, (0, 0, 1) if abs(axis[2]) < 0.9 else (1, 0, 0))
        side /= np.linalg.norm(side)
        other = np.cross(axis, side)
        t = np.linspace(0, 2 * math.pi, n + 1)
        ring = np.cos(t)[:, None] * side + np.sin(t)[:, None] * other
        A, B = a + ring * r0, b + ring * r1
        P = np.stack([A[:-1], A[1:], B[1:], B[:-1]], 1)
        length, turn = np.linalg.norm(b - a), t * max(r0, r1)
        z = np.zeros(n)
        self.plan(slot, P, (turn[:-1], turn[1:], turn[1:], turn[:-1]), (z, z, z + length, z + length), (z + length, z + length, z, z), z + 0.5, kind, colour, smooth)
        if caps:
            for C, R, c in ((B, r1, b), (A[::-1], r0, a)):
                if R > 0.5:
                    m = np.broadcast_to(c, (n, 3))
                    P = np.stack([C[:-1], C[1:], m, m], 1)
                    self.plan(slot, P, tuple(P[:, k, 0] for k in range(4)), tuple(P[:, k, 1] for k in range(4)), None, z + 0.5, kind, colour)

    # ---- collision and landing places
    def hit(self, x0, x1, y0, y1, z0, z1, roof=True):
        self.boxes.append((x0, x1, y0, y1, z0, z1))
        if roof:
            self.roofs.append(dict(z=round(z1, 1), x0=x0, x1=x1, y0=y0, y1=y1))

    def hull(self, poly, z0, z1, top=None, roof=False):
        poly = np.asarray(poly, float)
        self.hulls.append(np.vstack([np.c_[poly, np.full(len(poly), z0)], np.c_[poly if top is None else top, np.full(len(poly), z1) if np.isscalar(z1) else z1]]))
        if roof:
            self.roofs.append(dict(z=round(float(np.max(z1)), 1), x0=poly[:, 0].min(), x1=poly[:, 0].max(), y0=poly[:, 1].min(), y1=poly[:, 1].max()))

    def clip(self, mark, normal, offset):
        """Cuts away everything built since `mark` on the far side of a plane."""
        for slot, lists in self.q.items():
            for k in range(mark.get(slot, 0), len(lists)):
                P, A, S = lists[k]
                D = P @ np.array(normal, float) - offset
                out, cross = (D >= 0).all(1), (D > 0).any(1) & (D < 0).any(1)
                keep = ~out & ~cross
                NP, NA, NS = [P[keep]], [A[keep]], [S[keep]]
                for p, a, dist, s in zip(P[cross], A[cross], D[cross], S[cross]):
                    ring = []
                    for i in range(4):
                        j = (i + 1) % 4
                        if dist[i] <= 0: ring.append((p[i], a[i]))
                        if (dist[i] < 0 < dist[j]) or (dist[j] < 0 < dist[i]):
                            t = dist[i] / (dist[i] - dist[j])
                            ring.append((p[i] + (p[j] - p[i]) * t, a[i] + (a[j] - a[i]) * t))
                    for i in range(1, len(ring) - 1, 2):
                        four = [ring[0], ring[i], ring[i + 1], ring[min(i + 2, len(ring) - 1)]]
                        NP.append(np.array([[v[0] for v in four]])); NA.append(np.array([[v[1] for v in four]])); NS.append(np.array([s]))
                lists[k] = (np.concatenate(NP), np.concatenate(NA), np.concatenate(NS))

    def mark(self):
        return {slot: len(lists) for slot, lists in self.q.items()}


def triangles(poly):
    """Ear clipping for a counter-clockwise plan."""
    idx, out = list(range(len(poly))), []

    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    while len(idx) > 3:
        for k in range(len(idx)):
            i, j, m = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = poly[i], poly[j], poly[m]
            if cross(a, b, c) <= 1e-6:
                continue
            if any(cross(a, b, poly[t]) > 1e-6 and cross(b, c, poly[t]) > 1e-6 and cross(c, a, poly[t]) > 1e-6 for t in idx if t not in (i, j, m)):
                continue
            out.append((i, j, m))
            idx.pop(k)
            break
        else:
            idx.pop()                                       # only straight or doubled corners are left
    out.append(tuple(idx))
    return out


# ---------------------------------------------------------------- walls

def curtain(b, face, z0, nf, fh, bay=150, low=75, high=45, mull=(6, 14), rail=(5, 8), spandrel=GLASS, panel=3, per=3, nu=1, nv=1, kind=OFFICE, floor=0, fin=None,
            flange=None, skin=METAL, cut=4):
    """Curtain wall: glass sheet, spandrel at every slab, rails, mullions and, if asked for, fins (depth, width, per bay) or steel flanges (width, thick)."""
    ub = face.split(bay)
    bw, L, z1 = ub[1] - ub[0], face.length, z0 + nf * fh
    b.glass(face, ub, z0, z1, 0, fh, per, nu, nv, kind, floor)
    lines = z0 + np.arange(nf + 1) * fh
    s0, s1 = np.maximum(lines - high, z0), np.minimum(lines + low, z1)
    bend = len(face.P) > 2 or face.warp is not None
    a, e = (ub[:-1], ub[1:]) if bend else (np.array([0.0]), np.array([L]))
    if spandrel:
        i, j = [v.astype(int) for v in grid(np.arange(len(a)), np.arange(nf + 1))]
        if spandrel == GLASS:
            b.sheet(face, a[i], e[i], s0[j], s1[j], panel, SPANDREL, bw)
        else:
            i, j = [v.astype(int) for v in grid(np.arange(len(ub) - 1), np.arange(nf + 1))]
            b.bars(spandrel, face, ub[i] + 1, ub[i + 1] - 1, s0[j], s1[j], 0, panel, "FTB", tone=0.5 + b.rng.normal(0, 0.10, len(i)))
    if rail:
        for z in (s0[1:], s1[:-1]):
            i, j = [v.astype(int) for v in grid(np.arange(len(a)), np.arange(len(z)))]
            b.bars(skin, face, a[i], e[i], z[j] - rail[0] / 2, z[j] + rail[0] / 2, 0, rail[1], "FTB")
    um = ub[:-1] if face.closed else ub
    if mull:
        b.bars(skin, face, np.maximum(um - mull[0] / 2, 0) if not face.closed else um - mull[0] / 2, np.minimum(um + mull[0] / 2, L), z0, z1, 0, mull[1], "FLR", cut=fh * cut)
    if flange:
        b.bars(skin, face, np.maximum(um - flange[0] / 2, 0), np.minimum(um + flange[0] / 2, L), z0, z1, mull[1], mull[1] + flange[1], "FLRK", cut=fh * cut)
    if fin:
        deep, wide, many = fin
        uf = np.concatenate([um[um < L - 1] + bw * k / many for k in range(many)] + ([] if face.closed else [np.array([L])]))
        b.bars(skin, face, np.maximum(uf - wide / 2, 0), np.minimum(uf + wide / 2, L), z0, z1, 0, deep, "FLRT", cut=fh * cut)


def corners(b, slot, poly, z0, z1, d, warp=None, cut=1600):
    """Closes the outer corners between mullion depths of two sides."""
    f = Face(poly, closed=True, warp=warp)
    n = len(f.n)
    zs = np.linspace(z0, z1, max(1, round((z1 - z0) / cut)) + 1)
    for i in range(n):
        p, a, c, m = f.P[i], f.n[i - 1], f.n[i], f.V[i]
        if a[0] * c[1] - a[1] * c[0] < 0.05:
            continue
        for q0, q1 in ((p + a * d, p + m * d), (p + m * d, p + c * d)):
            g = Face([q0, q1], warp=warp)
            b.bars(slot, g, 0, g.length, zs[:-1], zs[1:], 0, 0, "F", ledge=z1)


def punched(b, face, ub, zb, win, slot=WALL, rev=28, d=0, frame=(6, 8), lights=(1, 2), sill=(8, 9), lintel=None, splay=(0, 0, 0, 0), mask=None, kind=HOME, per=1, floor=0,
            ledge=None, tones=0.0, nu=1, nv=2, sheet=True, trim=TRIM, metal=METAL, reveal=None):
    """A solid wall with a window in every cell of ub x zb (mask[bay, floor] False = blank). win = margins left, right, below, above; splay opens the reveals outwards."""
    ub, zb = np.asarray(ub, float), np.asarray(zb, float)
    i, j = [v.astype(int) for v in grid(np.arange(len(ub) - 1), np.arange(len(zb) - 1))]
    U0, U1, Z0, Z1 = ub[i], ub[i + 1], zb[j], zb[j + 1]
    a0, a1, c0, c1 = U0 + win[0], U1 - win[1], Z0 + win[2], Z1 - win[3]
    top = zb[-1] if ledge is None else ledge
    tone = 0.5 + b.rng.normal(0, tones, len(i)) if tones else 0.5
    D = np.full(len(i), float(d))
    X, Y = (U0, a0, a1, U1), (Z0, c0, c1, Z1)
    low = np.floor(Z0 / WRAP + 1e-6) * WRAP
    for x in range(3):
        for y in range(3):
            pick = np.ones(len(i), bool) if (x, y) != (1, 1) else (np.zeros(len(i), bool) if mask is None else ~np.asarray(mask)[i, j])
            if not pick.any():
                continue
            u, z = [v[pick] for v in (X[x], X[x + 1], X[x + 1], X[x])], [v[pick] for v in (Y[y], Y[y], Y[y + 1], Y[y + 1])]
            le = np.where(y == 0 and x == 1, c0, top)
            le = np.broadcast_to(le, len(i))[pick]
            P = np.stack([face.at(u[k], z[k], D[pick]) for k in range(4)], 1)
            uv0 = np.stack([np.stack([u[k], z[k] - low[pick]], 1) for k in range(4)], 1) / 100
            uv1 = np.stack([(le[:, None] - np.stack(z, 1)) / 100, np.broadcast_to(np.broadcast_to(tone, len(i))[pick][:, None], (pick.sum(), 4))], 2)
            b.quads(slot, P, uv0, uv1)
    if mask is not None:
        m = np.asarray(mask)[i, j]
        a0, a1, c0, c1, D = a0[m], a1[m], c0[m], c1[m], D[m]
        if len(a0) == 0:
            return
    I = D - rev
    s0, s1, t0, t1 = a0 + splay[0], a1 - splay[1], c0 + splay[2], c1 - splay[3]
    rs = reveal or slot
    b.patch(rs, face, (a0, s0, s0, a0), (c0, t0, t1, c1), (D, I, I, D), (D, I, I, D), (c0, t0, t1, c1), c1 + 20)
    b.patch(rs, face, (s1, a1, a1, s1), (t0, c0, c1, t1), (I, D, D, I), (I, D, D, I), (t0, c0, c1, t1), c1 + 20)
    b.patch(rs, face, (s0, s1, a1, a0), (t1, t1, c1, c1), (I, I, D, D), (s0, s1, a1, a0), (I, I, D, D), c1 + 60)
    b.patch(rs, face, (a0, a1, s1, s0), (c0, c0, t0, t0), (D, D, I, I), (a0, a1, s1, s0), (-D, -D, -I, -I))
    fw, fd = frame
    if fw:
        b.bars(metal, face, s0, s0 + fw, t0, t1, I, I + fd, "FR")
        b.bars(metal, face, s1 - fw, s1, t0, t1, I, I + fd, "FL")
        b.bars(metal, face, s0 + fw, s1 - fw, t0, t0 + fw, I, I + fd, "FT")
        b.bars(metal, face, s0 + fw, s1 - fw, t1 - fw, t1, I, I + fd, "FB")
        thin = max(2.5, fw * 0.6)
        for k in range(1, lights[0]):
            u = s0 + (s1 - s0) * k / lights[0]
            b.bars(metal, face, u - thin / 2, u + thin / 2, t0 + fw, t1 - fw, I, I + fd * 0.7, "FLR")
        for k in range(1, lights[1]):
            z = t0 + (t1 - t0) * k / lights[1]
            b.bars(metal, face, s0 + fw, s1 - fw, z - thin / 2, z + thin / 2, I, I + fd * 0.8, "FTB")
    if sill:
        b.bars(trim, face, a0 - 7, a1 + 7, c0 - sill[1], c0, d, d + sill[0], "FLRTB")
    if lintel:
        b.bars(trim, face, a0 - lintel[2], a1 + lintel[2], c1, c1 + lintel[1], d, d + lintel[0], "FLRTB")
    if sheet:
        b.glass(face, ub, zb[0], zb[-1], d - rev, zb[1] - zb[0], per, nu, nv, kind, floor)


def arches(b, face, u0, u1, spring, rise, head, d, deep, slot=WALL, n=10, trim=None):
    """Fills the top of square openings down to an arch, with its soffit and a raised archivolt."""
    u0, u1 = flat(u0, u1)
    t = np.linspace(0, 1, n + 1)
    k, w = [v.astype(int) for v in grid(np.arange(n), np.arange(len(u0)))]
    x0, x1 = u0[w] + (u1 - u0)[w] * t[k], u0[w] + (u1 - u0)[w] * t[k + 1]
    curve = np.sqrt(np.maximum(0, 1 - (2 * t - 1) ** 2))
    y0, y1 = spring + rise * curve[k], spring + rise * curve[k + 1]
    H, D, I = np.full(len(k), float(head)), np.full(len(k), float(d)), np.full(len(k), float(d - deep))
    b.patch(slot, face, (x0, x1, x1, x0), (y0, y1, H, H), (D, D, D, D), (x0, x1, x1, x0), (y0, y1, H, H), head + 100)
    b.patch(slot, face, (x0, x1, x1, x0), (y0, y1, y1, y0), (I, I, D, D), (x0, x1, x1, x0), (I, I, D, D), head)
    if trim:
        o = 14.0
        ox0, ox1 = x0 + (t[k] - 0.5) * 2 * o, x1 + (t[k + 1] - 0.5) * 2 * o
        F = D + 7
        b.patch(trim, face, (x0, x1, ox1, ox0), (y0, y1, y1 + o, y0 + o), (F, F, F, F), (x0, x1, ox1, ox0), (y0, y1, y1 + o, y0 + o), head)
        b.patch(trim, face, (ox0, ox1, ox1, ox0), (y0 + o, y1 + o, y1 + o, y0 + o), (F, F, D, D), (ox0, ox1, ox1, ox0), (F, F, D, D))
        b.patch(trim, face, (x0, x1, x1, x0), (y0, y1, y1, y0), (D, D, F, F), (x0, x1, x1, x0), (D, D, F, F), head)


def louvres(b, face, z0, z1, bay=300, deep=16, pitch=22, slot=METAL, post=(10, 20), back=-14):
    """A plant floor: dark hollow, slanted blades and posts."""
    L = face.length
    ub = face.split(bay)
    a, e = (ub[:-1], ub[1:]) if len(face.P) > 2 or face.warp else (np.array([0.0]), np.array([L]))
    b.sheet(face, a, e, z0, z1, back, SPANDREL, bay)
    n = max(1, round((z1 - z0) / pitch))
    p = (z1 - z0) / n
    i, j = grid(np.arange(len(a)), np.arange(n))
    i = i.astype(int)
    u0, u1, z = a[i], e[i], z0 + j * p
    lo, hi = np.full_like(z, 1.0), np.full_like(z, 1.0 - deep)
    b.patch(slot, face, (u0, u1, u1, u0), (z, z, z + p * 0.8, z + p * 0.8), (lo, lo, hi, hi), (u0, u1, u1, u0), (z, z, z + p, z + p), z + p, 0.35)
    b.patch(slot, face, (u0, u1, u1, u0), (z + p * 0.8 - 1.5, z + p * 0.8 - 1.5, z - 1.5, z - 1.5), (hi, hi, lo, lo), (u0, u1, u1, u0), (z, z, z + p, z + p), z + p, 0.35)
    b.patch(slot, face, (u0, u1, u1, u0), (z - 1.5, z - 1.5, z, z), (lo, lo, lo, lo), (u0, u1, u1, u0), (z, z, z + 2, z + 2), z + p, 0.35)
    if post:
        um = ub[:-1] if face.closed else ub
        b.bars(slot, face, np.maximum(um - post[0] / 2, 0), np.minimum(um + post[0] / 2, L), z0, z1, back, post[1], "FLR", cut=1600)


def roof(b, poly, z, high=110, thick=30, slot=WALL, coping=METAL, deck=ROOF, out=4):
    """Parapet, coping and deck."""
    b.band(slot, poly, [(0, 0), (0, high), (-thick, high)], [z])
    b.band(slot, poly, [(-thick, high), (-thick, 0)], [z])
    b.band(coping, poly, [(0, high - 10), (out, high - 12), (out, high + 5), (-thick - out, high + 5), (-thick - out, high - 12), (-thick, high - 10)], [z])
    b.cap(deck, inset(poly, thick - 1), z + 1)               # above the tops of the walls below, not level with them


def slab(b, slot, poly, z0, z1, out=0, top=True, under=True):
    p = inset(poly, -out) if out else poly
    b.band(slot, p, [(0, z0), (0, z1)])
    if top: b.cap(slot, p, z1)
    if under: b.cap(slot, p, z0, up=False)


def deco(b, face, z0, nf, fh, bay, pier=62, major=4, deep=34, out=14, wide=112, floor=0, panel=140, kind=OFFICE, flutes=3, top=60, rise=0):
    """Stone piers running through, metal spandrels between the windows: the towers of 1930. rise lifts the major piers above the wall."""
    n = max(major, round(face.length / bay))
    n = max(1, round(n / major)) * major
    ub = np.linspace(0, face.length, n + 1)
    z1 = z0 + nf * fh
    big = np.arange(n + 1) % major == 0
    half = np.where(big, wide / 2, pier / 2)
    u0, u1 = np.maximum(ub - half, 0), np.minimum(ub + half, face.length)
    b.bars(WALL, face, u0, u1, z0, z1, -deep, np.where(big, out, 0), "FLR", cut=1440, ledge=z1, tone=0.5 + b.rng.normal(0, 0.05, n + 1))
    b.bars(WALL, face, u0[big] + 26, u1[big] - 26, z0, z1 + rise * 0.6, out, out + 12, "FLRT", cut=1440, ledge=z1)
    if rise:
        b.bars(WALL, face, u0[big], u1[big], z1, z1 + rise * 0.45, -deep, out, "FLRTK")
        b.bars(TRIM, face, u0[big] + 14, u1[big] - 14, z1 + rise * 0.45, z1 + rise, -deep + 8, out + 6, "FLRTK")
    a, e = u1[:-1], u0[1:]
    lines = z0 + np.arange(nf + 1) * fh
    i, j = [v.astype(int) for v in grid(np.arange(n), np.arange(nf))]
    s0, s1 = lines[j], lines[j] + panel - 45
    b.bars(METAL, face, a[i], e[i], np.maximum(s0 - 45, z0), s1, -deep, -deep + 10, "FTB", tone=0.5 + b.rng.normal(0, 0.08, len(i)))
    for k in range(flutes):
        u = a[i] + (e[i] - a[i]) * (k + 0.5) / flutes
        b.bars(METAL, face, u - 6, u + 6, np.maximum(s0 - 30, z0), s1 - 14 + (6 if k == flutes // 2 else 0), -deep + 10, -deep + 17, "FLRTB")
    b.bars(METAL, face, a[i], e[i], s1, s1 + 7, -deep, -deep + 13, "FTB")                          # sill, sash bar and jambs
    m = (s1 + lines[j + 1] - 45) / 2
    b.bars(METAL, face, a[i], e[i], m - 3, m + 3, -deep, -deep + 6, "FTB")
    for u in (a, e - 5):
        b.bars(METAL, face, u, u + 5, z0, z1, -deep, -deep + 7, "FLR", cut=1440)
    b.glass(face, ub, z0, z1, -deep, fh, 1, 1, 2, kind, floor)
    b.bars(WALL, face, a, e, z1 - top, z1, -deep, -4, "FB", ledge=z1)                               # stone closes every shaft at the top


def lobby(b, face, z1, bay=300, kind=LOBBY, low=12, mull=(9, 22), nv=3, slot=METAL, head=60, d=0, doors=1):
    """Tall ground floor glazing with entrance doors in the middle."""
    ub = face.split(bay)
    bw, L = ub[1] - ub[0], face.length
    b.glass(face, ub, 0, z1, d, z1, 3 if bw < 330 else 2, 1, nv, kind)
    b.bars(slot, face, 0, L, 0, low, d, d + 10, "FT")
    b.bars(slot, face, 0, L, z1 - head, z1, d, d + mull[1] + 4, "FB")
    um = ub[:-1] if face.closed else ub
    b.bars(slot, face, np.maximum(um - mull[0] / 2, 0), np.minimum(um + mull[0] / 2, L), 0, z1, d, d + mull[1], "FLR")
    for k in range(1, nv):
        b.bars(slot, face, 0, L, z1 * k / nv - 4, z1 * k / nv + 4, d, d + mull[1] * 0.6, "FTB")
    mid = np.argmin(abs(ub - L / 2))
    for s in range(-doors, doors):
        if 0 <= mid + s < len(ub) - 1 and doors:
            u0, u1 = ub[mid + s] + mull[0], ub[mid + s + 1] - mull[0]
            b.bars(slot, face, u0, u1, 262, 274, d, d + 30, "FTB")
            c = (u0 + u1) / 2
            for x in (u0, c - 5, c + 1, u1 - 5):
                b.bars(slot, face, x, x + 5, 6, 262, d, d + 9, "FLR")
            for x in (c - 13, c + 10):
                b.bars(slot, face, x, x + 3, 80, 190, d + 11, d + 15, "FLRTBK")


def canopy(b, x0, x1, deep, z, thick=32, slot=METAL, lights=True, y=0.0, rods=None, colour=WARM):
    """A flat entrance canopy with lights set into its underside."""
    b.block(slot, x0, x1, y - deep, y, z, z + thick)
    b.block(slot, x0 - 6, x1 + 6, y - deep - 6, y - deep + 6, z - 5, z + thick + 5)
    if lights:
        n = max(2, round((x1 - x0) / 140))
        c = x0 + (np.arange(n) + 0.5) * (x1 - x0) / n
        for f in (0.32, 0.72):
            b.block(GLASS, c - 14, c + 14, y - deep * f - 14, y - deep * f + 14, z - 2, z + 1, show="B", colour=colour)
    b.boxes.append((x0, x1, y - deep, y, z, z + thick))
    if rods:
        for x in (x0 + 40, x1 - 40):
            b.tube(slot, (x, y - deep + 30, z + thick), (x, y + 4, z + rods), 3, n=6)


# ---------------------------------------------------------------- roofs

def fan(b, x, y, z, r):
    b.tube(METAL, (x, y, z), (x, y, z + r * 0.45), r, r * 0.94, 20, caps=False)
    b.tube(METAL, (x, y, z + r * 0.45), (x, y, z), r * 0.90, r * 0.94, 20, caps=False)
    b.tube(METAL, (x, y, z), (x, y, z + r * 0.4), r * 0.16, n=8)
    a = np.arange(6) * 60 + 15.0
    c, s = np.cos(np.radians(a)), np.sin(np.radians(a))
    b.block(METAL, x + c * r * 0.5 - r * 0.38, x + c * r * 0.5 + r * 0.38, y + s * r * 0.5 - r * 0.11, y + s * r * 0.5 + r * 0.11, z + r * 0.22, z + r * 0.26, yaw=a, tone=0.3)
    b.block(ROOF, x - r * 0.8, x + r * 0.8, y - r * 0.8, y + r * 0.8, z + 1, z + 3, show="T", tone=0.0)


def cooling(b, x, y, z, w=360, d=360, h=380, n=1):
    """Cooling towers in a row along x on a steel frame."""
    for k in range(n):
        x0, x1 = x + k * (w + 20), x + k * (w + 20) + w
        for px in (x0 + 12, x1 - 12):
            b.block(METAL, px - 9, px + 9, y, y + d, z + 40, z + 60)
            for py in (y + 12, y + d - 12):
                b.block(METAL, px - 7, px + 7, py - 7, py + 7, z, z + 40)
        b.block(METAL, x0, x1, y, y + d, z + 60, z + h, tone=0.6)
        for f in sides(rect(x0 + 25, x1 - 25, y + 25, y + d - 25)):
            b.bars(METAL, f, 0, f.length, z + 90 + np.arange(9) * (h * 0.055), z + 90 + np.arange(9) * (h * 0.055) + 7, 25, 32, "FTB", tone=0.3)
        fan(b, (x0 + x1) / 2, y + d / 2, z + h, min(w, d) * 0.40)
    b.tube(METAL, (x - 40, y + d * 0.3, z + 90), (x + n * (w + 20), y + d * 0.3, z + 90), 14, n=10)


def ahu(b, x0, x1, y0, y1, z, h=220):
    """An air handler: panelled box, intake hood, duct."""
    b.block(METAL, x0, x1, y0, y1, z + 25, z + h, tone=0.62)
    b.block(METAL, x0 - 4, x1 + 4, y0 - 4, y1 + 4, z + h, z + h + 6)
    n = max(2, int((x1 - x0) / 110))
    u = x0 + np.arange(1, n) * (x1 - x0) / n
    b.block(METAL, u - 2, u + 2, y0 - 3, y1 + 3, z + 25, z + h, show="NSEW", tone=0.35)
    b.block(METAL, x0 + 10, x0 + 28, y0 + 10, y1 - 10, z, z + 25)
    b.block(METAL, x1 - 28, x1 - 10, y0 + 10, y1 - 10, z, z + 25)
    b.block(METAL, x1, x1 + 70, y0 + 20, y1 - 20, z + h * 0.45, z + h - 10, tone=0.45)
    b.block(METAL, x1 + 30, x1 + 100, (y0 + y1) / 2 - 40, (y0 + y1) / 2 + 40, z, z + h * 0.6, tone=0.6)


def bulkhead(b, x0, x1, y0, y1, z, h=340, slot=WALL):
    """Stair or lift head with a door, a lamp and a hatch ladder."""
    b.block(slot, x0, x1, y0, y1, z, z + h, show="NESW")
    b.block(METAL, x0 - 10, x1 + 10, y0 - 10, y1 + 10, z + h, z + h + 12)
    b.block(METAL, x0 + 40, x0 + 140, y0 - 6, y0 + 2, z, z + 210, tone=0.3)
    b.block(METAL, x0 + 30, x0 + 150, y0 - 60, y0, z + 222, z + 230)
    b.block(GLASS, x0 + 80, x0 + 100, y0 - 14, y0 - 2, z + 232, z + 246, colour=WARM)
    for x in (x1 - 70, x1 - 30):
        b.block(METAL, x - 2, x + 2, y0 - 22, y0 - 18, z, z + h + 90)
    b.block(METAL, x1 - 70, x1 - 30, y0 - 22, y0 - 18, z + 30 + np.arange(int(h / 32)) * 32, z + 34 + np.arange(int(h / 32)) * 32)


def tank(b, x, y, z, r=190, h=380, legs=330):
    """The wooden water tank every old roof carries."""
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.tube(METAL, (x + sx * r * 0.72, y + sy * r * 0.72, z), (x + sx * r * 0.66, y + sy * r * 0.66, z + legs), 9, n=6)
        b.tube(METAL, (x + sx * r * 0.7, y - r * 0.7, z + 40), (x + sx * r * 0.68, y + r * 0.68, z + legs - 40), 4, n=5)
        b.tube(METAL, (x - r * 0.7, y + sx * r * 0.7, z + 40), (x + r * 0.68, y + sx * r * 0.68, z + legs - 40), 4, n=5)
    b.block(METAL, x - r * 1.05, x + r * 1.05, y + np.array([-0.7, 0, 0.7]) * r - 9, y + np.array([-0.7, 0, 0.7]) * r + 9, z + legs, z + legs + 20)
    a = np.arange(28) / 28 * 2 * math.pi
    b.tube(ROOF, (x, y, z + legs + 20), (x, y, z + legs + 20 + h), r, r * 0.96, 28, smooth=False)
    b.block(ROOF, x + np.cos(a) * r - 9, x + np.cos(a) * r + 9, y + np.sin(a) * r - 2, y + np.sin(a) * r + 2, z + legs + 20, z + legs + 16 + h, yaw=np.degrees(a) + 90, tone=b.rng.uniform(0.1, 0.9, 28))
    for k in range(7):
        q = z + legs + 40 + k * h * 0.13
        b.tube(METAL, (x, y, q), (x, y, q + 5), r + 4, n=28, caps=False)
    b.tube(ROOF, (x, y, z + legs + 20 + h), (x, y, z + legs + 20 + h + r * 0.62), r * 1.10, 6, 28, smooth=False)
    b.tube(METAL, (x, y, z), (x, y, z + legs + 20), 11, n=8)
    b.hit(x - r, x + r, y - r, y + r, z + legs, z + legs + h, roof=False)


def mast(b, x, y, z, h, r=26, rings=5):
    """An antenna mast in three steps with collars, dishes and red lamps."""
    zs = [z, z + h * 0.42, z + h * 0.74, z + h]
    for k in range(3):
        b.tube(METAL, (x, y, zs[k]), (x, y, zs[k + 1]), r * (1 - 0.30 * k), r * (0.80 - 0.30 * k), 12)
        b.tube(METAL, (x, y, zs[k] - 8), (x, y, zs[k] + 16), r * (1.45 - 0.3 * k), n=12)
        b.tube(GLASS, (x, y, zs[k + 1] - 16), (x, y, zs[k + 1] + 10), r * (1.0 - 0.22 * k), n=10, colour=RED)
    for k in range(rings):
        q, a = z + h * (0.08 + 0.32 * k / rings), k * 2.1
        p = np.array((x + math.cos(a) * r * 2.4, y + math.sin(a) * r * 2.4, q))
        b.tube(METAL, (x, y, q), p, 4, n=5)
        b.tube(METAL, p, p + np.array((math.cos(a), math.sin(a), 0)) * 22, r * 1.1, r * 1.5, 14)


def whips(b, x, y, z, n=4, h=520, span=90):
    for k in range(n):
        b.tube(METAL, (x + k * span, y, z), (x + k * span, y, z + h * (0.7 + 0.3 * ((k * 7) % 3) / 2)), 4, 2, 6)


def bmu(b, x, y, z, yaw, reach=620, h=260):
    """Window-cleaning rig: a carriage on rails with a jib and a cradle at its tip."""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    def w(a, e, up): return (x + a * c - e * s, y + a * s + e * c, z + up)
    b.block(METAL, x - 130, x + 130, y - 90, y + 90, z + 30, z + 130, yaw=yaw, tone=0.7)
    for e in (-70, 70):
        b.tube(METAL, w(-150, e, 15), w(150, e, 15), 10, n=6)
    b.tube(METAL, w(0, 0, 130), w(0, 0, h + 60), 30, 26, 12)
    b.tube(METAL, w(-170, 0, h + 40), w(reach, 0, h + 70), 22, 14, 8)
    b.block(METAL, w(-190, 0, 0)[0] - 50, w(-190, 0, 0)[0] + 50, w(-190, 0, 0)[1] - 45, w(-190, 0, 0)[1] + 45, z + h, z + h + 90, yaw=yaw, tone=0.3)
    b.tube(METAL, w(0, 0, h + 170), w(reach * 0.7, 0, h + 70), 4, n=5); b.tube(METAL, w(0, 0, h + 60), w(0, 0, h + 175), 9, n=6); b.tube(METAL, w(0, 0, h + 170), w(-170, 0, h + 70), 4, n=5)
    tip = w(reach, 0, h + 62)
    b.block(METAL, tip[0] - 14, tip[0] + 14, tip[1] - 130, tip[1] + 130, tip[2] - 8, tip[2] + 8, yaw=yaw)


def rails(b, poly, z, h=108, step=140, closed=True, slot=METAL, infill=None):
    """Post and rail, or glass balustrade (infill FROST)."""
    f = Face(poly, closed=closed)
    for i in range(len(f.P) - 1):
        g = Face([f.P[i], f.P[i + 1]])
        u = np.linspace(0, g.length, max(2, round(g.length / step)) + 1)
        b.bars(slot, g, np.maximum(u - 2.5, 0), np.minimum(u + 2.5, g.length), z, z + h, -5, 0, "FLRTK")
        b.bars(slot, g, 0, g.length, z + h, z + h + 6, -7, 2, "FLRTBK")
        if infill:
            b.sheet(g, 0, g.length, z + 8, z + h - 8, -1, FROST, 140); b.sheet(Face([f.P[i + 1], f.P[i]]), 0, g.length, z + 8, z + h - 8, 3, FROST, 140)
        else:
            b.bars(slot, g, 0, g.length, z + np.array([12.0, 45, 78]), z + np.array([15.0, 48, 81]), -4, -1, "FTBK")


def leaves(b, at, r, n, squash=0.8, size=(14, 26), slot="Leaf"):
    """A clump of foliage: folded leaves scattered through a ball."""
    g = b.rng
    d = g.normal(0, 1, (n, 3)) + (0, 0, 0.25)
    d /= np.linalg.norm(d, axis=1)[:, None]
    c = np.array(at, float) + d * (1, 1, squash) * r * g.uniform(0.45, 1.1, (n, 1))
    nrm = d + g.uniform(-0.6, 0.6, (n, 3)) + (0, 0, 0.4)
    nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    u = np.cross(nrm, g.normal(0, 1, (n, 3)))
    u /= np.linalg.norm(u, axis=1)[:, None]
    u *= g.uniform(*size, (n, 1))
    v = np.cross(nrm, u) * 0.5
    P = np.stack([c - u, c - v + nrm * 3, c + u, c + v + nrm * 3], 1)
    P = np.concatenate([P, P[:, ::-1]])                      # both sides
    shade = np.clip(0.5 + 0.35 * d[:, 2] + g.normal(0, 0.12, n), 0, 1)
    tone = np.concatenate([shade, shade * 0.6])
    b.quads(slot, P, np.broadcast_to(np.array([(0, 0), (0.5, 0), (0.5, 0.5), (0, 0.5)]), (2 * n, 4, 2)), np.stack([np.full((2 * n, 4), 9.0), np.broadcast_to(tone[:, None], (2 * n, 4))], 2))


def tree(b, x, y, z, h, bark=METAL):
    b.tube(bark, (x, y, z), (x + b.rng.uniform(-15, 15), y + b.rng.uniform(-15, 15), z + h * 0.6), h * 0.022, h * 0.012, 7)
    for k in range(5):
        a = k * 2.4 + b.rng.uniform(0, 1)
        leaves(b, (x + math.cos(a) * h * 0.14, y + math.sin(a) * h * 0.14, z + h * b.rng.uniform(0.55, 0.88)), h * b.rng.uniform(0.15, 0.21), 70)


def hedge(b, x0, x1, y0, y1, z, h=70, box=TRIM, tall=45):
    """A planter trough with shrubs."""
    b.block(box, x0, x1, y0, y1, z, z + tall)
    b.block(ROOF, x0 + 8, x1 - 8, y0 + 8, y1 - 8, z + tall - 3, z + tall + 1, show="T", tone=0.0)
    n = max(1, round(max(x1 - x0, y1 - y0) / 85))
    for k in range(n):
        t = (k + 0.5) / n
        leaves(b, (x0 + (x1 - x0) * (t if x1 - x0 > y1 - y0 else 0.5), y0 + (y1 - y0) * (0.5 if x1 - x0 > y1 - y0 else t), z + tall + h * 0.4), h * b.rng.uniform(0.55, 0.8), 55)


def plant(b, x0, x1, y0, y1, z, h=620, slot=METAL, towers=3, seed=0):
    """Rooftop machinery: a louvred penthouse with cooling towers on it, air handlers, pipes and a stair head."""
    p = rect(x0, x1, y0, y1)
    for f in sides(p):
        louvres(b, f, z + 60, z + h - 40, 300, 16, 24, slot, (12, 6), -10)
        b.bars(slot, f, 0, f.length, z, z + 60, -10, 4, "FT")
        b.bars(slot, f, 0, f.length, z + h - 40, z + h, -10, 6, "FTB")
    corners(b, slot, p, z, z + h, 6)
    roof(b, p, z + h, 60, 14, slot, slot)
    n = min(towers, max(1, int((x1 - x0 - 100) / 420)))
    if n: cooling(b, (x0 + x1) / 2 - n * 190, y0 + (y1 - y0) * 0.30, z + h, 360, min(360, (y1 - y0) * 0.5), 330, n)
    b.hit(x0, x1, y0, y1, z, z + h)


def deck(b, x0, x1, y0, y1, z, seed=1, units=4):
    """Loose machinery for the open part of a roof: air handlers, pipe runs, skylights, walkway pads."""
    g = np.random.default_rng(seed)
    for k in range(units):
        w, d = g.uniform(220, 420), g.uniform(140, 200)
        if x1 - x0 < w + 140 or y1 - y0 < d + 40: continue
        x, y = g.uniform(x0, x1 - w - 110), y0 + (y1 - y0 - d) * (k + g.uniform(0.2, 0.8)) / units
        ahu(b, x, x + w, y, y + d, z, g.uniform(150, 230))
    for k in range(3):
        y = g.uniform(y0, y1)
        b.tube(METAL, (x0, y, z + 24), (x1, y, z + 24), g.uniform(6, 12), n=8)
        u = np.arange(x0 + 60, x1, 240)
        b.block(METAL, u - 5, u + 5, y - 14, y + 14, z, z + 14)
    for k in range(6):
        x, y = g.uniform(x0, x1), g.uniform(y0, y1)
        b.tube(METAL, (x, y, z), (x, y, z + g.uniform(50, 120)), 10, n=8); b.tube(METAL, (x, y, z + 100), (x, y, z + 118), 18, 12, 8) if k % 2 else None


# ---------------------------------------------------------------- the towers

BUILD = {}


def building(width, depth, about, **skins):
    def keep(make):
        BUILD[make.__name__] = (make, width, depth, about, skins)
        return make
    return keep


def spread(length, n):
    return np.linspace(0, length, n + 1)


@building(4200, 3600, "Glass office tower with fine silver fins, notched corners and a glass podium in stone frames", Glass="Silver", Wall="Limestone", Trim="Granite", Metal="Alu", Roof="RoofDark")
def SM_Tower_01(b):
    base = rect(-2060, 2060, 40, 3560)
    lob, fh, nf = 900, 400, 6
    top = lob + nf * fh
    for f in sides(base):
        n = round(f.length / 820)
        ub = spread(f.length, n)
        front = f.n[0][1] < -0.5
        lobby(b, f, lob, 274, d=-70, doors=1 if front else 0)
        b.bars(WALL, f, np.maximum(ub - 55, 0), np.minimum(ub + 55, f.length), 0, lob, -70, 0, "FLR", cut=480)
        b.bars(WALL, f, 0, f.length, lob - 110, lob, -70, 6, "FTB")
        # Two storeys per stone frame, glass set deep inside.
        b.glass(f, spread(f.length, n * 5), lob, top, -55, fh, 2)
        punched(b, f, ub, lob + np.arange(4) * 800, (55, 55, 60, 60), WALL, 55, frame=(9, 14), lights=(5, 1), sill=None, sheet=False)
        b.bars(TRIM, f, np.repeat(ub[:-1] + 55, 3), np.repeat(ub[1:] - 55, 3), np.tile(lob + np.arange(3) * 800 + 365, n), np.tile(lob + np.arange(3) * 800 + 440, n), -55, -34, "FTB")
    canopy(b, -520, 520, 260, 480, 40, y=-30)
    roof(b, base, top, 120, 40)
    b.hit(-2060, 2060, 40, 3560, 0, top)
    s, c = (-1700, 1700, 330, 3270), 260
    x0, x1, y0, y1 = s
    shaft = np.array([(x0 + c, y0), (x1 - c, y0), (x1 - c, y0 + c), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0 + c, y1 - c), (x0, y1 - c), (x0, y0 + c), (x0 + c, y0 + c)], float)
    fh, z = 410, top
    for count, what in ((22, "glass"), (2, "plant"), (22, "glass"), (1, "plant")):
        for f in sides(shaft):
            if what == "glass":
                long = f.length > 600
                curtain(b, f, z, count, fh, 150 if long else 130, 62, 48, (5, 12), (5, 9), GLASS, 2, 4 if long else 2, floor=int(z / fh), fin=(30, 3.2, 2) if long else (12, 3, 1))
            else:
                louvres(b, f, z, z + count * fh, 300, 20, 26)
        corners(b, METAL, shaft, z, z + count * fh, 12)
        z += count * fh
    b.band(METAL, shaft, [(0, 0), (34, 0), (34, 26), (0, 26)], [top + 22 * 410, top + 24 * 410, top + 46 * 410])
    # The fins run on past the roof as an open screen.
    for f in sides(shaft):
        n = max(2, round(f.length / 75))
        u = np.linspace(0, f.length, n + 1)
        b.bars(METAL, f, np.maximum(u - 1.6, 0), np.minimum(u + 1.6, f.length), z, z + 760, 8, 30, "FLRTK", cut=760)
        b.bars(METAL, f, 0, f.length, z + np.array([240.0, 500, 740]), z + np.array([252.0, 512, 760]), 0, 9, "FTBK")
    roof(b, inset(shaft, 20), z, 110, 24, METAL)
    b.hit(x0, x1, y0, y1, top, z)
    plant(b, -900, 900, 1000, 2500, z, 560)
    bmu(b, 1250, 700, z, -90, 560, 300)
    whips(b, -1300, 2700, z, 4, 900)
    for px, py in ((x0 + c, y0 + c), (x1 - c, y1 - c)):
        b.tube(GLASS, (px, py, z + 760), (px, py, z + 800), 12, n=8, colour=RED)


@building(4600, 2800, "Black steel and bronze glass slab on columns", Glass="BronzeGlass", Wall="Granite", Trim="Travertine", Metal="BlackSteel", Roof="RoofDark")
def SM_Tower_02(b):
    slabp = rect(-2250, 2250, 60, 2740)
    lob, fh, nf = 950, 385, 36
    inner = rect(-1700, 1700, 560, 2240)
    for f in sides(inner):
        lobby(b, f, lob, 283, nv=2, doors=2 if f.n[0][1] < -0.5 else 0, mull=(7, 16))
    b.block(TRIM, -1500, 1500, 1050, 1750, 0, lob - 6, show="NESW")
    b.cap(TRIM, slabp, lob, up=False)
    xs, ys = np.linspace(-2170, 2170, 6), np.array([140.0, 1400, 2660])
    x, y = grid(xs, ys)
    b.block(METAL, x - 42, x + 42, y - 42, y + 42, 0, lob, show="NESW")
    b.block(METAL, x - 60, x + 60, y - 6, y + 6, 0, lob, show="NESW"); b.block(METAL, x - 6, x + 6, y - 60, y + 60, 0, lob, show="NESW")
    lx, ly = grid(np.arange(-2000, 2001, 250.0), (300, 2500))
    b.block(GLASS, lx - 16, lx + 16, ly - 16, ly + 16, lob - 3, lob + 1, show="B", colour=WARM)
    b.cap(TRIM, rect(-2300, 2300, 0, 2800), 14); b.band(TRIM, rect(-2300, 2300, 0, 2800), [(0, 0), (0, 14)])
    z = lob
    for count, what in ((17, "glass"), (1, "plant"), (18, "glass"), (2, "plant")):
        for f in sides(slabp):
            if what == "glass":
                curtain(b, f, z, count, fh, 150, 70, 60, (3, 15), (6, 7), METAL, 5, 3, floor=int(z / fh), flange=(12, 2.5))
            else:
                louvres(b, f, z, z + count * fh, 150, 18, 20, post=(12, 17))
        corners(b, METAL, slabp, z, z + count * fh, 17.5)
        z += count * fh
    b.band(METAL, slabp, [(0, 0), (22, 0), (22, 46), (0, 46)], [lob - 10, z - 20])
    roof(b, slabp, z, 90, 26, METAL)
    b.hit(-2250, 2250, 60, 2740, lob, z)
    b.hit(-1700, 1700, 560, 2240, 0, lob, roof=False)
    for x in xs:
        for y in (140, 2660): b.boxes.append((x - 60, x + 60, y - 60, y + 60, 0, lob))
    plant(b, -1500, 1500, 760, 2040, z, 640, towers=4)
    deck(b, -2100, -1600, 300, 2500, z, 3, 3)
    bmu(b, 1850, 420, z, -90, 520, 280)
    mast(b, 1700, 2350, z, 1500, 20)


@building(4000, 4000, "Limestone tower of 1930 with setbacks, dark metal shafts and a lit lantern crown", Glass="Old", Wall="Limestone", Trim="LimestoneDark", Metal="Bronze", Roof="RoofDark")
def SM_Tower_03(b):
    b.floor = 0
    def tier(x, y0, y1, z0, nf, fh, bay=196, rise=170, **k):
        p = rect(-x, x, y0, y1)
        for f in sides(p):
            deco(b, f, z0, nf, fh, bay, floor=int(z0 / fh), rise=rise, **k)
        z = z0 + nf * fh
        b.band(WALL, p, [(-34, -2), (-34, 95), (-60, 95), (-60, 0)], [z])
        b.cap(ROOF, inset(p, 58), z + 1)
        b.band(TRIM, p, [(-6, -34), (4, -34), (4, -18), (-6, -18)], [z])
        b.hit(-x, x, y0, y1, z0, z)
        return z
    base = rect(-1970, 1970, 30, 3970)
    # Granite-faced base: tall arched openings between the piers.
    lob = 1240
    for f in sides(base):
        n = round(f.length / 656)
        ub = spread(f.length, n)
        punched(b, f, ub, [0, lob], (120, 120, 60, 200), TRIM, 90, frame=(14, 20), lights=(5, 5), sill=None, kind=LOBBY, nu=3, nv=4, tones=0.05)
        arches(b, f, ub[:-1] + 120, ub[1:] - 120, lob - 420, 215, lob - 200, 0, 90, TRIM, 16, WALL)
        b.bars(TRIM, f, np.maximum(ub - 70, 0), np.minimum(ub + 70, f.length), 0, lob, 0, 26, "FLRT", cut=480)
        u = np.concatenate([ub - 60, ub + 45])
        b.bars(WALL, f, np.clip(u, 0, f.length), np.clip(u + 15, 0, f.length), 180, lob - 60, 26, 32, "FLRTB")
    b.band(WALL, base, [(0, -70), (34, -52), (34, -30), (44, -22), (44, 0), (0, 10)], [lob])
    b.block(METAL, -330, 330, -130, 40, 470, 520); b.block(METAL, -340, 340, -138, -126, 440, 560)
    f = Face([(-330, -138), (330, -138)])
    b.bars(METAL, f, np.arange(8, 660, 26), np.arange(8, 660, 26) + 9, 452, 580, 0, 7, "FLRTB")
    b.block(GLASS, np.arange(-280, 281, 140.0) - 12, np.arange(-280, 281, 140.0) + 12, -60, -36, 468, 471, show="B")
    b.boxes.append((-340, 340, -138, 40, 440, 560))
    b.hit(-1970, 1970, 30, 3970, 0, lob, roof=False)
    z = tier(1970, 30, 3970, lob, 14, 400, wide=130)
    z = tier(1610, 390, 3610, z, 11, 400)
    z = tier(1270, 730, 3270, z, 13, 400)
    z = tier(1010, 990, 3010, z, 7, 400, rise=260)
    # Crown: octagonal drums stepping in, glowing slots between stone ribs, copper-dark cap and needle.
    cy = 2000
    def octagon(r): return np.array([(r * math.cos(math.radians(22.5 + 45 * k)), cy + r * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)])
    for r, h, slots in ((860, 620, 3), (700, 560, 3), (540, 760, 2)):
        o = octagon(r)
        for f in sides(o):
            ub = spread(f.length, slots)
            b.sheet(f, ub[:-1], ub[1:], z, z + h, -40, LAMP, 100, WARM)
            b.bars(WALL, f, np.maximum(ub - 34, 0), np.minimum(ub + 34, f.length), z, z + h, -40, 0, "FLR")
            b.bars(METAL, f, np.repeat((ub[:-1] + ub[1:]) / 2 - 4, 1), np.repeat((ub[:-1] + ub[1:]) / 2 + 4, 1), z, z + h, -40, -20, "FLR")
            b.bars(METAL, f, 0, f.length, z + np.arange(1, int(h / 140)) * 140, z + np.arange(1, int(h / 140)) * 140 + 10, -40, -24, "FTB")
            b.bars(WALL, f, np.maximum(ub - 34, 0) + 8, np.minimum(ub + 34, f.length) - 8, z + h, z + h + 90, -50, 6, "FLRTK")
        b.band(WALL, o, [(-40, -90), (0, -90), (0, 0), (-60, 0)], [z + h])
        b.band(TRIM, o, [(0, -96), (12, -90), (12, -70), (0, -64)], [z + h])
        b.cap(ROOF, inset(o, 30), z + h + 1)
        b.hull(o, z, z + h, roof=r > 800)
        z += h
    o = octagon(400)
    f = Face(o, closed=True)
    for (r0, z0), (r1, z1) in zip(((400, 0), (330, 260), (210, 520), (90, 760)), ((330, 260), (210, 520), (90, 760), (40, 900))):
        for k in range(8):
            a, c = [octagon(r)[[k, (k + 1) % 8]] for r in (r0, r1)]
            P = np.array([[(*a[0], z + z0), (*a[1], z + z0), (*c[1], z + z1), (*c[0], z + z1)]])
            b.quads(METAL, P, np.array([[(0, 0), (3, 0), (2, 2.6), (1, 2.6)]]), np.array([[(2.6, 0.5), (2.6, 0.5), (0, 0.5), (0, 0.5)]]))
            b.tube(METAL, P[0][0], P[0][3], 9, n=6)
    b.hull(o, z, z + 760, octagon(90))
    mast(b, 0, cy, z + 880, 2300, 34, 0)
    bmu(b, 1420, 700, 1240 + 25 * 400, -90, 360, 240)
    for sx in (-1, 1):
        cooling(b, sx * 1790 - 75, 3650, lob + 14 * 400, 150, 220, 260)


@building(3800, 3800, "Twisting glass tower with cut corners and a slanted top", Glass="Blue", Wall="Limestone", Trim="Granite", Metal="Alu", Roof="RoofPale")
def SM_Tower_04(b):
    base = rect(-1870, 1870, 30, 3770)
    lob, top = 1000, 2360
    for f in sides(base):
        n = round(f.length / 460)
        ub = spread(f.length, n)
        lobby(b, f, lob, 230, d=-40, doors=2 if f.n[0][1] < -0.5 else 0, nv=2)
        curtain(b, f, lob, 3, (top - lob) / 3, 230, 60, 40, (6, 16), (5, 10), GLASS, 3, 3, floor=2)
        # Raked stone blades over the whole podium.
        b.bars(WALL, f, np.maximum(ub - 16, 0), np.minimum(ub + 16, f.length), 0, top, -40, 52, "FLRT", cut=480)
    canopy(b, -700, 700, 330, 460, 36, y=-20)
    roof(b, base, top, 110, 40)
    b.hit(-1870, 1870, 30, 3770, 0, top)
    H, half, cut, cy = 30400, 1660, 400, 1900
    oct8 = np.array([(-half + cut, -half), (half - cut, -half), (half, -half + cut), (half, half - cut), (half - cut, half), (-half + cut, half), (-half, half - cut), (-half, -half + cut)], float) + (0, cy)

    def warp(z, xy):
        t = np.clip((z - top) / (H - top), 0, 1)
        a, s = np.radians(78) * t, 1 - 0.24 * t
        x, y = xy[:, 0] * s, (xy[:, 1] - cy) * s
        return np.stack([x * np.cos(a) - y * np.sin(a), cy + x * np.sin(a) + y * np.cos(a)], 1)
    mark = b.mark()
    fh = 410
    nf = int((H - top) / fh)
    z = top
    for count, what in ((26, "glass"), (2, "plant"), (nf - 28, "glass")):
        for f in sides(oct8, warp):
            if what == "glass":
                curtain(b, f, z, count, fh, 166, 60, 44, (4.5, 9), (5, 6), GLASS, 2, 3, floor=int(z / fh), cut=1)
            else:
                zs = z + np.arange(count * 2) * fh / 2
                for q in zs: louvres(b, f, q, q + fh / 2, 332, 14, 34, post=None)
        z += count * fh
    zs = np.linspace(top, z, nf + 1)
    for k in range(8):                                       # bright metal edges make the twist readable
        f = Face(oct8, closed=True, warp=warp)
        p, v = f.P[k], f.V[k]
        for q0, q1 in ((-f.n[k - 1], v), (v, f.n[k])):
            g = Face([p + (f.n[k - 1] * 16 if q1 is v else v * 24) , p + (v * 24 if q1 is v else f.n[k] * 16)], warp=warp)
            b.bars(METAL, g, 0, g.length, zs[:-1], zs[1:], 0, 0, "F", ledge=z)
    # Cut the head off along a slope and close it with a rim, a glass roof and its beams.
    slope = np.array((0.30, -0.20, 1.0))
    off = slope @ np.array((0, cy, H - 1500))
    b.clip(mark, slope, off)
    loop = Face(oct8, closed=True, warp=warp)
    def rim(d, lift=0.0, n=6):
        out = []
        for k in range(8):
            for t in np.arange(n) / n:
                u = np.array([loop.cum[k] + (loop.cum[k + 1] - loop.cum[k]) * t])
                q = np.array([H - 1500.0])
                for _ in range(12):
                    p = loop.at(u, q, np.array([float(d)]))[0]
                    q = np.array([(off - slope[:2] @ p[:2])])
                out.append((p[0], p[1], q[0] + lift))
        return np.array(out)
    def strip(slot, A, B, **k):
        P = np.stack([A, np.roll(A, -1, 0), np.roll(B, -1, 0), B], 1)
        w = np.zeros(len(A))
        b.plan(slot, P, (w, w + 100, w + 100, w), (w, w, w + 60, w + 60), None, w + 0.5, **k)
    strip(METAL, rim(24, -70), rim(24, 60)); strip(METAL, rim(24, 60), rim(-40, 60)); strip(METAL, rim(-40, 60), rim(-40, -30)); strip(GLASS, rim(25, 14), rim(25, 26), colour=COOL)
    inner = rim(-38, -20)
    T = np.array(triangles(inner[:, :2]))
    P = inner[T]; P = np.concatenate([P, P[:, 2:3]], 1)
    b.quads(ROOF, P, P[:, :, :2] / 100, np.broadcast_to((9.0, 0.5), P.shape[:2] + (2,)))
    x0, y0 = inner[:, 0].min(), inner[:, 1].min()
    for k in range(1, 12):                                   # beams over the sloping roof
        x = x0 + (inner[:, 0].max() - x0) * k / 12
        ys = [a[1] + (c[1] - a[1]) * (x - a[0]) / (c[0] - a[0]) for a, c in zip(inner, np.roll(inner, -1, 0)) if (a[0] - x) * (c[0] - x) < 0]
        if len(ys) == 2:
            e = [(x, y, off - slope[0] * x - slope[1] * y + 14) for y in sorted(ys)]
            b.tube(METAL, e[0], e[1], 14, n=4, smooth=False)
    for q0, q1 in zip(np.linspace(top, H - 2300, 9)[:-1], np.linspace(top, H - 2300, 9)[1:]):
        A, B = [loop.at(loop.cum[:-1], np.full(8, q), np.zeros(8))[:, :2] for q in (q0, q1)]
        b.hull(A, q0, q1, B)
    A = loop.at(loop.cum[:-1], np.full(8, H - 2300), np.zeros(8))[:, :2]
    b.hull(A, H - 2300, off - slope[0] * A[:, 0] - slope[1] * A[:, 1], A, roof=True)
    peak = rim(-40, 60); peak = peak[peak[:, 2].argmax()]
    mast(b, peak[0] * 0.93, cy + (peak[1] - cy) * 0.93, peak[2] - 60, 1500, 22, 3)
    deck(b, -1700, 1700, 60, 220, top, 5, 1)
    for x in np.arange(-1650, 1651, 330.0):
        hedge(b, x - 120, x + 120, 70, 150, top, 80, WALL)


@building(2600, 2600, "Very slim residential tower: a deep concrete grid with open wind floors", Glass="Clear", Wall="ConcreteWhite", Trim="Limestone", Metal="Bronze", Roof="=Wall")
def SM_Tower_05(b):
    base = rect(-1270, 1270, 30, 2570)
    lob, fh = 760, 370
    top = lob + 5 * fh
    for f in sides(base):
        ub = spread(f.length, 5)
        lobby(b, f, lob, 254, d=-60, doors=1 if f.n[0][1] < -0.5 else 0, nv=2)
        b.bars(TRIM, f, np.maximum(ub - 45, 0), np.minimum(ub + 45, f.length), 0, lob, -60, 0, "FLR", cut=480)
        b.bars(TRIM, f, 0, f.length, lob - 90, lob, -60, 5, "FTB")
        punched(b, f, spread(f.length, 10), lob + np.arange(6) * fh, (38, 38, 45, 45), TRIM, 34, lights=(2, 1), sill=(5, 6), per=2, floor=2)
    canopy(b, -330, 330, 280, 420, 30, y=-10)
    roof(b, base, top, 115, 34, TRIM)
    b.hit(-1270, 1270, 30, 2570, 0, top)
    s, y0 = 960, 340
    z, floor, fh, deep = top, 8, 385, 62
    segments = ((14, "home", 5), (2, "wind", 5), (14, "home", 5), (2, "wind", 5), (14, "home", 5), (2, "wind", 5), (13, "home", 4), (2, "wind", 4), (12, "home", 3), (3, "wind", 3))
    for k, (count, what, wide) in enumerate(segments):
        shaft = rect(-s, s, y0, y0 + wide * 384)
        h = count * fh
        zs = z + np.arange(count + 1) * fh
        if k and wide != segments[k - 1][2]:                 # terrace on the part that stops here
            back = rect(-s, s, y0 + wide * 384, y0 + segments[k - 1][2] * 384)
            roof(b, back, z, 70, 48, WALL)
            b.roofs.append(dict(z=round(z, 1), x0=-s, x1=s, y0=y0 + wide * 384.0, y1=y0 + segments[k - 1][2] * 384.0))
            hedge(b, -s + 120, s - 120, back[2][1] - 170, back[2][1] - 80, z, 80, WALL, 50)
        for f in sides(shaft):
            n = round(f.length / 384)
            ub = spread(f.length, n)
            b.bars(WALL, f, np.maximum(ub - 48, 0), np.minimum(ub + 48, f.length), z, z + h, -deep, 0, "FLR", cut=1440, ledge=z + h, tone=0.5 + b.rng.normal(0, 0.05, n + 1))
            i, j = [v.astype(int) for v in grid(np.arange(n), np.arange(count + 1))]
            odd = j % 2 == 1                                 # every second beam lies back, so the grid reads two storeys tall
            half = np.where(odd, 24, 46)
            b.bars(WALL, f, ub[i] + 48, ub[i + 1] - 48, np.maximum(zs[j] - half, z), np.minimum(zs[j] + half, z + h), -deep, np.where(odd, -26, 0), "FTB", ledge=zs[j] + half)
            if what == "home":
                b.glass(f, ub, z, z + h, -deep, fh, 1, 2, 1, HOME, floor)
                a, e = ub[i] + 48, ub[i + 1] - 48
                m = j < count
                c, z0, z1 = ((a + e) / 2)[m], (zs[j] + half)[m], (zs[np.minimum(j + 1, count)] - np.where(odd, 46, 24))[m]
                b.bars(METAL, f, c - 4, c + 4, z0, z1, -deep, -deep + 9, "FLR")
                for u in (a[m], e[m] - 6): b.bars(METAL, f, u, u + 6, z0, z1, -deep, -deep + 8, "FLR")
                b.bars(METAL, f, a[m], e[m], z0, z0 + 7, -deep, -deep + 8, "FT")
                b.bars(METAL, f, a[m], e[m], z1 - 7, z1, -deep, -deep + 8, "FB")
        floor += count
        if what == "wind":
            y1, cy = y0 + wide * 384, y0 + wide * 192
            for q in zs: b.block(WALL, -s + deep, s - deep, y0 + deep, y1 - deep, q - 24, q + 24, show="TB")
            b.tube(WALL, (0, cy, z), (0, cy, z + h), 400, n=28, caps=False)
            a = np.arange(6) * 60.0
            x, y = np.cos(np.radians(a)) * 420, cy + np.sin(np.radians(a)) * 420
            b.block(GLASS, x - 5, x + 5, y - 5, y + 5, z + 40, z + h - 60, colour=WARM)
            for q in zs[1:-1]:                               # guard rails on the open floors
                rails(b, inset(shaft, 50), q + 24, 100, 380)
        b.hit(-s, s, y0, y0 + wide * 384, z, z + h, roof=k == len(segments) - 1)
        z += h
    roof(b, shaft, z, 60, 48, WALL)
    b.block(WALL, -420, 420, y0 + 330, y0 + 900, z, z + 420, show="NESWT"); b.boxes.append((-420, 420, y0 + 330, y0 + 900, z, z + 420))
    bmu(b, 660, y0 + 300, z, -70, 560, 340)
    whips(b, -350, y0 + 800, z + 420, 3, 600)
    b.tube(GLASS, (0, y0 + 600, z + 420), (0, y0 + 600, z + 470), 14, n=8, colour=RED)


@building(4400, 4000, "Stack of shifted glass boxes, each with its own skin, gardens on the ledges", Glass="Silver", Wall="ConcreteWhite", Metal="DarkMetal", Roof="RoofPale")
def SM_Tower_06(b):
    stack = ((-2170, 2170, 30, 3970, 0, 9, "lobby"), (-1460, 2170, 360, 3700, 1, 11, "fins"), (-2170, 1180, 560, 3560, 2, 12, "bands"), (-900, 1960, 260, 3180, 3, 11, "frames"), (-1720, 860, 820, 3080, 4, 9, "fins"))
    z = 0
    fh = 400
    for n, (x0, x1, y0, y1, k, nf, what) in enumerate(stack):
        p = rect(x0, x1, y0, y1)
        z0 = z
        if what == "lobby":
            for f in sides(p):
                lobby(b, f, 800, 310, doors=2 if f.n[0][1] < -0.5 else 0, nv=2, mull=(8, 26))
                curtain(b, f, 800, 7, fh, 155, 70, 50, (6, 12), (5, 8), GLASS, 3, 4, floor=2)
                b.bars(WALL, f, 0, f.length, 800 - 64, 800 + 40, 0, 34, "FTB")
            corners(b, METAL, p, 0, 3600, 26)
            z = 3600
        else:
            z += 60                                          # shadow gap between the boxes
            b.block(METAL, x0 + 120, x1 - 120, y0 + 120, y1 - 120, z - 60, z, show="NESW")
            b.cap(METAL, p, z, up=False)
            for f in sides(p):
                if what == "fins":
                    curtain(b, f, z, nf, fh, 150, 55, 45, (6, 13), (4, 8), GLASS, 2, 4, floor=int(z / fh), fin=(24, 4, 1))
                elif what == "bands":
                    curtain(b, f, z, nf, fh, 230, 50, 50, (4, 6), None, None, 2, 2, floor=int(z / fh))
                else:
                    b.glass(f, f.split(148), z, z + nf * fh, -46, fh, 3, floor=int(z / fh))
                    punched(b, f, f.split(444), z + np.arange(nf + 1) * fh, (16, 16, 26, 26), WALL, 46, frame=(6, 10), lights=(3, 1), sill=None, sheet=False, reveal=METAL)
            if what == "bands":
                b.band(WALL, p, [(0, -52), (30, -46), (34, -30), (34, 38), (30, 50), (0, 56)], z + np.arange(1, nf) * fh)
            corners(b, METAL, p, z, z + nf * fh, 13) if what != "frames" else None
            z += nf * fh
        b.band(METAL, p, [(0, 0), (30, 0), (30, 40), (0, 40)], [z - 40])
        roof(b, p, z, 40, 20, METAL)
        b.hit(x0, x1, y0, y1, z0, z)
        rails(b, inset(p, 30), z + 40, 100, 150, infill=FROST)
        if n + 1 < len(stack):                               # terraces where the next box leaves the roof free
            a0, a1, c0, c1 = stack[n + 1][:4]
            for tx0, tx1 in ((x0, a0), (a1, x1)):
                if tx1 - tx0 > 300:
                    for y in np.arange(y0 + 120, y1 - 400, 520.0):
                        hedge(b, tx0 + 90, tx1 - 90, y, y + 110, z, 90, WALL, 55)
                    for y in np.arange(y0 + 380, y1 - 300, 1040.0):
                        tree(b, (tx0 + tx1) / 2, y, z + 5, 560)
            if c0 - y0 > 150:
                for x in np.arange(max(x0, a0) + 80, min(x1, a1) - 300, 420.0):
                    hedge(b, x, x + 280, y0 + 70, y0 + 150, z, 80, WALL, 50)
            lx = np.arange(max(x0, a0) + 200, min(x1, a1) - 100, 300.0)
            b.block(GLASS, lx - 60, lx + 60, stack[n + 1][2] + 60, stack[n + 1][2] + 66, z + 57, z + 61, show="B", colour=WARM)
    canopy(b, -900, 500, 300, 520, 40, y=30)
    plant(b, -1350, 500, 1300, 2600, z, 520)
    deck(b, -1600, 700, 950, 1200, z, 8, 1)
    bmu(b, 560, 1050, z, -90, 420, 260)
    mast(b, -1450, 2850, z, 1700, 22)


def loft(b, f, z0, nf, fh, bay, floor, win=(50, 50, 85, 55), lights=(4, 3), pier=(44, 16), blank=None, kind=OFFICE):
    """Brick bays with big steel sash windows between projecting piers."""
    ub = f.split(bay)
    zb = z0 + np.arange(nf + 1) * fh
    mask = None
    if blank is not None:
        mask = np.ones((len(ub) - 1, nf), bool); mask[blank] = False
    punched(b, f, ub, zb, win, WALL, 26, lights=lights, frame=(5, 7), sill=(9, 11), lintel=(3, 26, 12), mask=mask, kind=kind, floor=floor, nu=lights[0], nv=lights[1])
    b.bars(WALL, f, np.maximum(ub - pier[0], 0), np.minimum(ub + pier[0], f.length), z0, z0 + nf * fh, 0, pier[1], "FLR", cut=480, ledge=z0 + nf * fh)
    i, j = [v.astype(int) for v in grid(np.arange(len(ub) - 1), np.arange(nf))]
    b.bars(WALL, f, ub[i] + pier[0] + 26, ub[i + 1] - pier[0] - 26, zb[j] + 14, zb[j] + win[2] - 24, 0, 4, "FLRTB")          # raised brick panel under each window


@building(3400, 3000, "Dark red brick and steel loft tower with water tanks", Glass="Old", Wall="BrickRed", Trim="LimestoneDark", Metal="BlackSteel", Roof="RoofDark")
def SM_Tower_07(b):
    base = rect(-1670, 1670, 30, 2970)
    lob, fh = 720, 400
    for f in sides(base):
        ub = f.split(556)
        punched(b, f, ub, [0, lob], (70, 70, 70, 110), TRIM, 45, frame=(9, 12), lights=(4, 3), sill=None, kind=LOBBY, nu=4, nv=3)
        b.bars(TRIM, f, np.maximum(ub - 44, 0), np.minimum(ub + 44, f.length), 0, lob, 0, 16, "FLR", cut=480)
    b.band(TRIM, base, [(0, -30), (26, -22), (26, 0), (16, 12), (0, 12)], [lob])
    z = lob
    for f in sides(base): loft(b, f, z, 17, fh, 556, 2)
    z += 17 * fh
    def cornice(p, z):
        b.band(WALL, p, [(16, -120), (24, -110), (24, -80), (32, -70), (32, -40), (0, -40)], [z])
        for f in sides(p):
            u = np.arange(20, f.length - 20, 46.0)
            b.bars(WALL, f, u, u + 22, z - 60, z - 14, 0, 40, "FLRB")
        b.band(TRIM, p, [(0, -14), (46, -14), (52, 0), (52, 14), (0, 22)], [z])
    cornice(base, z)
    roof(b, base, z, 120, 34)
    b.hit(-1670, 1670, 30, 2970, 0, z)
    up = rect(-1260, 1260, 330, 2560)
    for f in sides(up): loft(b, f, z, 8, fh, 504, 19)
    deck(b, -1600, -1320, 200, 2700, z, 4, 1)
    ahu(b, 1330, 1560, 500, 700, z); ahu(b, 1330, 1560, 1300, 1500, z)
    z1 = z + 8 * fh
    cornice(up, z1)
    roof(b, up, z1, 110, 34)
    b.hit(-1260, 1260, 330, 2560, z, z1)
    # Steel and glass workshop storey on top, braced frame around the tanks.
    pent = rect(-900, 500, 700, 2200)
    for f in sides(pent): curtain(b, f, z1, 2, 380, 175, 30, 30, (8, 14), (7, 10), METAL, 5, 2, floor=28)
    corners(b, METAL, pent, z1, z1 + 760, 14)
    roof(b, pent, z1 + 760, 50, 16, METAL)
    b.hit(-900, 500, 700, 2200, z1, z1 + 760)
    for x in (640, 1120):
        for y in (760, 1500, 2240):
            b.block(METAL, x - 11, x + 11, y - 11, y + 11, z1, z1 + 760)
    for y in (760, 1500, 2240): b.block(METAL, 640, 1120, y - 9, y + 9, z1 + 740, z1 + 764)
    for x in (640, 1120):
        b.block(METAL, x - 9, x + 9, 760, 2240, z1 + 740, z1 + 764)
        b.tube(METAL, (x, 760, z1 + 20), (x, 1500, z1 + 740), 6, n=5); b.tube(METAL, (x, 1500, z1 + 740), (x, 2240, z1 + 20), 6, n=5)
    tank(b, 880, 1120, z1 + 764, 185, 370, 60); tank(b, 880, 1880, z1 + 764, 185, 370, 60)
    bulkhead(b, -1150, -940, 1200, 1700, z1, 320)
    cooling(b, -760, 1300, z1 + 760, 330, 330, 300, 2)
    canopy(b, -278, 278, 240, 430, 26, y=14, rods=230)


@building(3200, 3000, "Hotel with round corners: white bands, ribbon windows, roof bar", Glass="Smoke", Wall="ConcreteWhite", Trim="=Wall", Metal="Brass", Roof="RoofPale")
def SM_Tower_08(b):
    b.soft = 15
    plan = rounded(-1560, 1560, 50, 2950, 640, 184, 10)
    f = Face(plan, closed=True)
    lob, fh, nf = 1060, 345, 33
    b.glass(f, f.cum, 0, 640, -60, 640, 2, 1, 2, LOBBY); b.glass(f, f.cum, 640, lob, -60, 420, 2, 1, 1, HOME, 1)
    um = f.cum[:-1]
    b.bars(METAL, f, um - 4, um + 4, 0, lob, -60, -36, "FLR")
    k = np.arange(0, len(um), 3)
    b.bars(TRIM, f, um[k] - 34, um[k] + 34, 0, lob, -60, 0, "FLR", cut=480)
    b.band(METAL, plan, [(-60, 0), (-40, 0), (-40, 14), (-60, 14)], [300, 620, 800]); b.band(TRIM, plan, [(-60, 640), (4, 640), (4, 700), (-60, 700)])
    zb = lob + np.arange(nf + 1) * fh
    b.glass(f, f.cum, lob, zb[-1], -22, fh, 2, 1, 1, HOME, 3)
    lip = [(-22, -78), (10, -74), (17, -64), (19, -50), (19, 40), (16, 54), (8, 62), (-22, 66)]
    b.band(WALL, plan, lip, zb[1:-1]); b.band(WALL, plan, [(-60, -80), (28, -74), (34, -60), (34, 50), (28, 62), (-22, 66)], [lob, zb[-1]])
    g = b.rng
    i, j = [v.astype(int) for v in grid(np.arange(len(um)), np.arange(nf))]
    b.bars(METAL, f, um[i] - 3, um[i] + 3, zb[j] + 60, zb[j + 1] - 70, -22, -10, "FLR")
    solid = g.random(len(i)) < 0.20                          # brass-lined panels break the ribbon here and there
    a, e = f.cum[i][solid], f.cum[i + 1][solid]
    mid = (a + e) / 2
    b.bars(METAL, f, mid - (e - a) * 0.22, mid + (e - a) * 0.22, zb[j][solid] + 60, zb[j + 1][solid] - 70, -22, -6, "FLR", tone=0.5 + g.normal(0, 0.1, solid.sum()))
    z = zb[-1]
    roof(b, plan, z, 70, 24, WALL)
    rails(b, inset(plan, 12), z + 70, 70, 300)
    c = 640 * (1 - math.sqrt(0.5))
    b.hit(-1560 + c, 1560 - c, 50 + c, 2950 - c, 0, z); b.hull(rounded(-1560, 1560, 50, 2950, 640, 4000, 3), 0, z, roof=False)
    # Roof bar: glass pavilion under a wide floating roof with a lit edge.
    bar = rounded(-1000, 1000, 620, 2100, 420, 200, 6)
    h = Face(bar, closed=True)
    b.glass(h, h.cum, z, z + 420, 0, 420, 3, 1, 1, LOBBY)
    b.bars(METAL, h, h.cum[:-1] - 4, h.cum[:-1] + 4, z, z + 420, 0, 12, "FLR")
    wide = inset(bar, -260)
    slab(b, WALL, wide, z + 420, z + 456)
    edge = Face(wide, closed=True)
    b.sheet(edge, edge.cum[:-1], edge.cum[1:] - 1e-6, z + 433, z + 443, 1, LAMP, 100, WARM)
    b.hit(-1260, 1260, 360, 2360, z + 420, z + 456)
    b.hit(-1000, 1000, 620, 2100, z, z + 420, roof=False)
    plant(b, -520, 520, 900, 1800, z + 456, 420, WALL, towers=0)
    for x in np.arange(-1100, 1101, 366.0):
        hedge(b, x - 130, x + 130, 170, 250, z, 70, TRIM, 50); hedge(b, x - 130, x + 130, 2740, 2820, z, 70, TRIM, 50)
    # Marquee and the tall blade sign.
    canopy(b, -620, 620, 330, 500, 46, y=60)
    b.sheet(Face([(-620, -277), (620, -277)]), 0, 1240, 512, 534, 0, LAMP, 100, WARM)
    b.block(METAL, 1130, 1160, -190, 90, 1500, 5200, tone=0.4)
    for x, s in ((1129, "W"), (1161, "E")):
        b.block(GLASS, min(x, x), x + 0.1, -170, -20, 1540 + np.arange(18) * 200.0, 1540 + np.arange(18) * 200.0 + 170, show=s, colour=WARM)


@building(5000, 3800, "Brutalist concrete: deep cast windows, blind shafts, heavy crown", Glass="Smoke", Wall="Concrete", Trim="ConcreteDark", Metal="DarkMetal", Roof="RoofDark")
def SM_Tower_09(b):
    body = rect(-1950, 1950, 230, 3570)
    full = rect(-2470, 2470, 30, 3770)
    lob, fh, nf = 1300, 400, 26
    # Ground: glass far back between raking piers which carry the tower.
    for f in sides(rect(-1950, 1950, 330, 3470)):
        lobby(b, f, lob - 200, 300, nv=2, doors=2 if f.n[0][1] < -0.5 else 0)
    for f in sides(body):
        ub = spread(f.length, round(f.length / 650))
        u0, u1 = np.maximum(ub - 60, 0), np.minimum(ub + 60, f.length)
        w0, w1 = np.maximum(ub - 130, 0), np.minimum(ub + 130, f.length)
        o, z = np.zeros_like(ub), np.zeros_like(ub)
        D0, D1, zt = o + 60, o, z + lob
        b.patch(WALL, f, (u0, u1, w1, w0), (z, z, zt, zt), (D0, D0, D1, D1), (u0, u1, w1, w0), (z, z, zt, zt), zt)
        b.patch(WALL, f, (u0, u0, w0, w0), (z, z, zt, zt), (o - 90, D0, D1, o - 90), (o - 90, D0, D1, o - 90), (z, z, zt, zt), zt)
        b.patch(WALL, f, (u1, u1, w1, w1), (z, z, zt, zt), (D0, o - 90, o - 90, D1), (D0, o - 90, o - 90, D1), (z, z, zt, zt), zt)
        b.bars(TRIM, f, 0, f.length, lob - 200, lob, -100, -8, "FB")
        zb = lob + np.arange(nf + 1) * fh
        punched(b, f, spread(f.length, round(f.length / 325)), zb, (14, 14, 16, 16), WALL, 105, frame=(7, 8), lights=(1, 1), sill=None, splay=(52, 28, 96, 18), kind=OFFICE, floor=3, tones=0.09, nv=1, per=2)
    z = lob + nf * fh
    # Three storeys of fins as a crown.
    for f in sides(body):
        n = round(f.length / 162)
        u = spread(f.length, n)
        b.sheet(f, 0, f.length, z, z + 900, -80, SPANDREL, 300)
        b.bars(WALL, f, np.maximum(u - 22, 0), np.minimum(u + 22, f.length), z, z + 900, -80, 26, "FLRTB", cut=480)
        b.bars(WALL, f, 0, f.length, z - 30, z + 40, -80, 40, "FTB"); b.bars(WALL, f, 0, f.length, z + 860, z + 960, -80, 44, "FTBK")
    corners(b, WALL, body, z + 860, z + 960, 44, cut=480); corners(b, WALL, body, z - 30, z + 40, 40, cut=480)
    z += 900
    b.cap(ROOF, inset(body, 70), z + 1); b.hit(-1950, 1950, 230, 3570, 0, z)
    # Blind stair and lift shafts on both flanks, taller than the roof, with a slit of light up the middle.
    for sx, y0, y1, h in ((-1, 700, 1900, 1100), (1, 1800, 3100, 700), (-1, 2500, 3200, 300)):
        x0, x1 = (-2470, -1950) if sx < 0 else (1950, 2470)
        p = rect(x0, x1, y0, y1)
        for f in sides(p):
            zs = np.arange(0, z + h, 480.0)
            b.bars(TRIM, f, 0, f.length, zs, np.minimum(zs + 480, z + h), 0, 0, "F", ledge=z + h, tone=0.5 + b.rng.normal(0, 0.10, len(zs)))
            b.bars(METAL, f, 0, f.length, zs[1:] - 2, zs[1:] + 2, 0, 0.6, "FTB")
        out = Face([(x0, y1), (x0, y0)]) if sx < 0 else Face([(x1, y0), (x1, y1)])
        m = out.length / 2
        b.glass(out, [m - 40, m + 40], 0, z, 1, fh, 1, 1, 1, HOME); b.bars(TRIM, out, [m - 56, m + 40], [m - 40, m + 56], 0, z, 0, 14, "FLR", cut=480)
        i = np.arange(0, z, fh / 2); b.bars(METAL, out, m - 40, m + 40, i, i + 8, 0, 6, "FTB")
        roof(b, p, z + h, 60, 30, TRIM)
        b.hit(x0, x1, y0, y1, 0, z + h)
    # Low wings fill the plot up to its side lines.
    for x0, x1, y0, y1, h in ((-2470, -1950, 60, 700, 1300), (1950, 2470, 60, 1800, 1700), (-2470, -1950, 1900, 2500, 1300), (-2470, -1950, 3200, 3740, 900), (1950, 2470, 3100, 3740, 1300)):
        p = rect(x0, x1, y0, y1)
        for f in sides(p):
            n = max(1, round(f.length / 325))
            punched(b, f, spread(f.length, n), np.linspace(0, h, round(h / 420) + 1), (30, 30, 60, 60), WALL, 60, frame=(6, 8), lights=(1, 1), sill=None, splay=(20, 20, 20, 5), kind=OFFICE, tones=0.08, nv=1)
        roof(b, p, h, 90, 30)
        b.hit(x0, x1, y0, y1, 0, h)
    canopy(b, -650, 650, 300, 470, 60, WALL, y=240)
    plant(b, -1000, 1000, 1200, 2600, z, 520, towers=4)
    deck(b, -1750, -1150, 400, 3300, z, 9, 4); deck(b, 1150, 1750, 400, 1700, z, 10, 2)
    bmu(b, 1500, 600, z, -90, 480, 260); mast(b, -2200, 1300, z + 1100, 1300, 20)


@building(3600, 3400, "Double-skinned green tower: white louvres outside, gardens cut into the corners", Glass="Green", Wall="ConcreteWhite", Metal="WhiteMetal", Roof="RoofPale")
def SM_Tower_10(b):
    x0, x1, y0, y1 = -1740, 1740, 60, 3340
    base = rect(x0, x1, y0, y1)
    lob, fh = 1000, 400
    for f in sides(base):
        lobby(b, f, lob, 290, doors=2 if f.n[0][1] < -0.5 else 0, nv=3, d=-120, mull=(7, 18))
        u = spread(f.length, 6)
        b.bars(WALL, f, np.maximum(u - 38, 0), np.minimum(u + 38, f.length), 0, lob, -120, -2, "FLR", cut=480)
    b.cap(WALL, base, lob, up=False)
    canopy(b, -600, 600, 280, 480, 34, y=30)
    b.hit(x0, x1, y0, y1, 0, lob, roof=False)
    ix0, ix1, iy0, iy1 = x0 + 50, x1 - 50, y0 + 50, y1 - 50
    cut = 1000
    notch = {0: [(ix0, iy0), (ix1 - cut, iy0), (ix1 - cut, iy0 + cut), (ix1, iy0 + cut), (ix1, iy1), (ix0, iy1)],
             1: [(ix0, iy0), (ix1, iy0), (ix1, iy1), (ix0 + cut, iy1), (ix0 + cut, iy1 - cut), (ix0, iy1 - cut)],
             2: [(ix0 + cut, iy0), (ix1, iy0), (ix1, iy1), (ix0, iy1), (ix0, iy0 + cut), (ix0 + cut, iy0 + cut)],
             3: [(ix0, iy0), (ix1, iy0), (ix1, iy1 - cut), (ix1 - cut, iy1 - cut), (ix1 - cut, iy1), (ix0, iy1)]}
    spot = {0: (ix1 - cut, ix1, iy0, iy0 + cut), 1: (ix0, ix0 + cut, iy1 - cut, iy1), 2: (ix0, ix0 + cut, iy0, iy0 + cut), 3: (ix1 - cut, ix1, iy1 - cut, iy1)}
    whole = rect(ix0, ix1, iy0, iy1)
    z, floor, turn = lob, 3, 0
    def layer(p, z, n, blades=True):
        zs = z + np.arange(n + 1) * fh
        for f in sides(p):
            outer = min(abs(f.P[0][0] - ix0) + abs(f.P[1][0] - ix0), abs(f.P[0][0] - ix1) + abs(f.P[1][0] - ix1), abs(f.P[0][1] - iy0) + abs(f.P[1][1] - iy0), abs(f.P[0][1] - iy1) + abs(f.P[1][1] - iy1)) < 1
            curtain(b, f, z, n, fh, 165, 30, 40, (5, 9), (5, 7), GLASS, 2, 3, floor=floor)
            if not outer or not blades:
                continue
            # Outer skin: catwalk at every slab and vertical blades with a rhythm that drifts from floor to floor.
            b.bars(WALL, f, 0, f.length, zs[:-1] - 14, zs[:-1] + 14, 0, 50, "FTB")
            m = max(2, round(f.length / 41))
            i, j = [v.astype(int) for v in grid(np.arange(m), np.arange(n))]
            wave = np.sin(i * 0.23 + (j + floor) * 0.9 + f.id) + 0.6 * np.sin(i * 0.071 - (j + floor) * 0.35)
            show = wave > -0.25
            u = (i[show] + 0.5) * f.length / m
            b.bars(METAL, f, u - 2, u + 2, zs[j[show]] + 14, zs[j[show]] + fh - 14, 26, 50, "FLRK", tone=0.5 + b.rng.normal(0, 0.06, show.sum()))
            b.bars(METAL, f, 0, f.length, zs[:-1] + 125, zs[:-1] + 129, 30, 33, "FTBK")
    for block in range(4):
        layer(whole, z, 8); z += 8 * fh; floor += 8
        k = turn % 4; turn += 1
        p = np.array(notch[k], float)
        sx0, sx1, sy0, sy1 = spot[k]
        b.block(WALL, sx0 - 1, sx1 + 1, sy0 - 1, sy1 + 1, z - 20, z + 6); b.block(WALL, sx0, sx1, sy0, sy1, z + 4 * fh - 30, z + 4 * fh, show="B")
        layer(p, z, 4)
        lip = 70
        ex, ey = (sx1 - 45 if k in (0, 3) else sx0 + 45), (sy0 + 45 if k in (0, 2) else sy1 - 45)
        b.tube(WALL, (ex, ey, z), (ex, ey, z + 4 * fh), 34, n=16, caps=False)
        gx, gy = (sx0 + sx1) / 2, (sy0 + sy1) / 2
        hedge(b, sx0 + 60, sx1 - 60, sy0 + 20 if k in (0, 2) else sy1 - 110, sy0 + 110 if k in (0, 2) else sy1 - 20, z + 6, 110, WALL, 60)
        hedge(b, sx1 - 110 if k in (0, 3) else sx0 + 20, sx1 - 20 if k in (0, 3) else sx0 + 110, sy0 + 160, sy1 - 60, z + 6, 110, WALL, 60)
        for dx, dy, h in ((-180, 120, 900), (160, -40, 1050), (-20, 260, 760)):
            tree(b, gx + dx, gy + dy, z + 6, h)
        b.block(GLASS, gx + np.array([-300, 0, 300.0]) - 14, gx + np.array([-300, 0, 300.0]) + 14, gy - 14, gy + 14, z + 4 * fh - 33, z + 4 * fh - 29, show="B", colour=WARM)
        # Collision keeps the garden open: two boxes around the notch and its ceiling comes with the floor above.
        b.hit(ix0 - 50, ix1 + 50, iy0 + (cut if k in (0, 2) else -50), iy1 - (cut if k in (1, 3) else -50), z, z + 4 * fh, roof=False)
        b.hit(ix0 - 50 if k in (0, 3) else ix0 + cut, ix1 + 50 if k in (1, 2) else ix1 - cut, iy0 - 50 if k in (0, 2) else iy1 - cut, iy0 + cut if k in (0, 2) else iy1 + 50, z, z + 4 * fh, roof=False)
        b.hit(ix0 - 50, ix1 + 50, iy0 - 50, iy1 + 50, z - 8 * fh, z, roof=False)
        b.roofs.append(dict(z=round(z + 6, 1), x0=sx0, x1=sx1, y0=sy0, y1=sy1))
        z += 4 * fh; floor += 4
    top = z
    b.band(WALL, whole, [(0, -14), (50, -14), (50, 60), (-20, 60), (-20, 0)], [z])
    b.cap(ROOF, inset(whole, 18), z + 1)
    b.roofs.append(dict(z=round(z, 1), x0=ix0, x1=ix1, y0=iy0, y1=iy1))
    rails(b, inset(whole, -30), z + 60, 100, 200, infill=None)
    # Roof: greenhouse, solar tables, slender wind rotors.
    gh = rect(-700, 700, 1500, 2700)
    for f in sides(gh): curtain(b, f, z, 1, 420, 140, 10, 10, (5, 8), (5, 7), METAL, 2, 3, kind=LOBBY)
    f = Face([(-700, 1500), (700, 1500)])
    for s, y in ((1, 1500), (-1, 2700)):
        P = np.array([[(-700, y, z + 420), (700, y, z + 420), (700, 2100, z + 700), (-700, 2100, z + 700)]], float)
        P = P if s > 0 else P[:, [1, 0, 3, 2]]
        b.quads(GLASS, P, np.array([[(0, 0), (9, 0), (9, 5), (0, 5)]], float), np.array([[(0, 0), (9, 0), (9, 5), (0, 5)]], float), np.broadcast_to((21.0, 0.0), (1, 4, 2)))
        for x in np.linspace(-700, 700, 11): b.tube(METAL, (x, y, z + 420), (x, 2100, z + 700), 5, n=5)
    for x in (-700, 700):
        P = np.array([[(x, 1500, z + 420), (x, 2700, z + 420), (x, 2100, z + 700), (x, 2100, z + 700)]], float)
        b.quads(GLASS, P if x > 0 else P[:, [1, 0, 3, 2]], np.zeros((1, 4, 2)), np.zeros((1, 4, 2)), np.broadcast_to((21.0, 0.0), (1, 4, 2)))
    b.tube(METAL, (-700, 2100, z + 700), (700, 2100, z + 700), 8, n=6)
    b.hit(-700, 700, 1500, 2700, z, z + 520, roof=False)
    for y in (420, 760, 1100):
        for x in np.arange(-1500, 1400, 330.0):
            P = np.array([[(x, y, z + 45), (x + 300, y, z + 45), (x + 300, y + 200, z + 135), (x, y + 200, z + 135)]])
            b.quads(GLASS, P, np.array([[(0, 0), (3, 0), (3, 2), (0, 2)]], float), np.array([[(0, 0), (3, 0), (3, 2), (0, 2)]], float), np.broadcast_to((21.0, 0.0), (1, 4, 2)))
            b.quads(METAL, P[:, ::-1] - (0, 0, 4), np.zeros((1, 4, 2)))
            b.block(METAL, x + np.array([20.0, 270]), x + np.array([30.0, 280]), y + 170, y + 180, z, z + 125)
    for x in (-1450, 1450):
        for y in (2000, 3000):
            b.tube(METAL, (x, y, z), (x, y, z + 900), 12, 9, 10)
            for k in range(3):
                t = np.linspace(0, 1, 13)
                a = k * 2.094 + t * 2.6
                r = 130 * np.sin(math.pi * np.clip(t, 0.04, 0.96))
                c = np.stack([x + np.cos(a) * r, y + np.sin(a) * r, z + 280 + t * 560], 1)
                for p, q in zip(c[:-1], c[1:]): b.tube(METAL, p, q, 7, n=5, caps=False)
    plant(b, -1500, -850, 1500, 2700, z, 380, towers=1)
    cooling(b, 850, 2100, z, 320, 320, 300, 1)


# ---------------------------------------------------------------- set 2: the houses between them

def balconies(b, f, u0, u1, zs, deep=150, slab_=18, slot=WALL, infill=None, rail=METAL):
    """Slabs with railings; pickets by default, frosted glass if asked."""
    u0, u1, zs = flat(u0, u1, zs)
    b.bars(slot, f, u0, u1, zs - slab_, zs, 0, deep, "FLRTB")
    b.bars(rail, f, u0, u1, zs + 104, zs + 110, deep - 9, deep - 3, "FLRTBK")
    for s in (0, 1):
        x = np.where(s, u1 - 6, u0)
        b.bars(rail, f, x, x + 6, zs + 104, zs + 110, 0, deep - 3, "LRTB")
    if infill:
        b.sheet(f, u0 + 4, u1 - 4, zs + 6, zs + 98, deep - 5, FROST, 140)
        back = Face([f.P[1], f.P[0]])
        b.sheet(back, f.length - u1 + 4, f.length - u0 - 4, zs + 6, zs + 98, -deep + 8, FROST, 140)
    else:
        for a, e, z in zip(u0, u1, zs):
            n = int((e - a) / 11.5)
            u = a + 3 + np.arange(n + 1) * (e - a - 6) / n
            b.bars(rail, f, u - 0.9, u + 0.9, z, z + 104, deep - 7, deep - 5, "FLRK")
            y = np.arange(10, deep - 8, 11.5)
            for x in (a + 2, e - 4): b.bars(rail, f, x, x + 1.8, z, z + 104, y, y + 1.8, "LRFK")


def aircons(b, f, ub, zb, win, chance=0.22, rev=24, slot=METAL):
    """Window units hanging out of a few lower sashes."""
    i, j = [v.astype(int) for v in grid(np.arange(len(ub) - 1), np.arange(len(zb) - 1))]
    k = b.rng.random(len(i)) < chance
    c, z = ((ub[i] + win[0] + ub[i + 1] - win[1]) / 2)[k] + b.rng.uniform(-6, 6, k.sum()), zb[j][k] + win[2]
    b.bars(slot, f, c - 31, c + 31, z + 1, z + 42, -rev, 26, "FLRTB", tone=0.9)
    for q in range(6): b.bars(slot, f, c - 27, c + 27, z + 6 + q * 6, z + 8 + q * 6, 26, 27.5, "FTB", tone=0.2)


def bond(b, f, u0, u1, z0, z1, slot=WALL, out=2.4, d=0.0, pitch=24.0, step=2):
    """Header bricks standing proud in a diagonal pattern: fields u0..u1 by z0..z1 (arrays), courses of 8 cm."""
    for a, e, lo, hi in zip(*np.broadcast_arrays(*[np.atleast_1d(np.asarray(v, float)) for v in (u0, u1, z0, z1)])):
        q = np.arange(math.ceil(lo / 8) * 8, hi - 7.9, 8.0)
        n = max(1, int((e - a) / (pitch / 2)))
        if not len(q): continue
        i, j = [v.astype(int) for v in grid(np.arange(n), np.arange(len(q)))]
        k = (i + np.round(q[j] / 8).astype(int)) % (2 * step) == 0
        w = (e - a) / n
        if k.any(): b.bars(slot, f, a + i[k] * w + 0.5, a + i[k] * w + w - 0.5, q[j[k]] + 0.6, q[j[k]] + 7.4, d, d + out, "FLRTB", tone=0.5 + b.rng.normal(0, 0.09, k.sum()))


def dogtooth(b, f, zs, slot=WALL, out=5.0, d=0.0, pitch=13.0):
    """Courses of bricks with gaps between them, as under lintels and cornices of old walk-ups."""
    n = int(f.length / pitch)
    i, z = grid(np.arange(n), np.asarray(zs, float))
    b.bars(slot, f, i * pitch + 1.5, i * pitch + 8, z, z + 9, d, d + out, "FLRTB", tone=0.5 + b.rng.normal(0, 0.06, len(i)))


def ribs(b, f, u0, u1, z0, z1, slot=WALL, pitch=11.0, out=3.2, d=0.0):
    """Fluted metal: upright battens in fields u0..u1 by z0..z1 (arrays)."""
    for a, e, lo, hi in zip(*np.broadcast_arrays(*[np.atleast_1d(np.asarray(v, float)) for v in (u0, u1, z0, z1)])):
        n = max(1, int((e - a) / pitch)); x = a + (np.arange(n) + 0.5) * (e - a) / n
        b.bars(slot, f, x - 2.4, x + 2.4, lo, hi, d, d + out, "FLRTB")


def escape(b, f, u0, u1, zs, deep=105, slot=METAL):
    """An iron fire escape: slatted landings, railings, raking stairs."""
    for k, z in enumerate(zs):
        n = int((u1 - u0) / 9)
        u = u0 + np.arange(n) * 9
        b.bars(slot, f, u, u + 5, z, z + 3, 4, deep, "FLRTB")
        b.bars(slot, f, u0, u1, z - 6, z, np.array([4.0, deep - 4]), np.array([8.0, deep]), "FTBKLR")
        b.bars(slot, f, u0, u1, z + np.array([48.0, 94]), z + np.array([51.0, 98]), deep - 4, deep, "FTBKLR")
        for x in (u0, u1 - 4): b.bars(slot, f, x, x + 4, z + np.array([48.0, 94]), z + np.array([51.0, 98]), 0, deep, "LRTB")
        p = np.linspace(u0, u1 - 3, int((u1 - u0) / 15) + 1)
        b.bars(slot, f, p, p + 2, z, z + 96, deep - 3, deep - 1, "FLRK")
        for x in (u0 + 20, u1 - 24):                          # brackets
            q = np.array([x])
            b.patch(slot, f, (q, q + 4, q + 4, q), (q * 0 + z - 70, q * 0 + z - 70, q * 0 + z - 4, q * 0 + z - 4), (q * 0 + 2, q * 0 + 2, q * 0 + deep * 0.8, q * 0 + deep * 0.8), (q, q, q, q), (q * 0, q * 0, q * 0 + 60, q * 0 + 60))
            b.patch(slot, f, (q + 4, q, q, q + 4), (q * 0 + z - 74, q * 0 + z - 74, q * 0 + z - 8, q * 0 + z - 8), (q * 0 + 2, q * 0 + 2, q * 0 + deep * 0.8, q * 0 + deep * 0.8), (q, q, q, q), (q * 0, q * 0, q * 0 + 60, q * 0 + 60))
        if k + 1 < len(zs):
            h = zs[k + 1] - z
            a, e = (u0 + 40, u1 - 70) if k % 2 == 0 else (u1 - 40, u0 + 70)
            for off in (20, 62):
                p0, p1 = [f.at(np.array([v]), np.array([q]), np.array([float(off)]))[0] for v, q in ((a, z), (e, z + h))]
                b.tube(slot, p0, p1, 3.5, n=4, smooth=False)
                b.tube(slot, p0 + (0, 0, 80), p1 + (0, 0, 80), 1.8, n=4, smooth=False)
            t = (np.arange(int(h / 22)) + 0.5) / int(h / 22)
            c = a + (e - a) * t
            b.bars(slot, f, c - 9, c + 9, z + h * t, z + h * t + 2, 20, 62, "FTB")


def cornice(b, poly, z, h=90, out=62, slot=TRIM, teeth=34, skip=()):
    """A classical crown moulding on brackets along the street sides."""
    f = Face(poly, closed=True)
    k = h / 90
    b.band(slot, poly, [(0, 0), (10, 4 * k), (12, 22 * k), (6, 26 * k), (6, 46 * k), (out * 0.55, 54 * k), (out * 0.62, 62 * k), (out, 66 * k), (out, 78 * k), (out + 8, h), (0, h + 6)], [z], skip=skip)
    for i in range(len(f.P) - 1):
        if i in skip: continue
        g = Face([f.P[i], f.P[i + 1]])
        n = max(1, round(g.length / teeth))
        u = (np.arange(n) + 0.5) * g.length / n
        b.bars(slot, g, u - teeth * 0.22, u + teeth * 0.22, z + 28 * k, z + 56 * k, 5, out * 0.5, "FLRB")


def party(b, f, z0, z1, slot=WALL, fh=350, seed=0, chance=0.16, rev=20):
    """A lot-line wall: mostly blank, a few small windows, a flue."""
    ub = f.split(330)
    n = max(1, round((z1 - z0) / fh))
    cols = np.random.default_rng(seed).random(len(ub) - 1) < 0.45
    m = cols[:, None] & (np.random.default_rng(seed + 1).random((len(ub) - 1, n)) < 0.85) & (np.arange(n) > 0)[None]
    punched(b, f, ub, np.linspace(z0, z1, n + 1), (110, 110, 100, 90), slot, rev, mask=m, sill=(4, 6))


def backwall(b, f, z0, nf, fh, slot=WALL, floor=1, bay=300, win=(75, 75, 95, 75)):
    punched(b, f, f.split(bay), z0 + np.arange(nf + 1) * fh, win, slot, 22, floor=floor)
    aircons(b, f, f.split(bay), z0 + np.arange(nf + 1) * fh, win, 0.2, 22)
    u = f.split(bay)[1:-1:2]                                  # rainwater pipes
    b.bars(METAL, f, u - 6, u + 6, z0, z0 + nf * fh, 4, 16, "FLR", cut=1500)


def shopbase(b, f, z1, bay=400, slot=METAL, doors=1, d=-30, stone=TRIM):
    """Plain ground floor behind which the shopfront modules stand: glazing between piers."""
    ub = f.split(bay)
    lobby(b, f, z1 - 70, bay / 2 if bay > 330 else bay, d=d, doors=doors, nv=2, mull=(7, 12), head=30, slot=slot)
    b.bars(stone, f, np.maximum(ub - 34, 0), np.minimum(ub + 34, f.length), 0, z1 - 70, d, 0, "FLR")
    b.bars(stone, f, 0, f.length, z1 - 70, z1, d, 0, "FB")


@building(1200, 2200, "Nine-storey infill: white brick frame with a syncopated grid of large windows", Glass="Clear", Wall="BrickWhite", Trim="=Metal", Metal="BlackSteel", Roof="RoofPale")
def SM_Mid_01(b):
    p = rect(-600, 600, 0, 2200)
    f, r, k, l = sides(p)
    g, fh, nf = 480, 350, 8
    z = g + nf * fh
    shopbase(b, f, g, 400)
    ub = np.array([0, 340, 620, 1200.0])
    alt = np.array([0, 580, 860, 1200.0])
    for j in range(nf):
        punched(b, f, ub if j % 2 else alt, [g + j * fh, g + (j + 1) * fh], (30, 30, 34, 38), WALL, 42, lights=(2, 1), frame=(7, 10), sill=(4, 5), kind=HOME, floor=j + 1, nv=1, reveal=METAL)
        u = (640, 1170) if j % 2 else (30, 550)
        bond(b, f, 4, 1196, g + j * fh - (34 if j else 0), g + j * fh + 32)
        for c in (ub if j % 2 else alt): bond(b, f, max(c - 27, 4), min(c + 27, 1196), g + j * fh + 34, g + (j + 1) * fh - 38, pitch=20)
        if j in (1, 2, 4, 5, 6): balconies(b, f, u[0], u[1], g + j * fh + 34, 120, 14, METAL)
    b.band(TRIM, p, [(0, -12), (6, -12), (6, 6), (0, 6)], [g], skip=(1, 2, 3))
    party(b, r, 0, z, seed=3); party(b, l, 0, z, seed=9)
    backwall(b, k, 0, nf + 1, z / (nf + 1))
    roof(b, p, z, 110, 28)
    b.hit(-600, 600, 0, 2200, 0, z)
    # Set-back penthouse with a terrace.
    q = rect(-520, 520, 420, 1500)
    for s in sides(q): curtain(b, s, z, 1, 340, 260, 10, 30, (6, 10), (6, 8), METAL, 3, 1, kind=HOME, floor=10)
    roof(b, q, z + 340, 30, 16, METAL, out=20)
    b.hit(-520, 520, 420, 1500, z, z + 340)
    hedge(b, -540, 540, 60, 140, z, 70, METAL)
    bulkhead(b, -200, 120, 1650, 2000, z); deck(b, -480, 420, 500, 1400, z + 340, 2, 2)


@building(1800, 2400, "Fourteen-storey condominium: grey brick frame, glass corner, balconies", Glass="Silver", Wall="BrickGrey", Trim="ConcreteWhite", Metal="DarkMetal", Roof="=Trim")
def SM_Mid_02(b):
    p = rect(-900, 900, 0, 2400)
    f, r, k, l = sides(p)
    g, fh, nf = 500, 335, 13
    z = g + nf * fh
    shopbase(b, f, g, 450)
    zb = g + np.arange(nf + 1) * fh
    # Brick part, two storeys per frame; glass tower part at the right-hand corner.
    cut = 1130
    left = Face([(-900, 0), (-900 + cut, 0)]); right = Face([(-900 + cut, 0), (900, 0)]); flank = Face([(900, 0), (900, 900)]); rest = Face([(900, 900), (900, 2400)])
    b.glass(left, spread(cut, 6), g, z, -48, fh, 2, 1, 1, HOME, 1)
    fz = np.append(zb[0:-1:2], z)
    for j in range(len(fz) - 1):
        punched(b, left, spread(cut, 3), [fz[j], fz[j + 1]], (30, 30, 26, 26), WALL, 48, lights=(2, 1), frame=(6, 10), sill=None, sheet=False, reveal=METAL)
        bond(b, left, 4, cut - 4, fz[j] - (24 if j else 0), fz[j] + 24)
        c = spread(cut, 3); bond(b, left, np.maximum(c - 27, 4), np.minimum(c + 27, cut - 4), fz[j] + 26, fz[j + 1] - 26, pitch=20)
        if fz[j + 1] - fz[j] > fh * 1.5: b.bars(METAL, left, 0, cut, fz[j] + fh - 24, fz[j] + fh + 24, -48, -30, "FTB")
    for s in (right, flank): curtain(b, s, g, nf, fh, 126, 20, 30, (5, 9), (5, 8), GLASS, 3, 3, kind=HOME, floor=1)
    corners(b, METAL, p, g, z, 9)
    b.bars(TRIM, right, 0, right.length, zb[:-1] - 12, zb[:-1] + 12, 0, 16, "FTB"); b.bars(TRIM, flank, 0, flank.length, zb[:-1] - 12, zb[:-1] + 12, 0, 16, "FTBR")
    balconies(b, right, 20, 560, zb[1:-1:1] + 12, 150, 20, TRIM, FROST)
    punched(b, rest, rest.split(300), zb, (80, 80, 90, 70), WALL, 24, floor=1)
    b.bars(WALL, Face([(900, 0), (900, 2400)]), 0, 2400, 0, g, 0, 0, "F")
    party(b, l, 0, z, seed=5); backwall(b, k, 0, nf + 1, z / (nf + 1))
    roof(b, p, z, 110, 28)
    b.hit(-900, 900, 0, 2400, 0, z)
    plant(b, -500, 500, 900, 1700, z, 380, METAL, 2); bulkhead(b, -760, -540, 1800, 2200, z)
    hedge(b, -840, 100, 60, 140, z, 70, METAL); rails(b, [(-880, 300), (880, 300)], z, 100, 180, closed=False)


@building(1500, 2600, "Six-storey cast-iron loft: columns, arched windows, bracketed cornice, fire escape", Glass="Old", Wall="IronCream", Trim="BrickRed", Metal="BlackSteel", Roof="RoofDark")
def SM_Mid_03(b):
    p = rect(-750, 750, 0, 2600)
    f, r, k, l = sides(p)
    g, nf = 520, 5
    fh = [430, 410, 390, 370, 350]
    shopbase(b, f, g, 300, stone=WALL)
    def column(u, z0, z1, rad=15, d=2):
        for x in u:
            a = f.at(np.array([x]), np.array([0.0]), np.array([float(d)]))[0]
            b.tube(WALL, (a[0], a[1], z0 + 34), (a[0], a[1], z1 - 34), rad, rad * 0.86, 16)
            for q, rr in ((z0, 1.5), (z0 + 12, 1.35), (z0 + 24, 1.2), (z1 - 34, 1.15), (z1 - 24, 1.4), (z1 - 12, 1.7)):
                b.tube(WALL, (a[0], a[1], q), (a[0], a[1], q + 12), rad * rr, rad * rr * 1.04, 16)
    z = g
    ub = spread(1500, 5)
    for j, h in enumerate(fh):
        punched(b, f, ub, [z, z + h], (30, 30, 52, 74), WALL, 34, lights=(2, 2), frame=(6, 9), sill=(12, 10), trim=WALL, kind=OFFICE, floor=j + 1, nv=2)
        arches(b, f, ub[:-1] + 30, ub[1:] - 30, z + h - 134, 56, z + h - 72, 0, 34, WALL, 12, WALL)
        column(np.concatenate([ub[1:-1], [18, 1482]]), z + 52, z + h - 60, 15, 8)
        b.bars(WALL, f, ub[:-1] + 46, ub[1:] - 46, z + 12, z + 38, 0, 5, "FLRTB")
        z += h
        if j < nf - 1: cornice(b, p, z - 22, 34, 30, WALL, 20, skip=(1, 2, 3))
    cornice(b, p, z - 30, 130, 92, WALL, 62, skip=(1, 2, 3))
    b.band(WALL, p, [(0, 100), (0, 150), (-26, 150)], [z], skip=(1, 2, 3))
    fhm = (z - g) / nf
    escape(b, f, 620, 1180, g + np.array([0, 430, 840, 1230, 1600.0]) + 44)
    for s, seed in ((r, 4), (l, 6)): party(b, s, 0, z, TRIM, seed=seed)
    punched(b, k, k.split(300), np.linspace(0, z, 7), (70, 70, 90, 80), TRIM, 24, lintel=(3, 20, 10), trim=WALL)
    roof(b, p, z, 90, 30, TRIM)
    b.hit(-750, 750, 0, 2600, 0, z)
    bulkhead(b, -600, -330, 1500, 1950, z, 300, TRIM); tank(b, 330, 1700, z, 165, 330, 340); deck(b, -650, 600, 300, 1200, z, 6, 2)


@building(2000, 2600, "Sixteen-storey office house of 1915 in white glazed terracotta", Glass="Old", Wall="Terracotta", Trim="BrickBuff", Metal="GreenPaint", Roof="RoofDark")
def SM_Mid_04(b):
    p = rect(-1000, 1000, 0, 2600)
    f, r, k, l = sides(p)
    g, fh = 560, 365
    shopbase(b, f, g, 400, stone=WALL)
    ub = spread(2000, 5)
    def order(s, ub, z, nf, floor, deep=30):
        """Paired sashes between moulded piers with ornament on the spandrels."""
        zb = z + np.arange(nf + 1) * fh
        half = np.sort(np.concatenate([ub, (ub[:-1] + ub[1:]) / 2]))
        w = np.diff(half)
        punched(b, s, half, zb, (26, 26, 92, 56), WALL, deep, lights=(1, 2), sill=(9, 9), trim=WALL, kind=OFFICE, floor=floor, per=2)
        b.bars(WALL, s, np.maximum(ub - 38, 0), np.minimum(ub + 38, s.length), z, z + nf * fh, 0, 16, "FLR", cut=480)
        for o in (-24, -4, 16): b.bars(WALL, s, np.clip(ub + o, 0, s.length - 8), np.clip(ub + o + 8, 8, s.length), z + 40, z + nf * fh - 40, 16, 21, "FLRTB", cut=1500)
        i, j = [v.astype(int) for v in grid(np.arange(len(half) - 1), np.arange(nf))]
        c = (half[i] + half[i + 1]) / 2
        b.bars(WALL, s, c - 52, c + 52, zb[j] + 14, zb[j] + 72, 0, 5, "FLRTB"); b.bars(WALL, s, c - 14, c + 14, zb[j] + 24, zb[j] + 62, 5, 11, "FLRTB")
    z = g
    order(f, ub, z, 3, 1); z += 3 * fh
    cornice(b, p, z - 14, 44, 34, WALL, 24, skip=(1, 2, 3))
    order(f, ub, z, 9, 4); z += 9 * fh
    cornice(b, p, z - 14, 44, 34, WALL, 24, skip=(1, 2, 3))
    # Arcade of the top storeys under a deep cornice.
    top = 2 * fh + 90
    punched(b, f, ub, [z, z + top], (52, 52, 70, 90), WALL, 46, lights=(3, 5), frame=(8, 10), sill=(12, 12), trim=WALL, kind=OFFICE, floor=13, nu=3, nv=5)
    arches(b, f, ub[:-1] + 52, ub[1:] - 52, z + top - 270, 148, z + top - 88, 0, 46, WALL, 18, WALL)
    b.bars(METAL, f, ub[:-1] + 60, ub[1:] - 60, z + fh - 30, z + fh + 40, -46, -30, "FTB")
    b.bars(WALL, f, np.maximum(ub - 30, 0), np.minimum(ub + 30, 2000), z, z + top - 60, 0, 18, "FLRT", cut=480)
    z += top
    cornice(b, p, z - 20, 190, 130, WALL, 70, skip=(1, 2, 3))
    h = (z - 0) / 16
    for s, seed in ((r, 12), (l, 15)): party(b, s, 0, z, TRIM, seed=seed)
    punched(b, k, k.split(260), np.linspace(0, z, 17), (55, 55, 95, 70), TRIM, 22, trim=WALL)
    roof(b, p, z, 170, 34, TRIM)
    b.hit(-1000, 1000, 0, 2600, 0, z)
    q = rect(-560, 420, 1000, 1800)
    b.block(TRIM, -560, 420, 1000, 1800, z, z + 460, show="NESW"); roof(b, q, z + 460, 50, 20, TRIM); b.hit(-560, 420, 1000, 1800, z, z + 460)
    tank(b, -230, 1400, z + 460, 185, 370, 260); bulkhead(b, 480, 760, 1300, 1700, z, 300, TRIM); cooling(b, -850, 2000, z, 330, 330, 320, 2); whips(b, 600, 700, z, 3)


@building(1400, 2000, "Twelve-storey boutique hotel in black metal with projecting brass window boxes", Glass="Smoke", Wall="DarkMetal", Trim="BrickDark", Metal="Brass", Roof="RoofDark")
def SM_Mid_05(b):
    p = rect(-700, 700, 0, 2000)
    f, r, k, l = sides(p)
    g, fh, nf = 520, 330, 11
    z = g + nf * fh
    shopbase(b, f, g, 350, stone=WALL)
    ub, zb = spread(1400, 5), g + np.arange(nf + 1) * fh
    i, j = [v.astype(int) for v in grid(np.arange(5), np.arange(nf))]
    boxed = (i * 2 + j * 3) % 5 < 2
    m = np.zeros((5, nf), bool); m[i[~boxed], j[~boxed]] = True
    punched(b, f, ub, zb, (34, 34, 40, 40), WALL, 24, frame=(6, 8), lights=(2, 1), sill=None, mask=m, kind=HOME, floor=1, nv=1, tones=0.09)
    a, e, z0, z1 = ub[i[boxed]] + 22, ub[i[boxed] + 1] - 22, zb[j[boxed]] + 26, zb[j[boxed] + 1] - 26       # brass-lined boxes
    for u0, u1, q0, q1 in ((a, a + 9, z0, z1), (e - 9, e, z0, z1), (a, e, z0, z0 + 9), (a, e, z1 - 9, z1)): b.bars(METAL, f, u0, u1, q0, q1, 0, 58, "FLRTB")
    for q, w0, w1, y0, y1 in zip(range(len(a)), a, e, z0, z1): b.glass(f, [w0 + 9, w1 - 9], y0 + 9, y1 - 9, 44, y1 - y0 - 18, 1, 2, 1, HOME, 40 + q)
    b.bars(METAL, f, (a + e) / 2 - 3, (a + e) / 2 + 3, z0 + 9, z1 - 9, 44, 54, "FLR")
    b.bars(WALL, f, np.maximum(ub - 5, 0), np.minimum(ub + 5, 1400), g, z, 0, 9, "FLR", cut=990)
    b.bars(WALL, f, 0, 1400, zb - 3, zb + 3, 0, 6, "FTB")
    i0, j0 = i[~boxed], j[~boxed]
    ribs(b, f, ub[i0] + 8, ub[i0 + 1] - 8, zb[j0] + 5, zb[j0] + 37); ribs(b, f, ub[i0] + 8, ub[i0 + 1] - 8, zb[j0 + 1] - 37, zb[j0 + 1] - 5)
    ribs(b, f, ub[i0] + 7, ub[i0] + 31, zb[j0] + 40, zb[j0 + 1] - 40); ribs(b, f, ub[i0 + 1] - 31, ub[i0 + 1] - 7, zb[j0] + 40, zb[j0 + 1] - 40)
    ribs(b, f, ub[i[boxed]] + 6, ub[i[boxed] + 1] - 6, zb[j[boxed]] + 4, zb[j[boxed]] + 24, out=2.4); ribs(b, f, ub[i[boxed]] + 6, ub[i[boxed] + 1] - 6, zb[j[boxed] + 1] - 24, zb[j[boxed] + 1] - 4, out=2.4)
    party(b, r, 0, z, TRIM, seed=21); party(b, l, 0, z, TRIM, seed=24); backwall(b, k, 0, nf + 1, z / (nf + 1), TRIM)
    roof(b, p, z, 60, 26, WALL)
    b.hit(-700, 700, 0, 2000, 0, z)
    canopy(b, -330, 330, 230, 420, 26, y=0)
    # Roof terrace with a steel pergola and strings of lamps.
    x = np.arange(-620, 621, 155.0)
    b.block(METAL, x - 5, x + 5, 80, 760, z + 300, z + 318)
    for y in (80, 750):
        b.block(METAL, -625, 625, y, y + 10, z + 285, z + 300)
        for q in (-620, 0, 615): b.block(METAL, q, q + 10, y, y + 10, z, z + 285)
    lx, ly = grid(np.arange(-560, 561, 160.0), (240, 420, 600)); b.block(GLASS, lx - 5, lx + 5, ly - 5, ly + 5, z + 262, z + 274, colour=WARM)
    plant(b, -400, 400, 1000, 1700, z, 340, WALL, 0); bulkhead(b, 440, 660, 1300, 1700, z, 300, TRIM)


@building(2200, 2200, "Ten-storey corner house in red brick and limestone; the corner at +X on the street is cut off", Glass="Old", Wall="BrickRed", Trim="Limestone", Metal="GreenPaint", Roof="RoofDark")
def SM_Mid_06(b):
    c = 420
    p = np.array([(-1100, 0), (1100 - c, 0), (1100, c), (1100, 2200), (-1100, 2200)], float)
    f, cor, r, k, l = sides(p)
    g, fh = 560, 360
    for s, n in ((f, 4), (cor, 1), (r, 4)):
        shopbase(b, s, g, s.length / n, doors=1 if s is cor else 0)
    b.band(TRIM, p, [(0, -20), (22, -14), (22, 4), (10, 16), (0, 16)], [g], skip=(3, 4))
    z = g
    def front(s, z, nf, floor, bay=222):
        punched(b, s, s.split(bay), z + np.arange(nf + 1) * fh, (52, 52, 88, 66), WALL, 26, lights=(1, 2), frame=(6, 8), sill=(10, 11), lintel=(6, 24, 14), kind=HOME, floor=floor)
        aircons(b, s, s.split(bay), z + np.arange(nf + 1) * fh, (52, 52, 88, 66), 0.16)
    def quoins(s, z, nf):
        q = z + np.arange(int(nf * fh / 40)) * 40.0
        w = np.where(np.arange(len(q)) % 2, 44, 28)
        b.bars(TRIM, s, 0, w, q + 2, q + 38, 0, 6, "FLRTB"); b.bars(TRIM, s, s.length - w, s.length, q + 2, q + 38, 0, 6, "FLRTB")
    for nf, floor in ((2, 1), (6, 3), (1, 9)):
        for s in (f, cor, r):
            front(s, z, nf, floor, cor.length / 2 if s is cor else 222); quoins(s, z, nf)
            dogtooth(b, s, [z + nf * fh - 26])
        z += nf * fh
        if nf != 1: b.band(TRIM, p, [(0, -14), (14, -10), (18, 6), (8, 14), (0, 14)], [z], skip=(3, 4))
    # Three-sided bay windows in pressed metal climb the middle of both street fronts.
    for s, mid in ((f, f.length / 2 - 0), (r, r.length / 2)):
        u = s.split(222); u = u[np.argmin(abs(u - mid))]
        z0, z1 = g + 2 * fh, g + 8 * fh
        A = [s.at(np.array([v]), np.array([0.0]), np.array([float(d)]))[0][:2] for v, d in ((u - 165, 0), (u - 95, 78), (u + 95, 78), (u + 165, 0))]
        zb = np.arange(7) * fh + z0
        for n, (q0, q1) in enumerate(zip(A[:-1], A[1:])):
            t = Face([q0, q1])
            punched(b, t, spread(t.length, 2 if n == 1 else 1), zb, (9, 9, 96, 62), METAL, 12, lights=(1, 2), frame=(5, 6), sill=(5, 6), trim=METAL, kind=HOME, floor=3)
        poly = np.array(A + [s.at(np.array([v]), np.array([0.0]), np.array([-10.0]))[0][:2] for v in (u + 165, u - 165)])
        b.cap(METAL, poly, z1); b.cap(METAL, poly, z0, up=False)
        b.band(METAL, poly, [(0, -20), (12, -14), (14, 0), (14, 14), (0, 22)], [z1, z0 + 10], skip=(3, 4, 5))
        b.hull(poly, z0, z1)
    cornice(b, p, z - 10, 130, 96, METAL, 58, skip=(3, 4))
    party(b, l, 0, z, seed=31); backwall(b, k, 0, 10, z / 10)
    roof(b, p, z, 120, 34)
    b.hit(-1100, 1100 - c, 0, 2200, 0, z); b.hull(p[[1, 2, 3]].tolist() + [(1100 - c, 2200)], 0, z)
    tank(b, -500, 1500, z, 185, 360, 380); bulkhead(b, 200, 520, 1500, 1950, z, 320); deck(b, -900, 500, 400, 1100, z, 12, 2)


@building(1900, 2400, "Twenty-one-storey apartment house with rounded balconies running across the front", Glass="Blue", Wall="ConcreteWhite", Trim="=Wall", Metal="Alu", Roof="RoofPale")
def SM_Mid_07(b):
    b.soft = 15
    p = rect(-950, 950, 150, 2400)
    f, r, k, l = sides(p)
    g, fh, nf = 520, 320, 20
    z = g + nf * fh
    full = Face([(-950, 0), (950, 0)])
    shopbase(b, full, g, 380); b.cap(ROOF, rect(-950, 950, 0, 152), g); b.block(TRIM, -950, 950, 0, 150, 0, g, show="EW"); b.boxes.append((-950, 950, 0, 150, 0, g))
    zb = g + np.arange(nf + 1) * fh
    curtain(b, f, g, nf, fh, 190, 6, 26, (7, 9), (6, 8), GLASS, 3, 2, kind=HOME, floor=1)
    # The wave: every slab swings out in two bays, shifted from floor to floor.
    n = 64
    x = np.linspace(-950, 950, n + 1)
    for j in range(nf):
        s = 0.5 + 0.5 * np.cos((x / 950 * 1.05 + (j % 6) * 0.17) * math.pi * 2)
        y = 150 - (52 + 92 * s * (3 - 2 * s) * s)
        y[0] = min(y[0], 100); y[-1] = min(y[-1], 100)
        edge = Face(np.stack([x, y], 1))
        q = zb[j]
        u0, u1 = edge.cum[:-1], edge.cum[1:] - 1e-6
        o = np.zeros(n)
        b.patch(WALL, edge, (u0, u1, u1, u0), (o + q - 18, o + q - 18, o + q + 8, o + q + 8), (o, o, o, o), (u0, u1, u1, u0), (o, o, o + 26, o + 26), q + 8)
        for zz, order in ((q + 8, (0, 1, 2, 3)), (q - 18, (3, 2, 1, 0))):
            P = np.stack([np.c_[x[:-1], y[:-1], o + zz], np.c_[x[1:], y[1:], o + zz], np.c_[x[1:], o + 150, o + zz], np.c_[x[:-1], o + 150, o + zz]], 1)[:, order]
            b.plan(WALL, P, tuple(P[:, t, 0] for t in range(4)), tuple(P[:, t, 1] for t in range(4)), None, o + 0.5)
        b.sheet(edge, u0, u1, q + 14, q + 104, -7, FROST, 140)
        back = Face(np.stack([x, y], 1)[::-1]); b.sheet(back, back.cum[:-1], back.cum[1:] - 1e-6, q + 14, q + 104, 9, FROST, 140)
        b.bars(METAL, edge, u0, u1, q + 104, q + 110, -11, -4, "FTBK")
        w = np.array([0, 630, 1270, 1890.0]); b.bars(WALL, f, np.maximum(w, 0), w + 10, q + 8, q + fh - 18, 0, 52, "FLR")
    party(b, r, 0, z, TRIM, 320, 41); party(b, l, 0, z, TRIM, 320, 44); backwall(b, k, 0, nf + 1, z / (nf + 1), TRIM)
    slab(b, WALL, rect(-950, 950, 60, 2400), z - 14, z + 12, under=True)
    roof(b, p, z, 110, 26, WALL)
    b.hit(-950, 950, 150, 2400, 0, z)
    plant(b, -620, 620, 900, 1900, z, 420, METAL, 2); hedge(b, -880, 880, 220, 300, z, 80, WALL); rails(b, [(-920, 420), (920, 420)], z, 100, 180, closed=False)


@building(900, 1600, "Five-storey walk-up in buff brick with a fire escape and a painted tin cornice", Glass="Old", Wall="BrickBuff", Trim="LimestoneDark", Metal="BlackSteel", Roof="RoofDark")
def SM_Mid_08(b):
    p = rect(-450, 450, 0, 1600)
    f, r, k, l = sides(p)
    g, fh, nf = 430, 325, 4
    z = g + nf * fh
    shopbase(b, f, g, 300)
    zb = g + np.arange(nf + 1) * fh
    punched(b, f, spread(900, 4), zb, (58, 58, 78, 62), WALL, 22, lights=(1, 2), sill=(9, 11), lintel=(6, 26, 12), kind=HOME, floor=1)
    aircons(b, f, spread(900, 4), zb, (58, 58, 78, 62), 0.3)
    ub = spread(900, 4)
    dogtooth(b, f, np.concatenate([zb[1:-1] + 20, zb[1:-1] + 38, [z - 46, z - 32]])); b.bars(WALL, f, 0, 900, zb[1:-1] + 29.5, zb[1:-1] + 37, 0, 4, "FTB")
    i, j = [v.astype(int) for v in grid(np.arange(4), np.arange(nf))]
    c = (ub[i] + ub[i + 1]) / 2
    b.bars(TRIM, f, c - 11, c + 11, zb[j + 1] - 64, zb[j + 1] - 28, 6, 13, "FLRTB")
    b.band(TRIM, p, [(0, -12), (12, -8), (12, 8), (0, 12)], [g], skip=(1, 2, 3))
    cornice(b, p, z - 16, 110, 70, METAL, 46, skip=(1, 2, 3))
    escape(b, f, 235, 665, zb[:-1] + 62)
    party(b, r, 0, z, seed=51); party(b, l, 0, z, seed=57); backwall(b, k, 0, nf + 1, z / (nf + 1))
    roof(b, p, z, 100, 28)
    b.hit(-450, 450, 0, 1600, 0, z)
    bulkhead(b, -330, -60, 800, 1200, z, 280); tank(b, 200, 1200, z, 140, 280, 260); deck(b, -400, 380, 150, 650, z, 13, 1)


# ---------------------------------------------------------------- Blender: meshes, export, previews

LOOK = dict(Bronze=((0.13, 0.10, 0.07), 0.7, 0.45), Silver=((0.30, 0.34, 0.37), 1, 0.06), BronzeGlass=((0.24, 0.16, 0.10), 1, 0.3), Blue=((0.20, 0.29, 0.36), 1, 0.06), Clear=((0.16, 0.18, 0.18), 1, 0.06), Smoke=((0.10, 0.11, 0.12), 1, 0.06),
            Old=((0.08, 0.10, 0.11), 1, 0.08), Green=((0.16, 0.25, 0.23), 1, 0.06), Limestone=((0.56, 0.50, 0.42), 0, 0.85), LimestoneDark=((0.30, 0.26, 0.22), 0, 0.8), Travertine=((0.55, 0.47, 0.37), 0, 0.6),
            Granite=((0.10, 0.10, 0.11), 0, 0.35), BrickRed=((0.27, 0.10, 0.07), 0, 0.9), BrickBuff=((0.46, 0.34, 0.22), 0, 0.9), BrickWhite=((0.66, 0.64, 0.60), 0, 0.8), BrickGrey=((0.20, 0.19, 0.19), 0, 0.9),
            BrickDark=((0.09, 0.08, 0.08), 0, 0.9), Concrete=((0.34, 0.33, 0.31), 0, 0.9), ConcreteDark=((0.24, 0.23, 0.22), 0, 0.9), ConcreteWhite=((0.66, 0.65, 0.62), 0, 0.8), Terracotta=((0.70, 0.67, 0.60), 0, 0.4),
            IronCream=((0.60, 0.57, 0.49), 0, 0.5), Alu=((0.55, 0.57, 0.59), 1, 0.4), BlackSteel=((0.03, 0.03, 0.032), 0.6, 0.45), DarkMetal=((0.07, 0.07, 0.075), 0.7, 0.45), WhiteMetal=((0.74, 0.74, 0.72), 0, 0.45),
            Brass=((0.50, 0.33, 0.14), 1, 0.4), GreenPaint=((0.09, 0.16, 0.13), 0, 0.5), RoofDark=((0.12, 0.12, 0.12), 0, 0.95), RoofPale=((0.42, 0.41, 0.39), 0, 0.95), Leaf=((0.06, 0.13, 0.03), 0, 0.8))


def to_mesh(bpy, b):
    """All quads as one mesh with shared corners. Y is mirrored here (see the top), so the corner order turns round."""
    P, A, S, M = [], [], [], []
    names = [s for s in (GLASS, WALL, TRIM, METAL, ROOF, "Leaf") if s in b.q]
    for m, slot in enumerate(names):
        for p, a, s in b.q[slot]:
            P.append(p); A.append(a); S.append(s); M.append(np.full(len(p), m))
    P, A, S, M = np.concatenate(P)[:, ::-1] * (1, -1, 1), np.concatenate(A)[:, ::-1], np.concatenate(S), np.concatenate(M)
    key = np.round(P.reshape(-1, 3) * 50).astype(np.int64)
    _, first, back = np.unique(key[:, 0] * 73856093 ^ key[:, 1] * 19349663 * 4096 ^ key[:, 2] * 83492791 * 16777216, return_index=True, return_inverse=True)
    V = P.reshape(-1, 3)[first]
    F = back.reshape(-1, 4)
    # Triangles arrive as quads with a doubled last corner.
    tri = (F[:, 2] == F[:, 3]) | (F[:, 3] == F[:, 0]) | (F[:, 0] == F[:, 1]) | (F[:, 1] == F[:, 2])
    good = np.where(~tri)[0]
    T, TA, TI = [], [], []
    for n in np.where(tri)[0]:
        keep = [c for c in range(4) if F[n][c] != F[n][c - 1]]
        if len(set(F[n][keep])) == 3 and len(keep) == 3:
            T.append(F[n][keep]); TA.append(A[n][keep]); TI.append(n)
    TI = np.array(TI, int)
    verts = np.concatenate([F[good].reshape(-1), np.array(T, int).reshape(-1)]).astype(np.int32)
    attr = np.concatenate([A[good].reshape(-1, 6), np.array(TA, float).reshape(-1, 6)])
    size = np.concatenate([np.full(len(good), 4), np.full(len(TI), 3)]).astype(np.int32)
    face = np.concatenate([good, TI])
    me = bpy.data.meshes.new(b.name)
    me.vertices.add(len(V)); me.vertices.foreach_set("co", V.astype(np.float32).reshape(-1))
    me.loops.add(len(verts)); me.loops.foreach_set("vertex_index", verts)
    me.polygons.add(len(size)); me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(size)[:-1]]).astype(np.int32)); me.polygons.foreach_set("loop_total", size)
    me.polygons.foreach_set("material_index", M[face].astype(np.int32)); me.polygons.foreach_set("use_smooth", (S[face] | (M[face] != names.index(GLASS))) if b.soft else S[face])
    if b.soft: me.update(calc_edges=True); me.set_sharp_from_angle(angle=math.radians(b.soft))
    for c, name in enumerate(("UV0", "UV1", "UV2")):
        me.uv_layers.new(name=name).data.foreach_set("uv", attr[:, c * 2:c * 2 + 2].astype(np.float32).reshape(-1))
    me.update(calc_edges=True)
    for slot in names:
        skin = b.skins.get(slot, slot)
        mat = bpy.data.materials.new(slot)
        mat.use_nodes = True
        s = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        col, metal, rough = LOOK[skin]
        s.inputs["Base Color"].default_value = (*col, 1); s.inputs["Metallic"].default_value = metal; s.inputs["Roughness"].default_value = rough
        if slot == GLASS:                                    # lamps and lobbies light up in the preview too
            nt = mat.node_tree
            uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UV2"
            sep = nt.nodes.new("ShaderNodeSeparateXYZ"); cmp = nt.nodes.new("ShaderNodeMath"); cmp.operation = "COMPARE"; cmp.inputs[1].default_value = 41; cmp.inputs[2].default_value = 0.6
            mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 3
            nt.links.new(uv.outputs[0], sep.inputs[0]); nt.links.new(sep.outputs[0], cmp.inputs[0]); nt.links.new(cmp.outputs[0], mul.inputs[0]); nt.links.new(mul.outputs[0], s.inputs["Emission Strength"])
            s.inputs["Emission Color"].default_value = (1, 0.8, 0.5, 1)
        me.materials.append(mat)
    return me, V.min(0), V.max(0), int((size - 2).sum()), names


def collision(bpy, b, root):
    """UBX_ boxes and UCX_ hulls next to the mesh; the importer turns them into simple collision."""
    made = []
    cube = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    for i, (x0, x1, y0, y1, z0, z1) in enumerate(b.boxes):
        v = [(x, -y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        made.append(("UBX_%s_%02d" % (b.name, i), v, cube))
    for i, h in enumerate(b.hulls):
        n = len(h) // 2
        made.append(("UCX_%s_%02d" % (b.name, i), [(x, -y, z) for x, y, z in h],
                     [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(k, n + k, n + (k + 1) % n, (k + 1) % n) for k in range(n)]))
    out = []
    for name, v, faces in made:
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(map(float, p)) for p in v], [], faces)
        ob = bpy.data.objects.new(name, me)
        root.objects.link(ob)
        ob.hide_render = True
        out.append(ob)
    return out


def preview(bpy, b, low, high, only=None):
    from mathutils import Vector
    scene = bpy.context.scene
    world = bpy.data.worlds.new("W"); world.use_nodes = True
    nt = world.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    sky = nt.nodes.new("ShaderNodeTexGradient"); tc = nt.nodes.new("ShaderNodeTexCoord"); ramp = nt.nodes.new("ShaderNodeValToRGB"); mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, math.radians(90), 0)
    nt.links.new(tc.outputs["Generated"], mp.inputs[0]); nt.links.new(mp.outputs[0], sky.inputs[0]); nt.links.new(sky.outputs[0], ramp.inputs[0]); nt.links.new(ramp.outputs[0], bg.inputs[0])
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.0, (0.10, 0.10, 0.10, 1)
    el[1].position, el[1].color = 1.0, (0.10, 0.22, 0.50, 1)
    e = el.new(0.02); e.color = (0.62, 0.70, 0.78, 1)
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sun.data.energy = 4; sun.data.angle = 0.01; sun.data.color = (1, 0.9, 0.78)
    sun.rotation_euler = (math.radians(-52), 0, math.radians(38)); scene.collection.objects.link(sun)      # from the street side
    bpy.ops.mesh.primitive_plane_add(size=200000, location=(0, 0, -1)); ground = bpy.context.object
    gm = bpy.data.materials.new("Ground"); gm.use_nodes = True; next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.11, 0.11, 0.115, 1); ground.data.materials.append(gm)
    H = high[2]
    w, d = b.width, b.depth
    shots = dict(street=((w * 0.42 + 300, 1500, 170), (0, -d * 0.1, H * 0.36 if H > 6000 else H * 0.45), 17, (760, 1080)),
                 mid=((w * 0.7 + H * 0.35, H * 0.55 + 1500, H * 0.45), (0, -d / 2, H * 0.5), 26 if H > 6000 else 24, (640, 1080)),
                 air=((-w * 0.7 - 900, 2300, H + 1700), (0, -d / 2, H - 400), 32, (900, 1080)),
                 close=((500, 900, 900), (-300, 0, 1300), 24, (900, 1080)))
    scene.render.engine = "CYCLES"; scene.cycles.samples = 20; scene.cycles.use_denoising = True; scene.cycles.max_bounces = 4; scene.view_settings.view_transform = "AgX"
    scene.render.threads_mode = "FIXED"; scene.render.threads = 14
    files = []
    for name, (eye, aim, lens, res) in shots.items():
        if only and name not in only: continue
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name)); cam.data.lens = lens; cam.data.clip_end = 300000; cam.data.clip_start = 5
        cam.location = eye; cam.rotation_euler = (Vector(aim) - Vector(eye)).to_track_quat("-Z", "Y").to_euler(); scene.collection.objects.link(cam)
        scene.camera = cam; scene.render.resolution_x, scene.render.resolution_y = res
        scene.render.filepath = os.path.join(OUT, "Previews", "%s_%s.png" % (b.name, name))
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    mode = args[1] if len(args) > 1 else ("render" if not args or args[0] not in ("render", "look", "count", "export") else args[0])
    names = args[0].split(",") if args and args[0] not in ("render", "look", "count", "export") else list(BUILD)
    os.makedirs(os.path.join(OUT, "Previews"), exist_ok=True)
    try:
        import bpy
    except ImportError:
        bpy, mode = None, "count"
    book_path = os.path.join(OUT, "towers.json")
    for name in names:
        make, width, depth, about, skins = BUILD[name]
        Face.made = 0
        b = Body(name, width, depth, skins, seed=int(name[-2:]) + (50 if "Mid" in name else 0))
        make(b)
        P = np.concatenate([p for lists in b.q.values() for p, _, _ in lists]).reshape(-1, 3)
        low, high = P.min(0), P.max(0)
        count = sum(len(p) for lists in b.q.values() for p, _, _ in lists) * 2
        print("HV %s: %d triangles, %s .. %s, %d boxes, %d hulls, %s" % (name, count, low.round(), high.round(), len(b.boxes), len(b.hulls), {k: sum(len(p) for p, _, _ in v) * 2 for k, v in b.q.items()}), flush=True)
        if np.isnan(P).any(): print("HV ERROR not a number in", name)
        if mode == "count": continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.unit_settings.system, scene.unit_settings.scale_length = "METRIC", 0.01
        me, lo, hi, tris, slots = to_mesh(bpy, b)
        ob = bpy.data.objects.new(name, me)
        scene.collection.objects.link(ob)
        hits = collision(bpy, b, scene.collection)
        if mode in ("render", "export"):
            for o in [ob] + hits: o.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"MESH"}, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
                                     bake_anim=False, mesh_smooth_type="FACE", use_mesh_modifiers=False)
            book = json.load(open(book_path, encoding="utf-8")) if os.path.exists(book_path) else {}
            book[name] = dict(width=width, depth=depth, height=round(float(max(r["z"] for r in b.roofs))), tip=round(float(high[2])), about=about, triangles=tris,
                              bounds=[[round(float(v), 1) for v in low], [round(float(v), 1) for v in high]], slots={s: b.skins.get(s, s) for s in slots},
                              roofs=sorted(({k: round(float(v), 1) for k, v in r.items()} for r in b.roofs), key=lambda r: r["z"]))
            json.dump(book, open(book_path, "w", encoding="utf-8"), indent=1)
            print("HV exported %s, %d triangles, %.1f MB" % (name, tris, os.path.getsize(os.path.join(OUT, name + ".fbx")) / 1e6), flush=True)
        if mode in ("render", "look"):
            for o in hits: o.hide_viewport = o.hide_render = True
            preview(bpy, b, lo, hi)


if __name__ == "__main__":
    main()
