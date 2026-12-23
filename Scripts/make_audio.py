"""The game's own music and ambience, synthesised: python Scripts/make_audio.py draws the wavs into SourceArt/Audio (seconds),
then run it in the editor (UnrealEditor-Cmd ... -run=pythonscript) to import them into /Game/Audio.

Everything that loops is built on a circular buffer, tails wrapping round to the start, so there is no seam.
Music_Calm and Music_Fight share tempo, key and length: the game plays both and fades between them."""
import os

DIR = "E:/RPG/SourceArt/Audio"
LOOPS = ("Music_Calm", "Music_Fight", "Amb_City", "Amb_Rain", "Amb_Wind")
try:
    import unreal
except ImportError:
    unreal = None


def render():
    import wave
    import numpy as np
    SR = 44100
    rng = np.random.default_rng(11)

    def save(name, x, peak=0.85):
        x = np.atleast_2d(x)
        x = np.tanh(x / np.abs(x).max() * 1.15)
        x = x / np.abs(x).max() * peak
        with wave.open("%s/%s.wav" % (DIR, name), "wb") as w:
            w.setnchannels(len(x)); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((x.T * 32767).astype("<i2").tobytes())
        print(name, "%.1f s" % (x.shape[1] / SR))

    def noise(n, low, high, tilt=0.0):
        """Circular band-passed noise."""
        f = np.fft.rfftfreq(n, 1 / SR)
        shape = 1 / (1 + (low / np.maximum(f, 1)) ** 4) / (1 + (f / high) ** 4) * np.maximum(f, 20) ** tilt
        y = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * shape, n)
        return y / y.std()

    def add(buf, at, x, gain=1.0):
        i = (int(at * SR) + np.arange(len(x))) % len(buf)
        np.add.at(buf, i, x * gain)

    def room(x, seconds, wet):
        n = len(x)
        t = np.arange(n) / SR
        ir = rng.standard_normal(n) * np.exp(-6.9 * t / seconds) * np.minimum(1, t / 0.012)
        spec = np.fft.rfft(ir) / (1 + (np.fft.rfftfreq(n, 1 / SR) / 5200) ** 2)
        y = np.fft.irfft(np.fft.rfft(x) * spec, n)
        return x + y / max(1e-9, y.std()) * x.std() * wet

    def lowpass(x, cut):
        return np.fft.irfft(np.fft.rfft(x) / (1 + (np.fft.rfftfreq(len(x), 1 / SR) / cut) ** 3), len(x))

    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    def saw(freq, secs, cut, detune=0.006, voices=5):
        t = np.arange(int(secs * SR)) / SR
        y = np.zeros(len(t))
        for v in range(voices):
            f = freq * (1 + detune * (v - (voices - 1) / 2) / voices * 2)
            ph = rng.random() * 6.28
            for h in range(1, int(min(28, cut * 2.5 / f)) + 1):
                y += np.sin(6.2832 * f * h * t + ph * h) / h / (1 + (f * h / cut) ** 2)
        return y / voices

    def env(n, a, r):
        t = np.arange(n) / SR
        T = n / SR
        return np.minimum(1, t / a) * np.minimum(1, np.maximum(0, (T - t) / r))

    BPM, BARS = 104, 16
    beat = 60 / BPM
    N = int(BARS * 4 * beat * SR)
    bar = 4 * beat
    # D minor: Dm, Bb, F, C, then Gm, Bb, A sus, A
    CH = [(38, (62, 65, 69)), (34, (58, 62, 65)), (41, (60, 65, 69)), (36, (60, 64, 67)), (43, (58, 62, 67)), (34, (58, 62, 65)), (33, (57, 62, 64)), (33, (57, 61, 64))]

    calm = [np.zeros(N), np.zeros(N)]
    for k in range(8):
        root, notes = CH[k]
        for j, m in enumerate(notes + (notes[0] + 12,)):
            y = saw(hz(m), 2 * bar + 1.6, 900, 0.009)
            y *= env(len(y), 1.4, 1.6)
            for c in (0, 1):
                add(calm[c], k * 2 * bar, y, 0.20 * (1.2 if (j + c) % 2 else 0.8))
        sub = np.sin(6.2832 * hz(root) * np.arange(int((2 * bar + 0.5) * SR)) / SR)
        for c in (0, 1):
            add(calm[c], k * 2 * bar, sub * env(len(sub), 0.4, 0.5), 0.35)
        # A glassy arpeggio, panned about.
        arp = [notes[0] + 12, notes[1] + 12, notes[2] + 12, notes[1] + 12, notes[0] + 24, notes[2] + 12, notes[1] + 12, notes[2] + 12]
        for s in range(16):
            t = np.arange(int(1.4 * SR)) / SR
            f = hz(arp[s % 8])
            y = (np.sin(6.2832 * f * t + 1.6 * np.exp(-t * 7) * np.sin(6.2832 * f * 2 * t))) * np.exp(-t * 4.2) * np.minimum(1, t / 0.004)
            pan = 0.5 + 0.38 * np.sin(s * 1.9 + k)
            for c, g in ((0, 1 - pan), (1, pan)):
                add(calm[c], k * 2 * bar + s * beat / 2 * 1.0, y, 0.17 * g)
                add(calm[c], k * 2 * bar + s * beat / 2 + beat * 0.75, y, 0.07 * (1 - g))
    # A slow lead over the second half.
    for at, m, L in ((8, 74, 3), (11, 72, 1), (12, 70, 4), (16, 69, 3), (19, 72, 1), (20, 67, 4), (24, 70, 2), (26, 69, 2), (28, 69, 4)):
        t = np.arange(int((L * beat + 0.7) * SR)) / SR
        f = hz(m) * (1 + 0.004 * np.sin(6.2832 * 5.1 * t) * np.minimum(1, t))
        y = np.sin(6.2832 * np.cumsum(f) / SR) + 0.25 * np.sin(6.2832 * 2 * np.cumsum(f) / SR)
        for c in (0, 1):
            add(calm[c], 8 * bar + at * beat, y * env(len(y), 0.12, 0.6), 0.15)
    save("Music_Calm", np.array([room(x, 3.2, 0.42) for x in calm]))

    fight = [np.zeros(N), np.zeros(N)]
    t = np.arange(int(0.42 * SR)) / SR
    kick = np.sin(6.2832 * (47 * t + 95 / 26 * (1 - np.exp(-26 * t)))) * np.exp(-t * 8.5) + 0.25 * rng.standard_normal(len(t)) * np.exp(-t * 260)
    snare = noise(len(t), 900, 7600) * np.exp(-t * 15) * 0.55 + np.sin(6.2832 * 186 * t) * np.exp(-t * 22) * 0.8
    hat = noise(len(t), 7600, 15000) * np.exp(-t * 62) * 0.5
    tom = lambda f: np.sin(6.2832 * (f * t + f * 0.6 / 14 * (1 - np.exp(-14 * t)))) * np.exp(-t * 7)
    dry = np.zeros(N)
    for b in range(BARS):
        for s in (0, 3, 6, 10):
            add(dry, b * bar + s * beat / 4, kick, 1.0)
        for s in (4, 12):
            add(dry, b * bar + s * beat / 4, snare, 0.75)
        for s in range(16):
            add(dry, b * bar + s * beat / 4, hat, 0.20 if s % 4 == 2 else 0.09)
        if b % 4 == 3:
            for i, s in enumerate((12, 13, 14, 15)):
                add(dry, b * bar + s * beat / 4, tom(128 - i * 17), 0.7)
        root, notes = CH[(b // 2) % 8]
        # Driving bass in sixteenths, brass stabs across the bar.
        for s in range(16):
            y = saw(hz(root + (12 if s % 8 == 6 else 0)), beat / 4 * 0.95, 620, 0.004, 3)
            y *= np.exp(-np.arange(len(y)) / SR * 9) * env(len(y), 0.003, 0.02)
            for c in (0, 1):
                add(fight[c], b * bar + s * beat / 4, y, 0.62 if s % 4 else 0.8)
        for s, L in ((0, 0.75), (3, 0.6), (6, 1.6), (12, 0.8)):
            for j, m in enumerate(notes):
                y = saw(hz(m), L * beat + 0.12, 2300, 0.011)
                y *= np.exp(-np.arange(len(y)) / SR * 2.0) * env(len(y), 0.012, 0.12)
                for c in (0, 1):
                    add(fight[c], b * bar + s * beat / 4, y, 0.24 * (1.25 if (j + c) % 2 else 0.8))
    fight = [room(x, 1.5, 0.25) + room(dry, 0.7, 0.16) * 1.0 for x in fight]
    save("Music_Fight", np.array(fight))

    # City: a bed of far traffic, cars going by, a distant horn, a hint of a siren.
    n = 26 * SR
    T = np.arange(n) / SR
    city = [noise(n, 40, 210, -0.3) * 0.5 + noise(n, 250, 1300, -0.3) * 0.10 * (1 + 0.4 * np.sin(6.2832 * T / 13 + c)) for c in (0, 1)]
    for at, L, pan in ((1.0, 6, 0.2), (6.5, 5, 0.8), (11, 7, 0.4), (16.5, 5, 0.75), (21, 6, 0.15)):
        m = int(L * SR)
        u = np.linspace(0, 1, m)
        y = noise(m, 160, 1900, -0.35) * np.sin(np.pi * u) ** 3
        for c in (0, 1):
            p = pan * (1 - u) + (1 - pan) * u
            add(city[c], at, y * (p if c else 1 - p), 0.55)
    for at, f, L in ((4.2, 370, 0.35), (4.7, 370, 0.7), (18.3, 311, 0.9)):
        t = np.arange(int(L * SR)) / SR
        y = lowpass(np.sign(np.sin(6.2832 * f * t)) + np.sign(np.sin(6.2832 * f * 1.26 * t)), 900) * env(len(t), 0.03, 0.1)
        for c in (0, 1):
            add(city[c], at, y, 0.05 + 0.03 * c)
    save("Amb_City", np.array([room(x, 2.6, 0.3) for x in city]), 0.6)

    rain = []
    for c in (0, 1):
        y = noise(n, 900, 9000, -0.2) * 0.4 + noise(n, 120, 700, -0.2) * 0.16
        for _ in range(1500):  # single drops
            m = int(rng.uniform(0.004, 0.02) * SR)
            t = np.arange(m) / SR
            add(y, rng.uniform(0, 26), np.sin(6.2832 * rng.uniform(900, 4200) * t) * np.exp(-t * 260), rng.uniform(0.2, 1.4))
        rain.append(y)
    save("Amb_Rain", np.array(rain), 0.55)
    save("Amb_Wind", np.array([noise(n, 90, 620, -0.5) * (0.6 + 0.4 * np.sin(6.2832 * T / 6.5 + c)) for c in (0, 1)]), 0.6)

    # Armoured footsteps, a landing, menu clicks.
    for k in range(4):
        t = np.arange(int(0.26 * SR)) / SR
        f = 88 + 9 * k
        y = np.sin(6.2832 * f * t * (1 - t)) * np.exp(-t * 34) + 0.42 * noise(len(t), 1100 + 160 * k, 5200) * np.exp(-t * 70)
        y += 0.16 * np.sin(6.2832 * (1650 + 210 * k) * t) * np.exp(-t * 55)
        d = int(0.045 * SR)
        y[d:] += 0.35 * noise(len(t) - d, 1800, 6500) * np.exp(-t[:-d] * 90)
        save("Step_%d" % (k + 1), y, 0.7)
    t = np.arange(int(0.9 * SR)) / SR
    save("Land", np.sin(6.2832 * (38 * t + 70 / 15 * (1 - np.exp(-15 * t)))) * np.exp(-t * 6) + 0.5 * noise(len(t), 200, 3200, -0.2) * np.exp(-t * 11), 0.9)
    t = np.arange(int(0.12 * SR)) / SR
    save("UI_Move", np.sin(6.2832 * 1250 * t) * np.exp(-t * 60), 0.35)
    save("UI_Pick", (np.sin(6.2832 * 880 * t) + np.sin(6.2832 * 1320 * t)) * np.exp(-t * 34), 0.4)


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
        eal.save_loaded_asset(wav)
        unreal.log("HeroVerse: sound %s %.1f s" % (name, wav.get_editor_property("duration")))


if unreal:
    bring_in()
else:
    os.makedirs(DIR, exist_ok=True)
    render()
