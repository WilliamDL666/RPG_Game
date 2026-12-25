"""The sounds of the cars, synthesised: python Scripts/make_car_audio.py [name ...] draws the wavs into SourceArt/Audio/Cars (seconds),
then run it in the editor (UnrealEditor-Cmd ... -run=pythonscript) to import them into /Game/Audio.

They lie in a folder of their own because make_audio.py imports every wav beside it and would switch the looping of ours off again.
Loops are built on a circular buffer (whole cycles, circular filters), so they have no seam. Clips that the game pitches up hold little above
10 kHz: the engine resamples with straight lines between samples, and whatever passes half its rate comes back as hiss.
No tone stands alone: every line is spread by phase noise, otherwise a whine that plays for minutes hurts."""
import os
import sys

DIR = "E:/RPG/SourceArt/Audio/Cars"
LOOPS = ("Car_EngineEV", "Car_EngineDiesel", "Car_Tyres", "Car_Skid", "Car_Wind", "Car_Scrape", "Car_HornHold", "Car_HornBigHold")
try:
    import unreal
except ImportError:
    unreal = None


def render(only):
    import wave
    import numpy as np
    SR, TAU = 48000, 2 * np.pi
    rng = np.random.default_rng(1)
    secs = lambda s: int(round(s * SR))
    clock = lambda n: np.arange(n) / SR
    freqs = lambda n: np.fft.rfftfreq(n, 1 / SR)
    db = lambda v: 10 ** (np.asarray(v, float) / 20)

    def ear(x):
        """A-weighted."""
        f = freqs(len(x)) ** 2
        w = 1.2589 * 12194 ** 2 * f * f / ((f + 20.6 ** 2) * np.sqrt((f + 107.7 ** 2) * (f + 737.9 ** 2)) * (f + 12194 ** 2))
        return np.fft.irfft(np.fft.rfft(x) * w, len(x))

    def save(name, x, level, peak, drive=1.0):
        """level: loudness in dB(A) of the whole loop, or of the loudest 0.1 s of a single sound. peak: never above. drive: how hard the tops are rounded."""
        loop = name in LOOPS
        x = np.tanh(x / np.abs(x).max() * drive) / drive
        if loop:  # begins at a quiet upward zero crossing: no knock when the game starts it
            x = x - x.mean()
            slow = np.convolve(np.r_[x[-240:], x, x[:239]] ** 2, np.ones(480), "valid")[:len(x)]
            x = np.roll(x, -np.where((np.roll(x, 1) < 0) & (x >= 0), slow, np.inf).argmin())
        else:
            x = curve(np.r_[x, np.zeros(SR)], (5, -60), (20, -12), (32, 0), (20000, 0), (23000, -30))[:len(x)]
        a = ear(x) ** 2
        if not loop:
            fade = secs(0.03)
            x[:24] *= np.linspace(0, 1, 24)
            x[-fade:] *= np.cos(np.linspace(0, np.pi / 2, fade)) ** 2
            a = np.convolve(a, np.ones(secs(0.1)) / secs(0.1), "same").max()
        x = x * min(peak / np.abs(x).max(), db(level) / np.sqrt(np.mean(a)))
        with wave.open("%s/%s.wav" % (DIR, name), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((x * 32767).round().astype("<i2").tobytes())
        print("%-18s %.2f s  peak %.2f  %.1f dB(A)" % (name, len(x) / SR, np.abs(x).max(), 20 * np.log10(ear(x).std())))

    def gain(n, points):
        f = np.maximum(freqs(n), 1)
        return db(np.interp(np.log2(f), np.log2([p[0] for p in points]), [p[1] for p in points]))

    def curve(x, *points):
        """Filters with a drawn curve of (Hz, dB)."""
        return np.fft.irfft(np.fft.rfft(x) * gain(len(x), points), len(x))

    def noise(n, *points):
        """Circular noise with a drawn spectrum, effective value 1."""
        y = curve(rng.standard_normal(n), (1, -90), *points) if points[0][0] > 2 else curve(rng.standard_normal(n), *points)
        return y / y.std()

    def sway(n, low, high):
        """Slow circular random movement between two rates, effective value 1."""
        f = freqs(n)
        y = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * ((f >= low) & (f <= high)), n)
        return y / y.std()

    def line(n, f, slow=0.0, fast=0.0, rate=40):
        """Phase of a tone that fits a whole number of times; slow: wandering of the pitch (share), fast: phase noise in radians, which spreads the line."""
        k = round(f * n / SR)
        ph = TAU * k * np.arange(n) / n + rng.uniform(0, TAU)
        if slow:
            v = sway(n, 0.2, 3)
            ph += np.cumsum(v - v.mean()) * TAU * f / SR * slow
        return ph + (fast * sway(n, 3, rate) if fast else 0)

    def body(x, *modes):
        """Rings the modes (Hz, Q, gain in dB) of a body."""
        f = freqs(len(x))
        h = np.zeros(len(f), complex)
        for f0, q, g in modes:
            h += db(g) * (1j * f * f0 / q) / (f0 * f0 - f * f + 1j * f * f0 / q)
        return np.fft.irfft(np.fft.rfft(x) * h, len(x))

    def put(buf, at, x, amount=1.0):
        """Adds x at a sample; on a loop the tail wraps round to the start (never use on single sounds with less room than x)."""
        i = (int(at) + np.arange(len(x))) % len(buf)
        np.add.at(buf, i, x * amount)

    def ringing(n, f, decay):
        """A struck piece: f and decay (seconds to 1/e) of each mode, random phases, unit sum."""
        t = clock(n)
        y = np.zeros(n)
        for a, d in zip(np.atleast_1d(f), np.atleast_1d(decay)):
            y += np.sin(TAU * a * t + rng.uniform(0, TAU)) * np.exp(-t / d) * rng.uniform(0.5, 1)
        return y * np.minimum(1, t / 0.0004) / np.sqrt(max(1, np.size(f)))

    def street(x, wet):
        """Three walls and a short tail: a sound outdoors between houses."""
        y = x.copy()
        dull = curve(x, (100, -6), (400, 0), (2500, -4), (8000, -22))
        for ms, g in ((31, 0.5), (57, 0.34), (96, 0.25)):
            d = secs(ms / 1000)
            y[d:] += dull[:-d] * g * wet
        t = clock(len(x))
        tail = rng.standard_normal(len(x)) * np.exp(-t / 0.13) * np.minimum(1, t / 0.03)
        spec = np.fft.rfft(np.r_[tail, np.zeros(len(x))]) * np.fft.rfft(np.r_[dull, np.zeros(len(x))])
        tail = np.fft.irfft(spec)[:len(x)]
        return y + tail / max(1e-9, np.abs(tail).max()) * np.abs(x).max() * 0.22 * wet

    unit = lambda x: x / np.abs(x).max()

    # ---------------------------------------------------------------- loops

    def engine_ev():
        # Pitch 1 = 3600 turns a minute of the motor, about 50 km/h: 60 Hz. First gear pair 21 teeth, second one order 7.67, motor orders 24 and 48.
        n = secs(8)
        spin = np.cumsum(sway(n, 0.25, 2.5)) * TAU * 60 / SR * 0.0022  # all orders breathe together with the load
        def order(o, level, fast, rate=40, tremble=0.22):
            ph = line(n, 60 * o, 0, fast, rate) + o * spin
            return db(level) * np.sin(ph) * (1 + tremble * sway(n, 0.4, 5) + tremble * 0.8 * sway(n, 14, 62))
        # Hum: shaft and cabin, a dark chord under the whine rather than one note.
        y = order(1, -13, 0.5, 9) + order(23 / 12, -9, 0.7, 12) + order(2, -11.5, 0.7, 12) + order(3, -14, 0.9, 16) + order(23 / 6, -14, 0.9, 18) + order(5.75, -18, 1.0, 20)
        # Second gear pair and its overtones.
        for k, g in ((1, -12), (2, -14.5), (3, -22), (4, -27)):
            y += order(23 / 3 * k, g, 1.0 + 0.2 * k, 26 + 6 * k)
        # First gear pair; side lines one turn of the wheels away come from a gear that is never quite round.
        for o, g in ((21, -15), (20, -23), (22, -22.5), (20 + 2 / 3, -22), (21 + 1 / 3, -22), (42, -22), (41, -29), (43, -28), (63, -34)):
            y += order(o, g, 1.45, 60)
        # Magnetic forces of the motor, softer, then the switching of the inverter: a scattered cluster, not a whistle.
        for o, g in ((24, -20), (48, -25), (47, -33), (49, -32), (72, -37)):
            y += order(o, g, 1.5, 75)
        for o, g in ((84, -36), (80, -39), (88, -38), (92, -43), (76, -44)):
            y += order(o, g, 1.7, 190, 0.3)
        air = noise(n, (25, -30), (45, -8), (85, 0), (180, -4), (420, -11), (1000, -18), (2400, -25), (5200, -35), (9000, -50), (14000, -75))
        y += 0.27 * air * (1 + 0.12 * sway(n, 0.4, 6))
        y += 0.05 * noise(n, (300, -40), (900, -8), (1500, 0), (3300, -4), (6000, -16), (9500, -40)) * (1 + 0.3 * np.sin(line(n, 60, 0, 0.8)) + 0.2 * np.sin(line(n, 20, 0, 0.6)))
        save("Car_EngineEV", y, -21.5, 0.62, 1.3)

    def engine_diesel():
        # Six cylinders at 1200 turns a minute for pitch 1: 60 bangs a second, one round of all cylinders ten times a second.
        n = secs(8)
        fires = 480
        push = 1 + 0.17 * np.array([0.3, -0.9, 0.7, -0.2, 1.1, -1.0])  # no two cylinders are alike
        late = np.array([0.0, 0.5, -0.4, 0.2, -0.6, 0.3]) * 0.00045
        t = clock(secs(0.03))
        slam, knock, tick, clatter = (np.zeros(n) for _ in range(4))
        for i in range(fires):
            c = i % 6
            at = (i / 60 + late[c] + rng.normal(0, 0.00012)) * SR
            g = push[c] * (1 + 0.07 * rng.standard_normal())
            put(slam, at, np.exp(-t / 0.0022) - 0.35 * np.exp(-t / 0.0065), g)
            m = secs(0.012)
            put(knock, at + 30, rng.standard_normal(m) * np.exp(-clock(m) / 0.0021), g * rng.uniform(0.65, 1.3))
            m = secs(0.004)
            put(tick, at - secs(0.0024), rng.standard_normal(m) * np.exp(-clock(m) / 0.0006), rng.uniform(0.5, 1.2))
            put(tick, at + secs(0.0061), rng.standard_normal(m) * np.exp(-clock(m) / 0.0006), rng.uniform(0.2, 0.8))
            for _ in range(2):
                put(clatter, at + rng.uniform(0, SR / 60), rng.standard_normal(m) * np.exp(-clock(m) / 0.001), rng.uniform(0, 1) ** 2)
        y = 1.0 * (lambda v: v / v.std())(body(slam, (62, 1.6, -5), (104, 3, 0), (158, 4, -1), (232, 5, -5), (345, 5, -8), (520, 5, -12), (790, 5, -18)))
        rough = body(knock, (900, 4, -4), (1240, 6, 0), (1680, 6, -1), (2320, 7, -4), (3150, 7, -9), (4300, 6, -16))
        y += 0.36 * rough / rough.std()
        y += 0.05 * (lambda v: v / v.std())(body(tick, (3600, 3, 0), (5200, 4, -3)))
        y += 0.07 * (lambda v: v / v.std())(body(clatter, (1450, 5, 0), (2700, 6, -2), (640, 4, -4)))
        beat = 0.5 + 0.5 * np.cos(TAU * 60 * clock(n))
        y += 0.17 * noise(n, (90, -20), (220, 0), (700, -4), (1600, -12), (4500, -30), (9000, -55)) * (0.55 + 0.6 * beat ** 2)
        y += 0.20 * noise(n, (18, -30), (30, 0), (70, -2), (130, -16), (400, -40))
        for f, g in ((2900, 0.018), (2960, 0.014), (3500, 0.010)):  # the turbocharger, all breath
            y += g * np.sin(line(n, f, 0.004, 2.2, 160))
        y += 0.030 * noise(n, (1500, -40), (2600, -5), (3300, 0), (4300, -8), (7000, -40))
        save("Car_EngineDiesel", curve(y, (20, -20), (34, -3), (50, 0), (5000, 0), (9000, -14), (14000, -50)), -21.0, 0.7, 1.7)

    def tyres():
        # Broad roar with the hump of tyres near 800 Hz and the one of the air inside them near 220 Hz. Each band breathes by itself: rough and smooth asphalt.
        n = secs(8)
        shape = ((30, -24), (55, -7), (90, -3), (150, -4), (200, -1), (230, 0), (270, -4), (420, -6), (640, -3.5), (820, -3), (1050, -6), (1700, -15), (3000, -25), (5500, -37), (9000, -52), (14000, -80))
        y = np.zeros(n)
        edges = (25, 110, 190, 320, 560, 900, 1400, 2400, 12000)
        for a, b in zip(edges, edges[1:]):
            part = curve(rng.standard_normal(n), *shape)
            f = freqs(n)
            part = np.fft.irfft(np.fft.rfft(part) * np.sqrt(np.clip(np.log2(f / a + 1e-9) * 2.5 + 0.5, 0, 1) * np.clip(np.log2(b / np.maximum(f, 1e-9)) * 2.5 + 0.5, 0, 1)), n)
            y += part * np.maximum(0.2, 1 + 0.13 * sway(n, 0.4, 3) + 0.17 * sway(n, 6, 32))
        y /= y.std()
        # Tread blocks slapping the ground: uneven spacing, so a rasp and no note.
        slap, at, m = np.zeros(n), 30.0, secs(0.003)
        while at < n - 30:
            put(slap, at, np.exp(-clock(m) / 0.0004), rng.lognormal(0, 0.45))
            at += SR / 640 * rng.uniform(0.62, 1.38)
        slap = body(slap - slap.mean(), (560, 2, -2), (860, 2.2, 0), (1250, 2.5, -5), (2100, 3, -13))
        y += 0.26 * slap / slap.std() * (1 + 0.2 * sway(n, 5, 30))
        save("Car_Tyres", curve(y, (25, -20), (50, 0), (6000, 0), (12000, -20), (16000, -50)), -21.5, 0.62, 1.3)

    def skid():
        # Rubber that sticks and lets go. Three voices, each a rough saw whose pitch slides and whose every period differs, over the scrubbing of the tread.
        n = secs(7)
        y = np.zeros(n)
        for f, g in ((612, 1.0), (745, 0.8), (918, 0.42)):
            ph = line(n, f, 0.028, 0)
            ph += np.cumsum(sway(n, 25, 210)) * TAU * f / SR * 0.020 + np.cumsum(sway(n, 3, 25)) * TAU * f / SR * 0.012
            v = np.zeros(n)
            for h in range(1, 10):
                v += np.sin(h * ph + 0.35 * h * h) * h ** -0.85
            grip = np.clip(0.8 + 0.35 * sway(n, 0.5, 4) + 0.32 * sway(n, 28, 95), 0.05, 2.2)  # the grip flutters: harsh, not sung
            y += g * v / v.std() * grip
        y = body(y, (680, 1.6, 0), (1420, 2.5, -1.5), (2250, 3, -6), (3300, 3, -13)) + 0.07 * y
        y /= y.std()
        scrub = noise(n, (90, -24), (190, -7), (380, -3), (700, 0), (1300, -3), (2600, -11), (5000, -24), (8500, -45), (13000, -75))
        y += 0.42 * scrub * np.maximum(0.25, 1 + 0.25 * sway(n, 20, 80) + 0.12 * sway(n, 0.6, 5))
        y += 0.24 * noise(n, (50, -30), (95, 0), (170, 0), (280, -12), (600, -40)) * np.maximum(0.2, 1 + 0.4 * sway(n, 8, 30))
        save("Car_Skid", curve(y, (40, -20), (80, 0), (5000, 0), (10000, -22), (15000, -60)), -15.5, 0.72, 1.7)

    def wind():
        # Sloping rush whose bands are buffeted one by one; the low ones slowly, the high ones quickly.
        n = secs(10)
        shape = ((22, -22), (45, -4), (80, 0), (160, -3), (400, -9), (900, -14), (2000, -22), (4000, -31), (8000, -45), (14000, -70))
        f = freqs(n)
        y = np.zeros(n)
        lows = 40 * 2 ** (np.arange(18) / 2)
        for a in lows:
            part = np.fft.rfft(curve(rng.standard_normal(n), *shape))
            u = np.log2(np.maximum(f, 1e-6) / a) * 2
            u = np.where((a == lows[0]) & (u < 0), 0, u)
            part = np.fft.irfft(part * np.sqrt(np.clip(1 - np.abs(u), 0, 1)), n)
            y += part * np.maximum(0.15, 1 + 0.20 * sway(n, 0.25, 1.6) + 0.16 * sway(n, 1.6, 4 + a / 140))
        y /= y.std()
        seal = noise(n, (900, -40), (1900, -4), (2700, 0), (3900, -6), (7000, -36))  # a door seal, breath and no whistle
        y += 0.045 * seal * np.maximum(0, 1 + 0.45 * sway(n, 0.4, 3) + 0.25 * sway(n, 5, 18))
        save("Car_Wind", y * (1 + 0.05 * sway(n, 0.2, 0.9)), -23.5, 0.62, 1.3)

    def scrape():
        # Sheet metal dragged along a wall: grains of every size strike a damped panel, which chatters.
        n = secs(6)
        grit = np.zeros(n)
        at = 60.0
        m = secs(0.0025)
        while at < n - 20:
            put(grit, at, rng.standard_normal(m) * np.exp(-clock(m) / 0.00035), rng.lognormal(0, 0.55))
            at += rng.exponential(SR / 1500)
        chatter = np.clip(0.85 + 0.3 * sway(n, 18, 70) + 0.2 * sway(n, 2, 9), 0.35, 2)
        rub = noise(n, (120, -20), (400, -4), (1200, 0), (3000, -4), (6500, -16), (11000, -45))
        source = (0.75 * grit / grit.std() + 0.55 * rub) * chatter
        y = np.zeros(n)
        # Two panels take turns, so the timbre moves.
        turn = 0.5 + 0.5 * np.clip(0.8 * sway(n, 0.4, 2.2), -1, 1)
        for k, base in enumerate((1.0, 1.17)):
            modes = [(f * base * rng.uniform(0.96, 1.04), rng.uniform(13, 30), g) for f, g in
                     ((212, -7), (340, -4), (505, -3), (730, -1), (1010, 0), (1390, 0), (1840, -1.5), (2430, -3), (3150, -6), (4050, -10), (5200, -15))]
            y += body(source, *modes) * (turn if k else 1 - turn)
        y = y / y.std() + 0.22 * source / source.std()
        y += 0.36 * noise(n, (40, -20), (70, 0), (150, -1), (320, -14), (700, -40)) * np.maximum(0.2, chatter)
        save("Car_Scrape", curve(y, (40, -14), (70, 0), (5500, 0), (10500, -20), (15000, -60)), -17.5, 0.72, 1.7)

    # ---------------------------------------------------------------- horns

    def buzz(n, notes, top, formants, jitter, bend=None, share=1.0):
        """Reeds or membranes: narrow pulses, so many overtones, coloured by the bell of the horn. bend: pitch over time."""
        y = np.zeros(n)
        for f, g in notes:
            if bend is None:
                ph = line(n, f, 0, jitter, 30)
            else:
                ph = TAU * np.cumsum(f * bend) / SR + jitter * sway(n, 3, 30)
            for h in range(1, int(top / f) + 1):
                y += g * np.sin(h * ph + 0.12 * h * h) * h ** -0.55 / (1 + (h * f / top * 1.5) ** 6)
        return body(y, *formants) + 0.25 * share * y / 4

    CAR = dict(notes=((416, 1.0), (500, 0.92)), top=6000, formants=((470, 1.2, 0), (1050, 2.5, -3), (2250, 3, 0), (3200, 4, -4)), jitter=0.03)
    BIG = dict(notes=((208, 1.0), (257, 0.95), (311, 0.85)), top=4200, formants=((260, 1.0, 2), (620, 2, 0), (1150, 2.5, 0), (1900, 3, -4), (2800, 4, -11)), jitter=0.05)

    def horn():
        n = secs(0.95)
        t = clock(n)
        hold = 0.60
        bend = 1 - 0.035 * np.exp(-t / 0.010) - 0.02 * np.clip((t - hold) / 0.1, 0, 1)
        y = buzz(n, bend=bend, **CAR)
        gate = np.minimum(1, t / 0.007) * (1 - 0.12 * np.exp(-t / 0.05)) * np.where(t < hold, 1, np.exp(-(t - hold) / 0.017))
        save("Car_Horn", street(y * gate, 0.42), -15.5, 0.7, 1.4)

    def horn_big():
        n = secs(1.6)
        t = clock(n)
        hold = 1.05
        bend = 1 - 0.075 * np.exp(-t / 0.032) - 0.05 * np.clip((t - hold) / 0.16, 0, 1)
        y = buzz(n, bend=bend, **BIG)
        y += y.std() * 0.16 * noise(n, (200, -20), (700, 0), (2500, -3), (6000, -18), (12000, -50)) * (1 + 2.0 * np.exp(-t / 0.03))
        gate = np.minimum(1, t / 0.030) ** 1.5 * np.where(t < hold, 1, np.exp(-(t - hold) / 0.038))
        save("Car_HornBig", street(y * gate, 0.5), -15.0, 0.78, 1.4)

    def horn_hold():
        save("Car_HornHold", buzz(secs(2), **CAR), -15.5, 0.7, 1.4)
        n = secs(2)
        y = buzz(n, **BIG)
        save("Car_HornBigHold", y + y.std() * 0.16 * noise(n, (200, -20), (700, 0), (2500, -3), (6000, -18), (12000, -50)), -15.0, 0.78, 1.4)

    # ---------------------------------------------------------------- single sounds

    def thump(n, f0, f1, fall, decay):
        """A drop from f0 to f1."""
        t = clock(n)
        return np.sin(TAU * (f1 * t + (f0 - f1) * fall * (1 - np.exp(-t / fall)))) * np.exp(-t / decay) * np.minimum(1, t / 0.0012)

    def burst(n, at, decay, *points, attack=0.0006):
        t = clock(n) - at
        return noise(n, *points) * np.where(t < 0, 0, np.minimum(1, np.maximum(t, 0) / attack) * np.exp(-np.maximum(t, 0) / decay))

    def late_(x, s):
        """x a little later, same length."""
        d = secs(s)
        return np.r_[np.zeros(d), x[:len(x) - d]] if d else x

    def door():
        # Latch on striker, the leaf falls into its rubber seal, the pawl drops in a moment later.
        n = secs(0.55)
        y = 0.62 * late_(thump(n, 136, 82, 0.022, 0.042), 0.004) + 0.46 * late_(thump(n, 205, 156, 0.02, 0.028), 0.004)
        y += 0.52 * burst(n, 0.003, 0.021, (60, -14), (130, -2), (320, 0), (750, -7), (2000, -22), (5000, -45), attack=0.002)
        y += 0.36 * late_(ringing(n, (243, 328, 447, 624, 850), (0.026, 0.021, 0.016, 0.011, 0.007)), 0.005)
        for at, g in ((0.0, 0.26), (0.0085, 0.14), (0.036, 0.20), (0.0405, 0.09)):
            y += g * late_(ringing(n, (1130, 1720, 2460, 3380, 4600), (0.0045, 0.0036, 0.0028, 0.0020, 0.0012)), at)
            y += 0.5 * g * burst(n, at, 0.0016, (700, -16), (1800, 0), (3600, -3), (7000, -22), (12000, -50))
        save("Car_Door", y, -21.0, 0.72, 1.2)

    def boost():
        # Current rushes in: a push in the chest, the motor climbs a good octave, air is torn along, then it settles.
        n = secs(1.2)
        t = clock(n)
        climb = 1 + 1.35 * (1 - np.exp(-(t / 0.26) ** 1.5))
        gate = np.minimum(1, t / 0.045) ** 0.8 * np.where(t < 0.62, 1, np.exp(-((t - 0.62) / 0.30) ** 2 * 1.6))
        y = 0.85 * thump(n, 98, 47, 0.06, 0.15)
        turn = TAU * np.cumsum(climb) / SR
        for f, g, fast in ((92, 0.40, 0.5), (138.6, 0.30, 0.6), (184.6, 0.24, 0.8), (277, 0.15, 0.9), (415, 0.13, 1.0), (553, 0.11, 1.1), (738, 0.095, 1.1), (1108, 0.065, 1.2), (1662, 0.042, 1.3), (2216, 0.022, 1.5)):
            for detune in (-0.004, 0.0045):
                y += 0.7 * g * np.sin(f * (1 + detune) * turn + fast * sway(n, 4, 70) + rng.uniform(0, TAU)) * gate * (1 + 0.22 * sway(n, 18, 75))
        # Rising air: three bands take over from one another.
        for c, w, pts in ((0.10, 0.16, ((90, -20), (240, 0), (700, -8), (2000, -30))), (0.34, 0.20, ((250, -20), (700, 0), (1700, -8), (5000, -34))), (0.60, 0.26, ((600, -22), (1700, 0), (3600, -8), (9000, -36), (14000, -60)))):
            y += 0.15 * noise(n, *pts) * np.exp(-((t - c) / w) ** 2) * np.minimum(1, t / 0.02)
        # Fine crackle of the discharge.
        for at in rng.uniform(0.0, 0.55, 46) ** 1.0:
            m = secs(0.012)
            put(y, secs(at), ringing(m, rng.uniform(1500, 6200, 3), rng.uniform(0.0008, 0.0025, 3)), 0.085 * rng.uniform(0.2, 1) * (1 - at))
        save("Car_Boost", y, -14.5, 0.8, 1.5)

    def hit_soft():
        # A bumper gives way and springs back: hollow plastic, no metal.
        n = secs(0.6)
        y = 0.66 * thump(n, 150, 70, 0.018, 0.044)
        for at, g in ((0.0, 1.0), (0.021, 0.5), (0.052, 0.33), (0.094, 0.17)):
            f = np.array([172, 251, 338, 467, 612, 845, 1130, 1580]) * rng.uniform(0.95, 1.05, 8)
            y += 0.80 * g * late_(ringing(n, f, 0.035 * (200 / f) ** 0.45), at)
            y += 0.38 * g * burst(n, at, 0.009, (200, -14), (520, 0), (1500, -3), (3200, -11), (7000, -28), (12000, -55))
        grains = np.zeros(n)
        for at in rng.exponential(0.040, 60):  # the skin crackles
            if at < 0.3:
                m = secs(0.006)
                put(grains, secs(0.002 + at), rng.standard_normal(m) * np.exp(-clock(m) / 0.0011), rng.uniform(0.1, 1) * np.exp(-at / 0.09))
        y += 0.55 * unit(body(grains, (760, 3, 0), (1420, 3, -1), (2500, 3, -5), (4100, 3, -12)))
        save("Car_HitSoft", street(y, 0.25), -16.5, 0.86, 1.6)

    def hit_hard():
        # In the order of a real crash: blow, sheet metal folding, plastic breaking, a window bursting, pieces coming down.
        n = secs(1.9)
        t = clock(n)
        y = 1.15 * thump(n, 118, 41, 0.035, 0.125) + 0.6 * late_(thump(n, 165, 84, 0.02, 0.06), 0.012)
        y += 0.60 * burst(n, 0, 0.030, (50, -8), (160, 0), (700, -3), (2200, -7), (5000, -15), (12000, -40))
        # Folding: some seventy cracks, crowded at first; each rings a few of the panel's own tones, high ones die sooner.
        panel = np.sort(np.exp(rng.uniform(np.log(170), np.log(6200), 64)))
        for at in np.r_[0, 0.007, np.sort(rng.exponential(0.085, 70))]:
            if at > 0.62:
                continue
            f = rng.choice(panel, 9, replace=False) * rng.uniform(0.985, 1.015)
            y += 0.42 * np.exp(-at / 0.17) * rng.uniform(0.25, 1) * late_(ringing(n, f, 0.12 * (300 / f) ** 0.6), at)
        fold = np.zeros(n)
        for at in rng.exponential(0.14, 560):
            if at < 0.95:
                m = secs(0.005)
                put(fold, secs(at), rng.standard_normal(m) * np.exp(-clock(m) / 0.0009), rng.lognormal(-0.6, 0.6) * np.exp(-at / 0.30))
        y += 0.75 * unit(body(fold, (420, 2, -2), (900, 2.5, 0), (1650, 3, 0), (2700, 3, -3), (4300, 3, -8)))
        for at, g in ((0.016, 0.42), (0.058, 0.30), (0.125, 0.17)):  # bumper and lamps
            y += g * burst(n, at, 0.005, (350, -14), (1100, 0), (2800, -2), (6000, -10), (12000, -34))
        # Toughened glass: one breath of a thousand crumbs, then single ones on the asphalt.
        glass = 0.26 * burst(n, 0.042, 0.095, (1600, -34), (3400, -5), (5600, 0), (8200, -4), (12500, -20), (18000, -50), attack=0.004)
        for at in 0.05 + rng.exponential(0.30, 700):
            if at < 1.6:
                m = secs(0.09)
                f = np.exp(rng.uniform(np.log(2600), np.log(8800)))
                put(glass, secs(at), ringing(m, (f, f * rng.uniform(1.3, 1.9)), rng.uniform(0.003, 0.016, 2)), 0.17 * rng.lognormal(-0.7, 0.75) * np.exp(-at / 0.8))
        y += glass
        for at, f, g in ((0.44, 520, 0.26), (0.60, 700, 0.17), (0.69, 610, 0.11), (0.96, 830, 0.07)):  # a piece of trim hops away
            y += g * late_(ringing(n, np.array([1, 1.62, 2.7, 4.1]) * f, np.array([0.020, 0.014, 0.008, 0.005])), at)
        save("Car_HitHard", street(y, 0.35), -12.3, 0.91, 1.9)

    jobs = dict(Car_EngineEV=engine_ev, Car_EngineDiesel=engine_diesel, Car_Tyres=tyres, Car_Skid=skid, Car_Wind=wind, Car_Scrape=scrape, Car_Horn=horn, Car_HornBig=horn_big,
                Car_HornHold=horn_hold, Car_Door=door, Car_Boost=boost, Car_HitSoft=hit_soft, Car_HitHard=hit_hard)
    for k, (name, job) in enumerate(jobs.items()):
        rng = np.random.default_rng(100 + k)  # each clip keeps its own dice: drawing one again leaves the others as they are
        if not only or name in only:
            job()


def bring_in():
    eal, tasks = unreal.EditorAssetLibrary, []
    names = [f[:-4] for f in sorted(os.listdir(DIR)) if f.endswith(".wav")]
    for name in names:
        task = unreal.AssetImportTask()
        for k, v in (("filename", "%s/%s.wav" % (DIR, name)), ("destination_path", "/Game/Audio"), ("destination_name", name), ("automated", True), ("replace_existing", True)):
            task.set_editor_property(k, v)
        tasks.append(task)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for name in names:
        wav = unreal.load_asset("/Game/Audio/" + name)
        wav.set_editor_property("looping", name in LOOPS)
        if name in LOOPS:  # uncompressed, half a megabyte each: a codec would soften the first and last block and be heard at every turn
            wav.set_editor_property("sound_asset_compression_type", unreal.SoundAssetCompressionType.PCM)
        eal.save_loaded_asset(wav)
        unreal.log("HeroVerse: sound %s %.2f s, %d channel, looping %s, %s" % (name, wav.get_editor_property("duration"), wav.get_editor_property("num_channels"), wav.get_editor_property("looping"), wav.get_editor_property("sound_asset_compression_type")))


if unreal:
    bring_in()
else:
    os.makedirs(DIR, exist_ok=True)
    render(sys.argv[1:])
