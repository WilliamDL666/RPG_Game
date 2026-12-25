"""Plans the city on paper: which building stands where, streets, shops, lamps, trees, parked cars. No engine needed.

  python Scripts/plan_manhattan.py            writes SourceArt/City/Plan/plan.json and plan.png in a few seconds

Input: SourceArt/City/Plan/sizes.json (bounds of every usable mesh) and core.json (the film-set core that stays).
Scripts/build_manhattan.py then builds the level from plan.json. Everything is seeded: the same city comes out each time.
Centimetres, X east, Y south, road surface at z = 0. Yaw 0 means the front of a building looks towards -Y (north).
"""
import json
import math
import os
import random

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = os.path.join(HERE, "SourceArt", "City", "Plan")
rng = random.Random(1811)  # the year of the Commissioners' Plan

AVENUES = [-36500.0, -19500.0, 8400.0, 25400.0]
STREETS = [-17500.0, -10000.0, 267.0, 12000.0, 21500.0]
ROAD = 900.0          # half width of a carriageway
WALK = 450.0          # sidewalk
EDGE = ROAD + WALK    # street centre to building line
RING = 5200.0         # depth of the last row of houses that closes the city
CORE = (-18150.0, -8650.0, 7050.0, 10650.0)  # the dressed film-set blocks around the main street
# Narrow lanes that split the long middle blocks: centre x, from y, to y.
LANES = [(-10600.0, -16150.0, -11350.0), (-1800.0, -16150.0, -11350.0), (-11000.0, 13350.0, 20150.0), (-2200.0, 13350.0, 20150.0),
         (-28300.0, -16150.0, -11350.0), (-28300.0, 13350.0, 20150.0), (16900.0, -16150.0, -11350.0), (16900.0, 13350.0, 20150.0)]
LANE_HALF = 500.0
# Two elevated railways down the middle of a street each, one above the other where they cross: from, to (top of the beam).
RAILS = [[-19500.0, -16600.0, 915.0], [-19500.0, 20600.0, 915.0], [-35600.0, 12000.0, 1915.0], [24500.0, 12000.0, 1915.0]]
RAIL_LEGS, RAIL_PIECE, RAIL_CAR = 985.0, 2000.0, 1436.0   # as in ACityLandmarks::BuildElevated
# Houses with a party wall (no windows) on one or both flanks must not show it to a street. -1: the mesh's -X flank only, 2: both.
BLIND = {"SM_Mid_01": 2, "SM_Mid_03": 2, "SM_Mid_04": 2, "SM_Mid_05": 2, "SM_Mid_07": 2, "SM_Mid_08": 2, "SM_Mid_02": -1, "SM_Mid_06": -1}
# How far apart two copies of the same model should stand.
APART = dict(tower=16000.0, office=9000.0, brick=6500.0, mid=6500.0)
FRONT = {(0, -1): 0.0, (1, 0): 90.0, (0, 1): 180.0, (-1, 0): -90.0}  # outward direction -> yaw


def overlaps(a, b, gap=0.0):
    return a[0] < b[2] - gap and b[0] < a[2] - gap and a[1] < b[3] - gap and b[1] < a[3] - gap


class Kit:
    """The buildings to choose from. front: the side of the raw mesh that has the entrance, as its outward direction."""

    def __init__(self):
        with open(os.path.join(PLAN, "sizes.json")) as f:
            sizes = json.load(f)
        with open(os.path.join(PLAN, "catalogue.json")) as f:
            catalogue = json.load(f)
        # Our own towers and infill houses: front towards -Y, building line at y = 0 (canopies and bays reach over the pavement).
        with open(os.path.join(HERE, "SourceArt", "City", "Towers", "towers.json"), encoding="utf-8") as f:
            for name, t in json.load(f).items():
                path = "/Game/City/Towers/" + name
                sizes[path] = dict(lo=[-t["width"] / 2.0, 0.0, 0.0], hi=[t["width"] / 2.0, t["depth"], t["height"]])
                catalogue.setdefault(path, dict(front=[0, -1], style="tower" if "Tower" in name else "mid", weight=1.6,
                                                shops=None if "Tower" in name else "brick" if name[-2:] in ("01", "03", "06", "08") else "office"))
        self.kinds = []
        for path, info in catalogue.items():
            if path not in sizes:
                continue
            s = sizes[path]
            front = info["front"]
            turn = FRONT[tuple(front)]
            lo, hi = s["lo"], s["hi"]
            wide = hi[0] - lo[0] if front[0] == 0 else hi[1] - lo[1]
            deep = hi[1] - lo[1] if front[0] == 0 else hi[0] - lo[0]
            trim = info.get("trim", 0.0)
            self.kinds.append(dict(path=path, name=path.rsplit("/", 1)[1], axis=0 if front[0] == 0 else 1, turn=turn, lo=lo, hi=hi, wide=wide - 2 * trim, deep=deep, high=hi[2], roof=info.get("roof", hi[2]), trim=trim,
                                   style=info["style"], shop=info.get("shop", False), shops=info.get("shops"), weight=info.get("weight", 1.0), sink=info.get("sink", 0.0)))

    def choose(self, room, depth, styles, last):
        fits = [k for k in self.kinds if k["style"] in styles and k["wide"] <= room and k["deep"] <= depth and k["path"] not in last]
        return rng.choices(fits, [k["weight"] * styles[k["style"]] for k in fits])[0] if fits else None


def blind_ends(kind, out):
    """Whether the flank at the start and at the end of a row (running along +axis) is a blank wall."""
    b = BLIND.get(kind["name"], 0)
    ahead = out in ((0, -1), (1, 0))      # the mesh's +X flank looks towards the end of the row
    return (b == 2 or (b == -1 and ahead), b == 2 or (b == -1 and not ahead))


def stretched(kind, f):
    """The same house a few percent wider or narrower."""
    k = dict(kind, lo=list(kind["lo"]), hi=list(kind["hi"]), wide=kind["wide"] * f, trim=kind["trim"] * f)
    k["lo"][k["axis"]] *= f
    k["hi"][k["axis"]] *= f
    k["scale"] = [f if i == k["axis"] else 1.0 for i in range(3)]
    return k


def place(kind, out, along, line, lift=0.0):
    """Stands a building with its front on the building line. out: outward direction, along: start of the lot on the street axis."""
    yaw = FRONT[out] - kind["turn"]
    a = math.radians(yaw)
    ca, sa = round(math.cos(a)), round(math.sin(a))
    xs, ys = [], []
    for x in (kind["lo"][0], kind["hi"][0]):
        for y in (kind["lo"][1], kind["hi"][1]):
            xs.append(x * ca - y * sa)
            ys.append(x * sa + y * ca)
    if out[0] == 0:
        px = along - min(xs) - kind["trim"]
        py = line - (min(ys) if out[1] < 0 else max(ys))
    else:
        py = along - min(ys) - kind["trim"]
        px = line - (min(xs) if out[0] < 0 else max(xs))
    foot = (px + min(xs), py + min(ys), px + max(xs), py + max(ys))
    return dict(mesh=kind["path"], p=[round(px, 1), round(py, 1), round(lift - kind["lo"][2] - kind["sink"], 1)], yaw=(yaw + 180.0) % 360.0 - 180.0, foot=[round(v, 1) for v in foot],
                top=round(kind["roof"] - kind["lo"][2] + lift, 1), style=kind["style"], shop=kind["shop"], shops=kind["shops"], front=True, out=list(out),
                scale=kind.get("scale", [1.0, 1.0, 1.0]), corners=[])


class City:
    def __init__(self):
        self.kit = Kit()
        self.houses, self.taken, self.walls = [], [], []
        with open(os.path.join(PLAN, "core.json")) as f:
            self.core = [tuple(b) for b in json.load(f)["solid"]]
        self.taken += [c[:4] for c in self.core]
        self.stands, self.gaps = {}, []

    def twin(self, kind, x, y):
        """Whether the same model already stands too near."""
        far = 25000.0 if kind["name"] == "SM_Tower_05" else APART[kind["style"]]
        return any(math.hypot(x - a, y - b) < far for a, b in self.stands.get(kind["path"], ()))

    def settle(self, house):
        self.houses.append(house)
        self.taken.append(tuple(house["foot"]))
        self.stands.setdefault(house["mesh"], []).append(((house["foot"][0] + house["foot"][2]) / 2.0, (house["foot"][1] + house["foot"][3]) / 2.0))

    def free(self, rect, gap=5.0):
        return not any(overlaps(rect, t, gap) for t in self.taken)

    def row(self, start, stop, line, out, depth, styles, ends=(False, False)):
        """Fills a street front with houses standing wall to wall: tries many line-ups and keeps the one with the fewest holes. ends: whether the row
        begins and stops at a street corner, where the flank of the house is seen too."""
        best, least = [], 1e9
        far = line - (out[1] or out[0]) * depth  # how deep the lots reach
        lots = (start, min(line, far), stop, max(line, far)) if out[0] == 0 else (min(line, far), start, max(line, far), stop)
        near = [t for t in self.taken if overlaps(lots, t)]
        kinds = [k for k in self.kit.kinds if k["style"] in styles and k["deep"] <= depth]
        seen = {}
        avenue = out[0] != 0 and min(abs(line - a) for a in AVENUES) < EDGE + 50.0
        # An avenue lives from its shops: houses that neither have any nor can take some stay in the side streets.
        shut = lambda k: 0.06 if avenue and not (k["shop"] or k["shops"] or k["name"] in TOWER_SHOPS) else 1.0

        def weight(k, at):
            key = (k["path"], int(at / 1500.0))
            if key not in seen:
                seen[key] = self.twin(k, at if out[0] == 0 else line, line if out[0] == 0 else at)
            return k["weight"] * styles[k["style"]] * shut(k) * (0.02 if seen[key] else 1.0)

        for _ in range(60):
            houses, at, last, holes, used = [], start, [], 0.0, []
            while at < stop - 300.0:
                room, house = stop - at, None
                for limit in (room, room * 0.5, 1300.0, 1000.0):
                    fits = [k for k in kinds if k["wide"] <= min(room, limit) and k["path"] not in last and not (ends[0] and not houses and blind_ends(k, out)[0])]
                    for _ in range(3 if near else 1):
                        if not fits:
                            break
                        pick = rng.choices(fits, [weight(k, at) for k in fits])[0]
                        trial = place(pick, out, at, line)
                        if not any(overlaps(trial["foot"], t, pick["trim"] + 5.0) for t in near):
                            house = trial
                            break
                    if house:
                        break
                if not house:
                    at += 150.0
                    holes += 150.0
                    continue
                houses.append(house)
                used.append((pick, at))
                at += pick["wide"]
                last = (last + [pick["path"]])[-3:]
            tail = max(0.0, stop - at)
            holes += tail
            whole = not near and holes == tail and houses
            if whole and tail <= 0.06 * (stop - start):
                holes = 0.0          # closed by making every house a little wider
            if ends[1] and houses and blind_ends(used[-1][0], out)[1]:
                holes += 1500.0
            holes += sum(120.0 for k, a in used if weight(k, a) < k["weight"] * styles[k["style"]] * shut(k) * 0.5)
            # A repeated model in one row counts like a small hole.
            holes += 250.0 * (len(houses) - len(set(h["mesh"] for h in houses)))
            if holes < least:
                best, least, picks = houses, holes, used if whole else []
        if picks:
            f, at, best = min(1.06, (stop - start) / sum(k["wide"] for k, _ in picks)), start, []
            for k, _ in picks:
                k = stretched(k, f)
                best.append(place(k, out, at, line))
                at += k["wide"]
        side = ((0, -1), (0, 1)) if out[0] else ((-1, 0), (1, 0))
        if best and ends[0] and abs(best[0]["foot"][1 if out[0] else 0] - start) < 80.0: best[0]["corners"].append(side[0])
        if best and ends[1] and abs(best[-1]["foot"][3 if out[0] else 2] - stop) < 80.0: best[-1]["corners"].append(side[1])
        at = start
        for h in best:
            a, b = (h["foot"][1], h["foot"][3]) if out[0] else (h["foot"][0], h["foot"][2])
            if a - at > 60.0: self.gaps.append((out, line, round(at), round(a)))
            at = max(at, b)
            self.settle(h)
        if stop - at > 60.0: self.gaps.append((out, line, round(at), round(stop)))

    def block(self, x0, y0, x1, y1, sides, depth, styles, tall):
        """Street walls round the block, then towers rising from the middle."""
        if "N" in sides: self.row(x0, x1, y0, (0, -1), depth, styles)
        if "S" in sides: self.row(x0, x1, y1, (0, 1), depth, styles)
        if "W" in sides: self.row(y0, y1, x0, (-1, 0), depth, styles)
        if "E" in sides: self.row(y0, y1, x1, (1, 0), depth, styles)
        self.fill(x0, y0, x1, y1, tall, 1500.0, 700.0, 0.0)
        # Rear houses and workshops, a light shaft away from their neighbours: no New York block is hollow.
        self.fill(x0, y0, x1, y1, dict(brick=2.0, mid=1.6, office=1.0) if tall else None, 900.0, 350.0, 260.0)

    def open_fronts(self):
        """Stretches of building line behind which nothing stands within eight metres: out, line, from, to."""
        found = []
        for out, line, a, b in self.gaps:
            begin, at = None, a + 50.0
            while at <= b + 50.0:
                hit = at > b or any(t[0] < (at if out[0] == 0 else line - out[0] * q) < t[2] and t[1] < (line - out[1] * q if out[0] == 0 else at) < t[3] for t in self.taken for q in (100.0, 400.0, 800.0))
                if not hit and begin is None:
                    begin = at - 50.0
                if hit and begin is not None:
                    if at - 50.0 - begin > 100.0: found.append((out, line, round(begin), round(at - 50.0)))
                    begin = None
                at += 50.0
        return found

    def fill(self, x0, y0, x1, y1, styles, inset, step, gap):
        """Houses that stand inside a block, wherever there is still room."""
        y = y0 + inset
        while styles and y < y1 - inset:
            x = x0 + inset
            while x < x1 - inset:
                for _ in range(1 if gap <= 0.0 else 3):
                    pick = self.kit.choose(5200.0, 5200.0, styles, [k["path"] for k in self.kit.kinds if self.twin(k, x, y)])
                    if not pick:
                        break
                    house = place(pick, rng.choice(list(FRONT)), 0.0, 0.0)
                    f = house["foot"]
                    dx, dy = x - f[0], y - f[1]
                    foot = [f[0] + dx, f[1] + dy, f[2] + dx, f[3] + dy]
                    if foot[2] < x1 - 300.0 and foot[3] < y1 - 300.0 and self.free(foot, -gap):
                        house["foot"] = [round(v, 1) for v in foot]
                        house["p"][0], house["p"][1] = round(house["p"][0] + dx, 1), round(house["p"][1] + dy, 1)
                        house["shop"] = house["front"] = False      # stands inside the block: nobody walks past
                        self.settle(house)
                        break
                x += step
            y += step


def build():
    city = City()
    mix = dict(tower=1.0, office=1.6, brick=1.8, mid=2.0)
    grand = dict(tower=1.5, office=1.8, mid=2.4, brick=0.8)
    quiet = dict(brick=3.0, mid=1.6, office=0.7, tower=0.35)
    core = dict(tower=1.0, office=1.0)
    cols = [(AVENUES[i] + EDGE, AVENUES[i + 1] - EDGE) for i in range(3)]
    rows = [(STREETS[i] + EDGE, STREETS[i + 1] - EDGE) for i in range(4)]
    for c, (x0, x1) in enumerate(cols):
        for r, (y0, y1) in enumerate(rows):
            if c == 1 and r in (1, 2):
                continue
            cuts = sorted(l[0] for l in LANES if x0 < l[0] < x1 and y0 - 1 <= l[1] and l[2] <= y1 + 1)
            edges = [x0] + [v for cut in cuts for v in (cut - LANE_HALF - 100.0, cut + LANE_HALF + 100.0)] + [x1]
            for i in range(0, len(edges), 2):
                a, b = edges[i], edges[i + 1]
                # Avenue fronts first: they get the towers and the shops.
                if i == 0: city.row(y0, y1, a, (-1, 0), 4200.0, grand, (True, True))
                if i == len(edges) - 2: city.row(y0, y1, b, (1, 0), 4200.0, grand, (True, True))
                sides = "NS" + ("E" if i < len(edges) - 2 else "") + ("W" if i > 0 else "")
                city.block(a, y0, b, y1, sides, min(4200.0, (y1 - y0) * 0.55), mix if r in (1, 2) else quiet, core)
    # The two middle blocks keep the film set; new houses only close its back sides.
    x0, y0, x1, y1 = CORE
    city.block(x0, y0, x1, 267.0 - EDGE - 300.0, "NWE", 4200.0, mix, core)
    city.block(x0, 267.0 + EDGE + 300.0, x1, y1, "SWE", 4200.0, mix, core)
    # The far side of the outermost streets closes the city all round.
    xa, xb, ya, yb = AVENUES[0], AVENUES[-1], STREETS[0], STREETS[-1]
    for (s0, s1) in [(xa - EDGE - RING, xa - EDGE)] + cols + [(xb + EDGE, xb + EDGE + RING)]:
        city.row(s0, s1, ya - EDGE, (0, 1), RING, grand, (s0 > xa, s1 < xb))
        city.row(s0, s1, yb + EDGE, (0, -1), RING, grand, (s0 > xa, s1 < xb))
    for (s0, s1) in rows:
        city.row(s0, s1, xa - EDGE, (1, 0), RING, grand, (True, True))
        city.row(s0, s1, xb + EDGE, (-1, 0), RING, grand, (True, True))
    return city


# --------------------------------------------------------------------------------------------------
# Streets. Everything is a list of placements: [x, y, z, yaw, sx, sy, sz], grouped by mesh.

GROUND, STREET, TREES = "/Game/City/Ground/SM_Gr_", "/Game/City/Street/SM_St_", "/Game/NYC1950/Meshes/Foliage/"
OUTSIDE = 42000.0     # how far the avenues run on beyond the last crossing, for the view


# What stands at the kerb: length, how often; the order is that of AStreetTraffic's car table (Taxi, Sedan, SUV, Van, Pickup, Bus, Truck).
PARKED = [(474.0, 5), (484.0, 34), (488.0, 33), (598.0, 10), (578.0, 9), (1220.0, 0), (762.0, 4)]
PAINTS = [[0.70, 0.70, 0.69]] * 5 + [[0.010, 0.010, 0.012]] * 5 + [[0.42, 0.43, 0.45]] * 3 + [[0.22, 0.23, 0.24]] * 3 + [[0.075, 0.080, 0.088]] * 3 + [[0.015, 0.035, 0.10], [0.17, 0.010, 0.012], [0.04, 0.09, 0.16], [0.025, 0.045, 0.035]]


# Trees: mesh, its height in cm, how often. City trees are slim and stand eight to ten metres tall; a few have turned red.
TREE_KINDS = [("SM_Tree_02_V2", 1600.0, 6, 0.72), ("SM_Tree_0_2", 1430.0, 3, 1.0), ("SM_MapleTree2", 1430.0, 1, 1.0)]


def tree(low, high):
    """Which tree, and the scale that makes it between low and high tall; broad crowns are drawn in, they grow between houses."""
    t = rng.choices(range(len(TREE_KINDS)), [k[2] for k in TREE_KINDS])[0]
    k = rng.uniform(low, high) / TREE_KINDS[t][1]
    w = k * TREE_KINDS[t][3] * rng.uniform(0.94, 1.06)
    return "TREE%d" % t, (w, w, k)


class Dressing:
    def __init__(self):
        self.sets, self.lamps, self.parked = {}, [], []

    def add(self, group, mesh, x, y, z=0.0, yaw=0.0, scale=(1.0, 1.0, 1.0), solid=True, cull=0.0, shadow=True):
        key = "|".join((group, mesh, str(int(solid)), str(int(cull)), str(int(shadow))))
        self.sets.setdefault(key, []).append([round(x, 1), round(y, 1), round(z, 2), round(yaw % 360.0, 2)] + [round(v, 4) for v in scale])


def frame(vertical, centre, at, side=0.0):
    """A point on a street: at = distance along it, side = offset to the right when looking along +axis."""
    return (centre - side, at) if vertical else (at, centre + side)


PROP, SET_PROP = "/Game/NYC1950/Meshes/Props/SM_", "/Game/NewYorkCity/Geometry/SM_"


def railway():
    """Where the elevated lines set their feet: ordinary frames every forty metres, stations near both ends with two frames of their own and a lift.
    Returns per line: (vertical, centre, height, start, sign), frames, stations; positions are street coordinates."""
    lines = []
    for p, q in zip(RAILS[::2], RAILS[1::2]):
        vertical = p[0] == q[0]
        centre, start, stop = (p[0], p[1], q[1]) if vertical else (p[1], p[0], q[0])
        length = math.floor((stop - start) / RAIL_PIECE) * RAIL_PIECE
        across = STREETS if vertical else AVENUES
        paved = lambda at: all(abs(at - c) > EDGE + 90.0 for c in across)
        reach, stations, frames = RAIL_CAR * 1.5 + 120.0, [], []
        for end in (0, 1):
            for step in range(0, 9000, 50):
                at = start + (length - reach - step if end else reach + step)
                if all(paved(at + o) for o in (-1000.0, 0.0, 1000.0)):
                    stations.append(at)
                    break
        taken = [at + o for at in stations for o in (-1000.0, 1000.0)]
        at = start + 150.0
        while at < start + length:
            spot = next((at + o for k in range(0, 1700, 50) for o in (k, -k) if start + 90.0 < at + o < start + length - 90.0 and paved(at + o)), None)
            if spot is not None and all(abs(spot - t) > 1800.0 for t in taken):
                frames.append(spot)
                taken.append(spot)
            at += 4000.0
        lines.append(dict(vertical=vertical, centre=centre, z=p[2], start=start, stations=stations, frames=frames))
    return lines


LINES = railway()


def street(d, vertical, centre, a, b, live, lots):
    """One stretch between two crossings: carriageway, markings, sidewalks and furniture. live: with traffic and people."""
    yaw = 90.0 if vertical else 0.0
    length = b - a
    if length < 400.0:
        return
    n = max(1, round(length / 4000.0))
    piece = length / n
    for i in range(n):
        x, y = frame(vertical, centre, a + i * piece)   # pieces begin at their origin and share the road's middle
        size = (piece / 4000.0, 1.0, 1.0)
        d.add("Road", GROUND + "Road_4000", x, y, 0.0, yaw, size)
        d.add("Road", GROUND + "CentreLine_4000", x, y, 0.0, yaw, size, False, 30000.0, False)
        d.add("Road", GROUND + "LaneDash_4000", x, y, 0.0, yaw, size, False, 30000.0, False)
        d.add("Road", GROUND + "ParkLine_4000", x, y, 0.0, yaw, size, False, 20000.0, False)
        if live and vertical and centre in AVENUES[1:3]:
            d.add("Road", GROUND + "BusLane_4000", x, y, 0.0, yaw, size, False, 20000.0, False)
            bx, by = frame(vertical, centre, a + (i + 1) * piece)
            d.add("Road", GROUND + "BusLane_4000", bx, by, 0.0, yaw + 180.0, size, False, 20000.0, False)
        if live:
            # Leaves and litter lie along one kerb of the piece: once for each side of the road.
            d.add("Road", GROUND + "Gutter", x, y, 0.0, yaw, size, False, 7000.0, False)
            x, y = frame(vertical, centre, a + (i + 1) * piece)
            d.add("Road", GROUND + "Gutter", x, y, 0.0, yaw + 180.0, size, False, 7000.0, False)
    m = max(1, round(length / 1000.0))
    slab = length / m
    for i in range(m):
        # A slab begins at the kerb and reaches away from the road.
        x, y = frame(vertical, centre, a + i * slab, ROAD)
        d.add("Road", GROUND + "Walk_1000", x, y, 0.0, yaw, (slab / 1000.0, 1.0, 1.0))
        x, y = frame(vertical, centre, a + (i + 1) * slab, -ROAD)
        d.add("Road", GROUND + "Walk_1000", x, y, 0.0, yaw + 180.0, (slab / 1000.0, 1.0, 1.0))
    # Arrows where the lanes line up for the lights.
    for turn, at in ((0.0, b - 900.0), (180.0, a + 900.0)):
        if live and length > 3000.0:
            x, y = frame(vertical, centre, at)
            d.add("Road", GROUND + "ArrowStraight", x, y, 0.0, yaw + turn, solid=False, cull=15000.0, shadow=False)
            d.add("Road", GROUND + "ArrowLeft", x, y, 0.0, yaw + turn, solid=False, cull=15000.0, shadow=False)
    if not live:
        return
    # Furniture: each side keeps a list of what stands along the kerb and in the parking lane, so nothing is ever put into something else.
    for side in (-1, 1):
        out = yaw + (180.0 if side > 0 else 0.0) + 90.0   # towards the road
        flow = 1.0 if side > 0 else -1.0                  # the way the traffic runs on this side
        kerb, lane, seen = [], [], {}
        for line in LINES:
            if line["vertical"] == vertical and line["centre"] == centre:
                feet = line["frames"] + [at + o for at in line["stations"] for o in (-1000.0, 1000.0)]
                kerb += [(at - 130.0, at + 130.0) for at in feet]
                if side > 0:      # the lift from the platform comes down here
                    kerb += [(at - 230.0, at + 230.0) for at in line["stations"]]
        if not vertical:          # the mouths of the back lanes stay open
            mouths = [(l[0] - LANE_HALF - 120.0, l[0] + LANE_HALF + 120.0) for l in LANES if min(abs(l[1] - centre - side * EDGE), abs(l[2] - centre - side * EDGE)) < 5.0]
            kerb += mouths
            lane += mouths

        def spot(taken, at, half):
            return a + 330.0 + half < at < b - 330.0 - half and not any(at - half < t[1] and t[0] < at + half for t in taken)

        def put(name, at, half, off, group="Props", turn=0.0, z=15.0, cull=0.0, solid=True, shadow=True, park=0.0, scale=1.0, apart=0.0):
            """One piece at the kerb: half = room it needs along the street, off = distance from the kerb line, park = parking it keeps free."""
            if not spot(kerb, at, half) or any(abs(at - t) < apart for t in seen.get(name, ())):
                return False
            kerb.append((at - half, at + half))
            seen.setdefault(name, []).append(at)
            if park:
                lane.append((at - park, at + park))
            x, y = frame(vertical, centre, at, side * (ROAD + off))
            d.add(group, name if group == "Trees" or name[0] == "/" else STREET + name, x, y, z, out + turn, scale if isinstance(scale, tuple) else (scale,) * 3, solid, cull, shadow)
            return True

        def near(name, at, half, off, **more):
            """The big pieces look for the closest free place."""
            return any(put(name, at + shift, half, off, **more) for shift in (0.0, 200.0, -200.0, 400.0, -400.0, 600.0, -600.0))

        at = a + 700.0 + (0.0 if side > 0 else 1300.0)
        while at < b - 400.0:
            if put("Lamp", at, 45.0, 70.0):
                hx, hy = frame(vertical, centre, at, side * (ROAD - 180.0))
                d.lamps.append([round(hx, 1), round(hy, 1), 860.0])
            at += 2600.0
        first, last = (a, b) if flow > 0 else (b, a)      # where the traffic enters and leaves this stretch
        if vertical and length > 5000.0:
            near("BusShelter", last - flow * 1700.0, 300.0, 130.0, park=850.0)
            if rng.random() < 0.55:
                near("SubwayEntranceFlat", first + flow * 760.0, 300.0, 130.0)
        # Trees at an even beat, as they are planted, each in its pit; whatever else stands here comes after them.
        at = a + rng.uniform(420.0, 700.0)
        while at < b - 380.0:
            name, k = tree(800.0, 1050.0)
            for shift in (0.0, 120.0, -120.0, 240.0, -240.0):
                if rng.random() < 0.93 and put(name, at + shift, 130.0, 95.0, "Trees", rng.uniform(0, 360), scale=k):
                    x, y = frame(vertical, centre, at + shift, side * (ROAD + 95.0))
                    d.add("Props", SET_PROP + rng.choice(("TreePlace01", "TreePlace02")), x, y, 15.0, out, solid=False, cull=9000.0, shadow=False)
                    break
            at += rng.uniform(780.0, 940.0)
        if vertical and length > 5000.0:
            if rng.random() < 0.6:
                near("Kiosk", first + flow * 1500.0, 230.0, 130.0)
        if rng.random() < (0.75 if vertical else 0.4):
            near("FoodCart", last - flow * rng.uniform(560.0, 700.0), 190.0, 150.0)
        if rng.random() < 0.4:
            near("BikeDock", rng.uniform(a + 1500.0, b - 1500.0), 280.0, 100.0)
        if rng.random() < 0.3:
            # A steam stack where the street has been opened: it stands in the parking lane between cones.
            at = rng.uniform(a + 1500.0, b - 1500.0)
            lane.append((at - 330.0, at + 330.0))
            x, y = frame(vertical, centre, at, side * (ROAD - 150.0))
            d.add("Props", STREET + "SteamStack", x, y, -5.0, out)
            for dx, dy in ((-190.0, 60.0), (-200.0, -80.0), (190.0, 70.0), (205.0, -70.0)):
                x, y = frame(vertical, centre, at + dx, side * (ROAD - 150.0) + dy)
                d.add("Props", STREET + "Cone", x, y, -5.0, rng.uniform(0, 360), cull=8000.0)
        # The small things of a pavement, never two of a kind side by side.
        near(SET_PROP + rng.choice(("PostBox01", "PostBox02")), rng.uniform(a + 900.0, b - 900.0), 60.0, 75.0, cull=12000.0)
        at = a + 380.0
        while at < b - 380.0:
            pick = rng.random()
            if pick < 0.20:       # rubbish bags wait at the kerb for the night's collection
                if put("TrashBasket", at, 150.0, 70.0, cull=9000.0) if rng.random() < 0.3 else spot(kerb, at, 150.0):
                    kerb.append((at - 150.0, at + 150.0))
                    for _ in range(rng.randrange(4, 10)):
                        x, y = frame(vertical, centre, at + rng.uniform(-110.0, 110.0), side * (ROAD + rng.uniform(48.0, 125.0)))
                        d.add("Props", PROP + "GarbageBag_0%d" % rng.randrange(1, 4), x, y, 15.0, rng.uniform(0, 360), (rng.uniform(0.9, 1.35),) * 3, False, 7000.0)
            elif pick < 0.34: put("TrashBasket", at, 45.0, 75.0, cull=9000.0, apart=2500.0)
            elif pick < 0.44: put("Hydrant", at, 35.0, 60.0, cull=9000.0, park=260.0, apart=4500.0)
            elif pick < 0.54: put("NewsRacks", at, 120.0, 70.0, cull=12000.0, apart=6000.0)
            elif pick < 0.66: put("ParkingMeter", at, 40.0, 60.0, cull=9000.0, apart=900.0)
            elif pick < 0.74: put("PlanterBench", at, 185.0, 120.0, apart=3000.0)
            elif pick < 0.84: put(PROP + "Bicycle_0%d" % rng.randrange(1, 3), at, 60.0, 62.0, turn=rng.choice((90.0, 86.0, 270.0)), cull=8000.0, solid=False, apart=1200.0)
            elif pick < 0.90: put(PROP + "Dustbin_0%d" % rng.randrange(1, 6), at, 45.0, 70.0, cull=8000.0, apart=1500.0)
            at += rng.uniform(200.0, 420.0)
        # Along the house fronts: cellar hatches, gratings, now and then a builder's shed over the pavement.
        shed = (0.0, 0.0)
        if length > 4000.0 and rng.random() < 0.22:
            n = rng.randrange(3, 7)
            start = rng.uniform(a + 300.0, b - 300.0 - 500.0 * n)
            shed = (start, start + 500.0 * n)
            for i in range(n):
                x, y = frame(vertical, centre, start + 500.0 * (i + 0.5), side * (EDGE - 145.0))
                d.add("Props", STREET + "Scaffold", x, y, 15.0, out)
        at = a + rng.uniform(300.0, 900.0)
        while at < b - 300.0:
            if not shed[0] - 200.0 < at < shed[1] + 200.0:
                name, off = rng.choice((("CellarDoor", EDGE - 95.0), ("VentGrate", ROAD + 215.0)))
                x, y = frame(vertical, centre, at, side * off)
                d.add("Props", STREET + name, x, y, 15.0, out, solid=False, cull=6000.0, shadow=False)
            at += rng.uniform(900.0, 2400.0)
        # The kerb lane: parked cars nose to tail, with gaps for hydrants, bus stops and driveways.
        at = a + 480.0
        while at < b - 700.0:
            kind = rng.choices(range(len(PARKED)), [c[1] for c in PARKED])[0]
            half = PARKED[kind][0] / 2.0
            mid = at + half
            clash = [t for t in lane if mid - half < t[1] and t[0] < mid + half]
            if clash:
                at = max(t[1] for t in clash) + 30.0
                continue
            if rng.random() < 0.88:
                x, y = frame(vertical, centre, mid, side * (ROAD - (130.0 if PARKED[kind][0] < 590.0 else 145.0)) + rng.uniform(-10.0, 10.0))
                d.parked.append([round(x, 1), round(y, 1), -5.0, round((yaw + (0.0 if side > 0 else 180.0) + rng.uniform(-1.2, 1.2)) % 360.0, 2), kind, rng.randrange(len(PAINTS))])
            at = mid + half + rng.uniform(70.0, 160.0)
        for _ in range(max(1, int(length / 3500.0))):
            off = rng.uniform(100.0, 600.0)
            x, y = frame(vertical, centre, rng.uniform(a + 300.0, b - 300.0), side * off)
            d.add("Road", GROUND + "Manhole", x, y, -6.0 * (off / ROAD) ** 2, rng.uniform(0, 360), solid=False, cull=6000.0, shadow=False)
        x, y = frame(vertical, centre, a + 350.0 if side > 0 else b - 350.0)
        d.add("Road", GROUND + "Drain", x, y, 0.0, yaw + (0.0 if side > 0 else 180.0), solid=False, cull=6000.0, shadow=False)


def crossing(d, x, y):
    d.add("Road", GROUND + "Cross", x, y)
    for yaw, dx, dy in ((0.0, 1, 0), (90.0, 0, 1), (180.0, -1, 0), (270.0, 0, -1)):
        # The arm that leaves the crossing in direction (dx, dy).
        d.add("Road", GROUND + "Road_4000", x + dx * ROAD, y + dy * ROAD, 0.0, yaw, (WALK / 4000.0, 1.0, 1.0))
        d.add("Road", GROUND + "Zebra", x + dx * 1130.0, y + dy * 1130.0, 0.0, yaw, solid=False, cull=25000.0, shadow=False)
        d.add("Road", GROUND + "StopLine", x + dx * 1420.0, y + dy * 1420.0, 0.0, yaw + 180.0, solid=False, cull=20000.0, shadow=False)
        cx, cy = (1, 1) if yaw == 0.0 else (-1, 1) if yaw == 90.0 else (-1, -1) if yaw == 180.0 else (1, -1)
        d.add("Road", GROUND + "WalkCorner", x + cx * ROAD, y + cy * ROAD, 0.0, yaw)
        sx, sy = x + cx * (ROAD + 230.0), y + cy * (ROAD + 230.0)
        d.add("Props", STREET + rng.choice(["StreetSign", "StreetSignB", "StreetSignC"]), sx + cx * 60.0, sy - cy * 160.0, 15.0, yaw)
        d.add("Props", STREET + "TrashBasket", sx + cx * 150.0, sy + cy * 20.0, 15.0, yaw, cull=9000.0)
        d.add("Road", GROUND + "Manhole", x + rng.uniform(-620.0, 620.0), y + rng.uniform(-620.0, 620.0), -2.0, rng.uniform(0, 360), solid=False, cull=6000.0, shadow=False)
        d.add("Props", STREET + "StormGrate", x + cx * (ROAD + 480.0), y + cy * (ROAD - 34.0), -5.5, 90.0, solid=False, cull=6000.0, shadow=False)
        # Bollards keep cars off the corner, on the arc between the two crossings.
        for t in (22.0, 38.0, 52.0, 68.0):
            bx, by = 450.0 - 385.0 * math.cos(math.radians(t)), 450.0 - 385.0 * math.sin(math.radians(t))
            d.add("Props", STREET + "Bollard", x + cx * (ROAD + bx), y + cy * (ROAD + by), 15.0, 0.0, cull=9000.0)


def streets(city):
    d = Dressing()
    for x in AVENUES:
        for y in STREETS:
            crossing(d, x, y)
        for i in range(len(STREETS) - 1):
            street(d, True, x, STREETS[i] + EDGE, STREETS[i + 1] - EDGE, True, None)
        street(d, True, x, STREETS[0] - EDGE - OUTSIDE, STREETS[0] - EDGE, False, None)
        street(d, True, x, STREETS[-1] + EDGE, STREETS[-1] + EDGE + OUTSIDE, False, None)
    for y in STREETS:
        for i in range(len(AVENUES) - 1):
            if y == 267.0 and i == 1:
                continue  # the main street keeps its own dressing
            street(d, False, y, AVENUES[i] + EDGE, AVENUES[i + 1] - EDGE, True, None)
        street(d, False, y, AVENUES[0] - EDGE - OUTSIDE, AVENUES[0] - EDGE, False, None)
        street(d, False, y, AVENUES[-1] + EDGE, AVENUES[-1] + EDGE + OUTSIDE, False, None)
    # Ground of every block, level with the sidewalks.
    for i in range(len(AVENUES) - 1):
        for j in range(len(STREETS) - 1):
            x0, x1, y0, y1 = AVENUES[i] + EDGE, AVENUES[i + 1] - EDGE, STREETS[j] + EDGE, STREETS[j + 1] - EDGE
            nx, ny = math.ceil((x1 - x0) / 4000.0), math.ceil((y1 - y0) / 4000.0)
            for a in range(nx):
                for b in range(ny):
                    if i == 1 and j in (1, 2):
                        # Under the film set the old floor stays; only the strip behind it is new.
                        continue
                    d.add("Road", GROUND + "Lot", x0 + (a + 0.5) * (x1 - x0) / nx, y0 + (b + 0.5) * (y1 - y0) / ny, 14.0, 0.0, ((x1 - x0) / nx / 4000.0, (y1 - y0) / ny / 4000.0, 1.0))
    return d


# Shop fronts: name, width, how often. They stand against a blank ground floor (catalogue: "shops": "brick" or "office").
FRONTS = {
    "brick": [("Shop_Coffee", 500, 3), ("Shop_Pizza", 500, 3), ("Shop_Noodles", 500, 3), ("Shop_Barber", 500, 2), ("Shop_Flowers", 500, 2), ("Shop_Tea", 500, 2), ("Shop_Shutter", 500, 2),
              ("Shop_Laundry", 800, 2), ("Shop_Books", 800, 2), ("Shop_Deli", 1000, 3), ("Shop_Sneakers", 800, 1), ("Shop_Pharmacy", 1000, 1)],
    "office": [("Shop_Bank", 1000, 3), ("Shop_Pharmacy", 1000, 2), ("Shop_Phones", 800, 3), ("Shop_Showroom", 1000, 2), ("Shop_Sneakers", 800, 2), ("Shop_Hotel", 1000, 1), ("Shop_Coffee", 500, 2), ("Shop_Books", 800, 1),
               ("Shop_Tea", 500, 2), ("Shop_Flowers", 500, 2), ("Shop_Noodles", 500, 2), ("Shop_Barber", 500, 1), ("Shop_Pizza", 500, 1)],
}
SHOPS, PILASTER = "/Game/City/Shops/SM_", 46.0


# Towers keep their own lobby in the middle; the shops stand left and right of it. Margin at the corners, half width of the lobby.
TOWER_SHOPS = {"SM_Tower_01": (250.0, 650.0), "SM_Tower_02": (200.0, 700.0), "SM_Tower_03": (250.0, 600.0), "SM_Tower_05": (200.0, 450.0), "SM_Tower_06": (250.0, 700.0),
               "SM_Tower_07": (150.0, 500.0), "SM_Tower_09": (300.0, 800.0), "SM_Tower_10": (200.0, 600.0)}


def run(d, corner, yaw, start, stop, kind, last, lobby=False, cornice=True):
    """A row of shop fronts on a wall, from start to stop along it. Picks the widths that fill it best, stretched by up to an eighth."""
    a = math.radians(yaw)
    ax, ay = round(math.cos(a)), round(math.sin(a))
    ox, oy = ay, -ax                       # out into the street
    put = lambda name, t, k=1.0, z=15.0, **more: d.add("Shops", SHOPS + name, corner[0] + ax * t, corner[1] + ay * t, z, yaw, (k, 1.0, 1.0), **more)
    length = stop - start
    if length < 230.0:
        return 0
    sizes = sorted({f[1] for f in FRONTS[kind]})
    first = [1000] if lobby and length > 1900.0 else []
    lines = []

    def grow(widths):
        used = sum(widths) + (len(widths) + 1) * PILASTER
        if used > length:
            return
        k = (length - (len(widths) + 1) * PILASTER) / max(1.0, sum(widths))
        lines.append((0.0 if k <= 1.12 else (k - 1.0) * sum(widths), rng.random() + 0.12 * widths.count(500), widths))
        for w in sizes:
            if len(widths) <= len(first) or w >= widths[-1]:
                grow(widths + [w])
    grow(first)
    rest, _, widths = min(lines)
    row = [("Lobby", 1000)] * len(first)
    mid = (corner[0] + ax * (start + stop) / 2.0, corner[1] + ay * (start + stop) / 2.0)
    for w in widths[len(first):]:
        # No chain opens two branches in one street view: the pick is the shop whose nearest branch is farthest off, or any that is 70 m away.
        fits = [(min([math.dist(mid, at) for name, at in last if name == f[0]] + [90000.0]), f) for f in FRONTS[kind] if f[1] == w]
        fresh = [f for off, f in fits if off > 7000.0] or [max(fits, key=lambda o: o[0])[1]]
        pick = rng.choices(fresh, [f[2] / (1.0 + sum(name == f[0] for name, _ in last)) for f in fresh])[0]
        row.append((pick[0], w))
        last.append((pick[0], mid))
    rng.shuffle(row)
    if rest > 0.0:                          # a door to the stairs, or the cellar shutter
        gap = length - sum(widths) - (len(row) + 2) * PILASTER
        if gap > 120.0: row.insert(rng.randrange(len(row) + 1), ("Shop_Shutter", -gap))
    k = (length - (len(row) + 1) * PILASTER - sum(-w for _, w in row if w < 0)) / max(1.0, sum(w for _, w in row if w > 0))
    at = start
    for name, w in row:
        put("Shop_Pilaster", at + PILASTER / 2.0)
        at += PILASTER
        wide = -w if w < 0 else w * k
        put(name, at, wide / (500.0 if w < 0 else w))
        goods(d, name, corner, (ax, ay), (ox, oy), at, wide, yaw)
        at += wide
    put("Shop_Pilaster", at + PILASTER / 2.0)
    if cornice:
        n = max(1, round(length / 500.0))
        for i in range(n):
            put("Shop_Cornice", start + i * length / n, length / n / 500.0, 575.0, cull=20000.0)
    return len(row)


def goods(d, name, corner, along, out, at, wide, yaw):
    """What a shop puts out on the pavement."""
    def add(prop, t, off, turn=0.0, k=1.0, cull=7000.0, solid=False):
        d.add("Props", prop, corner[0] + along[0] * t + out[0] * off, corner[1] + along[1] * t + out[1] * off, 15.0, yaw + turn, (k, k, k), solid, cull)
    # The fronts carry crates, buckets and planters of their own. This is only what would stand in the free part of the pavement, clear of the doors.
    if name in ("Shop_Coffee", "Shop_Tea", "Shop_Pizza", "Shop_Noodles") and rng.random() < 0.7:
        t = 0.27 if name == "Shop_Pizza" else 0.73
        add(PROP + "ClothTable01", at + wide * t, 165.0, 0.0, 0.62)
        for o in (-62.0, 62.0):
            add(PROP + "Stool_%d" % rng.randrange(1, 4), at + wide * t + o, 165.0 + rng.uniform(-14.0, 14.0), rng.uniform(0.0, 360.0))
    elif name == "Shop_Laundry" and rng.random() < 0.5:
        add(PROP + "Bench_04", at + wide * 0.5, 95.0, 180.0)


# The show street keeps its film-set houses, whose ground floors are blank glass or shut gates. From, to, wall (measured in the game with HvProbe), side, kind.
CORE_FRONTS = [(-14380.0, -11620.0, -1096.0, 1, "office"), (-10830.0, -7620.0, -1056.0, 1, "office"), (-6380.0, -2380.0, -1143.0, 1, "brick"), (-1560.0, -290.0, -1167.0, 1, "brick"),
               (120.0, 840.0, -986.0, 1, "brick"), (2430.0, 3230.0, -1010.0, 1, "brick"), (4480.0, 6380.0, -1095.0, 1, "office"),
               (-16880.0, -14920.0, 1711.0, -1, "office"), (-3360.0, -790.0, 1622.0, -1, "brick"), (20.0, 1480.0, 1488.0, -1, "brick")]


def shops(city, d):
    """Rows of shops along every ground floor that has none of its own, round the corner as well, and on both sides of a tower's lobby."""
    count, last = 0, []
    walls = {(0, -1): lambda f: (f[0], f[1], f[2] - f[0]), (1, 0): lambda f: (f[2], f[1], f[3] - f[1]), (0, 1): lambda f: (f[2], f[3], f[2] - f[0]), (-1, 0): lambda f: (f[0], f[3], f[3] - f[1])}
    for a, b, y, side, kind in CORE_FRONTS:
        count += run(d, (b if side > 0 else a, y), FRONT[(0, side)], 0.0, b - a, kind, last)
    for h in city.houses:
        if not h.get("front"):
            continue
        out, name = tuple(h["out"]), h["mesh"].rsplit("/", 1)[1]
        x, y, long = walls[out](h["foot"])
        if name in TOWER_SHOPS:
            edge, half = TOWER_SHOPS[name]
            count += run(d, (x, y), FRONT[out], edge, long / 2.0 - half, "office", last, cornice=False) + run(d, (x, y), FRONT[out], long / 2.0 + half, long - edge, "office", last, cornice=False)
        elif h.get("shops"):
            count += run(d, (x, y), FRONT[out], 0.0, long, h["shops"], last, h["shops"] == "office")
        else:
            continue
        for flank in h["corners"]:
            fx, fy, deep = walls[flank](h["foot"])
            part = min(deep, 1546.0 if name not in TOWER_SHOPS else 1092.0)
            edge = TOWER_SHOPS[name][0] if name in TOWER_SHOPS else 0.0
            # The wall is walked from left to right; the street corner is at one end of it.
            left = abs((fx - x) if out[0] else (fy - y)) < 1.0
            a, b = (edge, edge + part) if left else (deep - part - edge, deep - edge)
            count += run(d, (fx, fy), FRONT[flank], a, b, h.get("shops") or "office", last, cornice=name not in TOWER_SHOPS)
    return count


def yards(city, d):
    """Trees, sheds full of plant and parked vans in what is left open behind the houses: it is seen from every roof."""
    count = 0
    cols = [(AVENUES[i] + EDGE, AVENUES[i + 1] - EDGE) for i in range(3)]
    rows = [(STREETS[i] + EDGE, STREETS[i + 1] - EDGE) for i in range(4)]
    lanes = [(l[0] - LANE_HALF - 100.0, l[1], l[0] + LANE_HALF + 100.0, l[2]) for l in LANES]
    core = (CORE[0], 267.0 - EDGE - 300.0, CORE[2], 267.0 + EDGE + 300.0)
    used = []
    for x0, x1 in cols:
        for y0, y1 in rows:
            for _ in range(int((x1 - x0) * (y1 - y0) / 420000.0)):
                x, y = rng.uniform(x0 + 700.0, x1 - 700.0), rng.uniform(y0 + 700.0, y1 - 700.0)
                r = rng.choice((170.0, 170.0, 170.0, 230.0))
                spot = (x - r, y - r, x + r, y + r)
                if not city.free(spot, -20.0) or any(overlaps(spot, o) for o in used + lanes + [core]):
                    continue
                used.append(spot)
                if r < 200.0:
                    name, k = tree(800.0, 1350.0)
                    d.add("Trees", name, x, y, 14.0, rng.uniform(0.0, 360.0), k, solid=False, cull=26000.0)
                else:
                    d.add("Props", STREET + rng.choice(("RooftopAC", "RooftopDucts")), x, y, 14.0, rng.choice((0.0, 90.0, 180.0, 270.0)), cull=20000.0)
                count += 1
    return count


def billboards(city, d):
    """A dozen big hoardings on the roofs of older houses, looking down the avenues."""
    spots = []
    for h in sorted(city.houses, key=lambda h: rng.random()):
        out, f = h.get("out"), h["foot"]
        if not h.get("front") or not out or h["style"] not in ("brick",) or not 1400.0 <= h["top"] <= 4500.0:
            continue
        wide, deep = (f[2] - f[0], f[3] - f[1]) if out[0] == 0 else (f[3] - f[1], f[2] - f[0])
        if wide < 1450.0 or deep < 1000.0:
            continue
        x, y = (f[0] + f[2]) / 2.0, (f[1] + f[3]) / 2.0
        if out[0]: x = (f[2] if out[0] > 0 else f[0]) - out[0] * 420.0
        else: y = (f[3] if out[1] > 0 else f[1]) - out[1] * 420.0
        if any(math.hypot(x - a, y - b) < 6500.0 for a, b in spots):
            continue
        spots.append((x, y))
        d.add("Props", STREET + "Billboard", x, y, h["top"], math.degrees(math.atan2(out[1], out[0])))
        if len(spots) == 14: break
    return len(spots)


def alleys(d):
    """The narrow lanes behind the shops: old asphalt instead of flagstones, and everything the shops do not want to show along both walls."""
    count = 0
    for x, y0, y1 in LANES:
        n = max(1, round((y1 - y0 + 60.0) / 4000.0))
        for i in range(n):        # the crown of the road piece just clears the paving under it
            size = (y1 - y0 + 60.0) / n
            d.add("Road", GROUND + "Road_4000", x, y0 - 30.0 + i * size, 20.4, 90.0, (size / 4000.0, LANE_HALF * 1.9 / (2.0 * ROAD), 1.0))
        at = y0 + rng.uniform(500.0, 900.0)
        while at < y1 - 300.0:
            d.add("Road", GROUND + "Manhole", x + rng.uniform(-40.0, 40.0), at, 20.0, rng.uniform(0, 360), solid=False, cull=6000.0, shadow=False)
            at += rng.uniform(1300.0, 1900.0)
        d.add("Props", STREET + "SteamStack", x + rng.choice((-1, 1)) * 260.0, rng.uniform(y0 + 1200.0, y1 - 1200.0), 17.0, 0.0, cull=20000.0)
        for side in (-1, 1):
            for _ in range(rng.randrange(1, 3)):      # a delivery van waits close to the wall
                d.parked.append([round(x + side * (LANE_HALF - 190.0), 1), round(rng.uniform(y0 + 900.0, y1 - 900.0) if _ == 0 else rng.uniform(y0 + 700.0, y0 + 900.0), 1), 14.0, 90.0 + (0.0 if side > 0 else 180.0) + rng.uniform(-2.0, 2.0), rng.choice((3, 4, 6)), rng.randrange(len(PAINTS))])
            vans = [p[1] for p in d.parked[-2:] if (p[0] - x) * side > 0]
            at = y0 + 260.0
            while at < y1 - 260.0:
                wall = x + side * (LANE_HALF + 40.0)
                kind = rng.random()
                if not any(abs(at - v) < 520.0 for v in vans):
                    for _ in range(rng.randrange(3, 8) if kind < 0.40 else rng.randrange(1, 4)):
                        name = "GarbageBag_0%d" % rng.randrange(1, 4) if kind < 0.40 else "Dustbin_0%d" % rng.randrange(1, 6) if kind < 0.62 else "WoodenCrate_0%d" % rng.randrange(1, 4) if kind < 0.82 else "Pallet_0%d" % rng.randrange(1, 5)
                        k = rng.uniform(1.0, 1.3)
                        d.add("Props", PROP + name, wall - side * rng.uniform(10.0, 110.0), at + rng.uniform(-110.0, 110.0), 15.0, rng.uniform(0, 360), (k, k, k), False, 7000.0)
                        count += 1
                at += rng.uniform(260.0, 620.0)
    return count


def horizon(city, d):
    """Scenery beyond the last street: rows of towers on the same grid, thinning out with distance, with the avenues left open as canyons."""
    tall = [k for k in city.kit.kinds if k["style"] in ("tower", "office")]
    x0, y0, x1, y1 = AVENUES[0] - EDGE - RING, STREETS[0] - EDGE - RING, AVENUES[-1] + EDGE + RING, STREETS[-1] + EDGE + RING
    step, reach, count, stands = 5600.0, 95000.0, 0, {}
    x = x0 - reach
    while x < x1 + reach:
        y = y0 - reach
        while y < y1 + reach:
            away = max(x0 - x, x - x1, y0 - y, y - y1)
            if away > 1500.0 and min(abs(x - a) for a in AVENUES) > EDGE + 2300.0 and min(abs(y - s) for s in STREETS) > EDGE + 2300.0 and rng.random() < 0.9 - 0.5 * away / reach:
                fits = [t for t in tall if (t["name"] != "SM_Tower_05" or away > 20000.0) and all(math.hypot(x - a, y - b) > 11000.0 for a, b in stands.get(t["name"], ()))] or tall
                k = rng.choices(fits, [t["weight"] * (3.0 if t["style"] == "tower" else 1.0) for t in fits])[0]
                stands.setdefault(k["name"], []).append((x, y))
                size = rng.uniform(0.9, 1.25)
                yaw = rng.choice((0.0, 90.0, 180.0, 270.0))
                d.add("Horizon", k["path"], x + rng.uniform(-400, 400), y + rng.uniform(-400, 400), -20.0, yaw, (size, size, size * rng.uniform(0.85, 1.3)), False)
                count += 1
            y += step
        x += step
    return count


def draw(city, path):
    from PIL import Image, ImageDraw
    S = 40.0
    x0, y0, x1, y1 = AVENUES[0] - EDGE - RING - 500, STREETS[0] - EDGE - RING - 500, AVENUES[-1] + EDGE + RING + 500, STREETS[-1] + EDGE + RING + 500
    im = Image.new("RGB", (int((x1 - x0) / S), int((y1 - y0) / S)), (24, 26, 30))
    d = ImageDraw.Draw(im)
    box = lambda r: ((r[0] - x0) / S, (r[1] - y0) / S, (r[2] - x0) / S, (r[3] - y0) / S)
    for a in AVENUES: d.rectangle(box((a - ROAD, y0, a + ROAD, y1)), fill=(70, 72, 78))
    for s in STREETS: d.rectangle(box((x0, s - ROAD, x1, s + ROAD)), fill=(70, 72, 78))
    for l in LANES: d.rectangle(box((l[0] - LANE_HALF, l[1], l[0] + LANE_HALF, l[2])), fill=(60, 60, 66))
    for c in city.core: d.rectangle(box(c), fill=(90, 90, 40))
    tone = dict(tower=(70, 150, 255), office=(110, 200, 190), brick=(200, 110, 80), mid=(210, 180, 110))
    for h in city.houses:
        k = 0.45 + 0.55 * min(1.0, h["top"] / 20000.0)
        d.rectangle(box(h["foot"]), fill=tuple(int(v * k) for v in tone[h["style"]]), outline=(10, 10, 12))
    im.save(path)
    return im.size


if __name__ == "__main__":
    city = build()
    count = {}
    for h in city.houses:
        count[h["style"]] = count.get(h["style"], 0) + 1
    front = [h for h in city.houses if h.get("front") and h["out"][0] and min(abs((h["foot"][0] if h["out"][0] < 0 else h["foot"][2]) - a) for a in AVENUES) < EDGE + 50.0]
    long = lambda h: h["foot"][3] - h["foot"][1]
    own = sum(long(h) * (1.0 if h["shop"] or h["shops"] else 1.0 - 2.0 * sum(TOWER_SHOPS[h["mesh"].rsplit("/", 1)[1]]) / long(h) if h["mesh"].rsplit("/", 1)[1] in TOWER_SHOPS else 0.0) for h in front)
    print("avenue fronts with shops: %.0f %%" % (100.0 * own / sum(long(h) for h in front)))
    print(len(city.houses), "houses", count, len(set(h["mesh"] for h in city.houses)), "models, open fronts:", sorted((g[3] - g[2] for g in city.open_fronts()), reverse=True)[:12], "cm; picture", draw(city, os.path.join(PLAN, "plan.png")))
    d = streets(city)
    rows = shops(city, d)
    green = yards(city, d) + alleys(d)
    print(billboards(city, d), "billboards")
    far = horizon(city, d)
    for h in city.houses:
        d.add("Houses", h["mesh"], h["p"][0], h["p"][1], h["p"][2], h["yaw"], h["scale"])
    print(rows, "shops,", green, "things in back yards,", far, "towers on the horizon,", len(d.lamps), "lamps,", len(d.parked), "parked cars,", sum(len(v) for v in d.sets.values()), "placements in", len(d.sets), "sets")
    with open(os.path.join(PLAN, "plan.json"), "w") as f:
        json.dump(dict(avenues=AVENUES, streets=STREETS, road=ROAD, walk=WALK, lanes=LANES, lane_half=LANE_HALF, core=CORE, ring=RING, houses=city.houses,
                       core_solid=city.core, trees=[t[0] for t in TREE_KINDS], sets=d.sets, rails=RAILS, lines=LINES, gaps=city.open_fronts(), lamps=d.lamps, parked=d.parked, paints=PAINTS), f)
