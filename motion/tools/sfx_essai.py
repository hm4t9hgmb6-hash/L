"""Son de l'essai « la boulangère » : 6,5 s de musique + bruitages synthétisés, mixés et masterisés.

    python3 -I sfx_essai.py events.json morceau.mp3 sortie.wav [--stems DOSSIER]

Mêmes principes que sfx.py, dont il reprend les briques (oscillateurs, enveloppes, cloches) :
- chaque son est synthétisé (aucun échantillon externe) et sa CRÊTE MESURÉE tombe sur l'instant
  de l'événement (lu depuis soundEvents() de la page) ;
- les sons mélodiques restent sur les notes du morceau (fa♯, sol♯, si, do♯) ;
- master à −14 LUFS intégrés, crête vraie ≤ −1 dBTP (mesures ffmpeg ebur128).
Différences : le clip ne boucle pas. La musique part sur un premier temps (mesure 22 du morceau,
43,9952 s) pour que son changement de phrase (mesure 24) tombe pile sur l'arrivée du sac, à 4 s ;
elle s'éteint en douceur sur la fin. Une ambiance discrète (salle, rue, oiseaux à la fenêtre)
donne de la vie sous la musique.
"""
import json, os, subprocess, sys, re
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sfx import (SR, note, tt, env, osc, glide, band, noise, mix, norm, tick, bell, peak_index,  # noqa: E402
                 load, save, limiter)

START = 43.9952          # mesure 22 de Winter Breeze (premier temps mesuré)
DUR = 6.5
FADE = (6.0, 6.5)        # la musique s'éteint sur la dernière demi-seconde


def delay(x, s):
    return np.concatenate([np.zeros(int(round(s * SR))), x])


def crinkle(d, density=110, lo=1800, hi=8500, tau=0.08, seed=3):
    """Papier froissé : une pluie de micro-craquements filtrés."""
    n = int(round(d * SR))
    x = np.zeros(n)
    rng = np.random.default_rng(seed)
    L = int(0.0025 * SR)
    grain = np.exp(-np.arange(L) / (0.0004 * SR))
    for p, a in zip(rng.integers(0, n, int(density * d)), rng.uniform(0.25, 1, int(density * d))):
        e = min(L, n - p)
        x[p:p + e] += a * rng.standard_normal(e) * grain[:e]
    return band(x, lo=lo, hi=hi) * env(d, 0.002, tau)


# ----------------------------------------------------------------------------- les sons
PENTA = [note('F#', 5), note('G#', 5), note('B', 5), note('C#', 6), note('F#', 6), note('G#', 6), note('B', 6)]


def s_word(v):
    """Chaque mot qui arrive : un petit « toc » boisé, la hauteur monte au fil de la phrase."""
    f = PENTA[int(v) % len(PENTA)]
    d = 0.09
    body = osc(glide(f * 1.5, f, d, 0.006), d) * env(d, 0.0008, 0.018)
    knock = band(noise(0.02), lo=1500, hi=6000) * env(0.02, 0.0003, 0.002)
    return mix(norm(body, 0.9), norm(knock, 0.3))


def s_sticker():
    """Le « −60 % » se colle : claque de papier et pop qui monte."""
    d = 0.26
    slap = band(noise(0.06), lo=600, hi=5000) * env(0.06, 0.0005, 0.012)
    pop = osc(glide(note('C#', 5), note('F#', 6), d, 0.02), d) * env(d, 0.001, 0.06)
    return mix(norm(slap, 0.7), norm(pop, 0.8))


def s_sigh():
    """« Pfff » : un souffle qui s'assombrit en retombant."""
    d = 0.62
    t = tt(d)
    e = np.sin(np.clip(t / 0.07, 0, 1) * np.pi / 2) ** 2 * np.exp(-np.maximum(t - 0.07, 0) / 0.17)
    n = noise(d)
    k = np.clip(t / 0.45, 0, 1)
    return norm((band(n, lo=600, hi=2800) * (1 - k) + band(n, lo=250, hi=1100) * k) * e, 1.0)


def s_shrug():
    """Haussement d'épaules : un froissement de tissu."""
    d = 0.2
    t = tt(d)
    grains = np.abs(np.sin(2 * np.pi * 36 * t + 3 * np.sin(2 * np.pi * 7 * t))) ** 6
    return norm(band(noise(d), lo=1200, hi=7000) * grains * env(d, 0.025, 0.06), 1.0)


def s_idea():
    """L'idée : un « ding ! » clair."""
    d = 0.9
    return mix(norm(bell(note('C#', 7), d, 0.3, 0.4), 0.9), norm(delay(bell(note('F#', 7), d - 0.03, 0.22, 0.3), 0.03), 0.45),
               norm(tick(5200, 0.002), 0.3))


def s_flip():
    """Le téléphone se retourne : un souffle bref et un petit clic."""
    d = 0.16
    t = tt(d)
    sw = band(noise(d), lo=1200, hi=6500) * np.exp(-((t - 0.06) / 0.028) ** 2)
    return mix(norm(sw, 0.6), norm(delay(tick(3400, 0.003, 0.04), 0.075), 0.5))


def s_tap():
    """Le pouce sur l'écran : un toc doux, avec un peu de corps et un reflet de verre."""
    d = 0.08
    body = osc(glide(300, 210, d, 0.015), d) * env(d, 0.0006, 0.016)
    glass = osc(2900, d) * env(d, 0.0004, 0.004)
    air = band(noise(0.01), lo=3000) * env(0.01, 0.0002, 0.001)
    return mix(norm(body, 0.9), norm(glass, 0.35), norm(air, 0.25))


def s_online():
    """En ligne : trois notes qui montent."""
    d = 1.2
    n1 = bell(note('F#', 6), d, 0.42, 0.35)
    n2 = delay(bell(note('C#', 7), d - 0.08, 0.38, 0.3), 0.08)
    n3 = delay(bell(note('F#', 7), d - 0.16, 0.3, 0.25), 0.16)
    return mix(norm(n1, 0.8), norm(n2, 0.75), norm(n3, 0.5))


def s_boing():
    """Le sac surgit : un ressort qui monte, avec un vibrato qui s'amortit."""
    d = 0.42
    t = tt(d)
    f = 150 + 330 * (1 - np.exp(-t / 0.06))
    vib = 1 + 0.16 * np.exp(-t / 0.12) * np.sin(2 * np.pi * 26 * t)
    x = osc(f * vib, d) * env(d, 0.002, 0.14) + 0.3 * osc(2 * f * vib, d) * env(d, 0.002, 0.08)
    return norm(x, 1.0)


def s_land(small=False):
    """Le sac en papier se pose : un bruit sourd et un froissement."""
    d = 0.3
    thud = osc(glide(110, 60, d, 0.04), d) * env(d, 0.001, 0.05)
    return mix(norm(thud, 1.0 if not small else 0.7), norm(crinkle(0.22, density=90, seed=5 if small else 4), 0.5))


def s_hop(v):
    """Un croissant saute : un « pop » de plus en plus aigu."""
    f = [note('B', 5), note('C#', 6), note('F#', 6), note('G#', 6)][int(v) % 4]
    d = 0.16
    pop = osc(glide(f / 1.6, f, d, 0.014), d) * env(d, 0.001, 0.045)
    return mix(norm(pop, 0.9), norm(tick(4200, 0.002), 0.2))


def s_catch(v):
    """Il tombe dans le sac : un « flop » et du papier."""
    d = 0.2
    flop = osc(glide(240, 150, d, 0.03), d) * env(d, 0.001, 0.035)
    return mix(norm(flop, 0.8), norm(crinkle(0.16, density=70, tau=0.05, seed=10 + int(v)), 0.6))


def s_heart():
    d = 0.5
    return mix(norm(bell(note('G#', 7), d, 0.12, 0.3), 0.6), norm(delay(bell(note('B', 7), d - 0.05, 0.1, 0.3), 0.05), 0.5))


def s_hopjoy():
    """Petit saut de joie : un ressort plus court."""
    d = 0.26
    t = tt(d)
    f = 220 + 320 * (1 - np.exp(-t / 0.04))
    vib = 1 + 0.12 * np.exp(-t / 0.08) * np.sin(2 * np.pi * 30 * t)
    return norm(osc(f * vib, d) * env(d, 0.002, 0.08), 1.0)


def s_step(v):
    """Pas du sac qui file : des petits tocs feutrés."""
    d = 0.05
    f = [420, 470, 440, 500, 460, 520][int(v) % 6]
    body = osc(glide(f * 1.3, f, d, 0.005), d) * env(d, 0.0006, 0.009)
    return mix(norm(body, 0.8), norm(band(noise(0.012), lo=2000, hi=7000) * env(0.012, 0.0002, 0.0015), 0.3))


def s_whoosh():
    """Il file : un souffle qui passe."""
    d = 0.5
    t = tt(d)
    e = np.exp(-((t - 0.16) / 0.09) ** 2)
    n = noise(d)
    k = np.clip(t / d, 0, 1)
    return norm((band(n, lo=500, hi=1600) * (1 - k) + band(n, lo=1400, hi=4200) * k) * e, 1.0)


def s_logo():
    d = 0.6
    pop = osc(glide(note('F#', 5), note('C#', 6), d, 0.015), d) * env(d, 0.001, 0.05)
    return mix(norm(pop, 0.7), norm(delay(bell(note('F#', 6), d - 0.04, 0.25, 0.3), 0.04), 0.6))


def s_bell():
    """Clochette de la porte de la boutique : quatre coups rapprochés, partiels inharmoniques."""
    d = 1.5
    out = np.zeros(int(round(d * SR)))
    for i, (dt, a) in enumerate([(0, 1.0), (0.075, 0.65), (0.16, 0.85), (0.26, 0.5)]):
        f0 = 2350 * (1 + 0.004 * (i % 2))
        n = int(round((d - dt) * SR))
        tone = sum(amp * osc(f0 * r, d - dt) * env(d - dt, 0.0006, tau)
                   for r, amp, tau in ((1, 1, 0.45), (2.32, 0.5, 0.25), (4.1, 0.25, 0.12), (5.4, 0.12, 0.08)))
        s = int(round(dt * SR))
        out[s:s + n] += a * tone[:len(out) - s]
    return norm(out, 1.0)


SOUNDS = {
    'word': (s_word, 0.10), 'sticker': (s_sticker, 0.26), 'sigh': (s_sigh, 0.16), 'shrug': (s_shrug, 0.10),
    'idea': (s_idea, 0.30), 'flip': (s_flip, 0.18), 'tap': (s_tap, 0.42), 'online': (s_online, 0.36),
    'boing': (s_boing, 0.34), 'land': (s_land, 0.40), 'hop': (s_hop, 0.20), 'catch': (s_catch, 0.24),
    'heart': (s_heart, 0.16), 'hopjoy': (s_hopjoy, 0.20), 'land2': (lambda: s_land(True), 0.26),
    'step': (s_step, 0.16), 'whoosh': (s_whoosh, 0.20), 'logo': (s_logo, 0.24), 'bell': (s_bell, 0.20),
}


def ambience(n):
    """Une salle calme, une rue au loin, deux oiseaux à la fenêtre (à droite)."""
    d = n / SR
    t = np.arange(n) / SR
    room = band(noise(d), hi=650) * 0.5
    street = band(noise(d), lo=180, hi=1100) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.18 * t + 1.0))
    amb = np.stack([room + 0.8 * street, room + street], 1)
    amb = amb / np.sqrt((amb ** 2).mean()) * 0.004
    birds = np.zeros((n, 2))
    for t0, f0, k in ((0.8, 3600, 3), (2.6, 4100, 2), (4.9, 3800, 3)):
        for j in range(k):
            dd = 0.07
            f = glide(f0 * 0.82, f0 * 1.12, dd, 0.03) * (1 + 0.04 * np.sin(2 * np.pi * 60 * tt(dd)))
            chirp = osc(f, dd) * env(dd, 0.004, 0.02)
            s = int((t0 + j * 0.11) * SR)
            e = min(n, s + len(chirp)) - s
            if e > 0:
                birds[s:s + e, 0] += 0.004 * chirp[:e]
                birds[s:s + e, 1] += 0.010 * chirp[:e]
    return amb + birds


ONSET = {'online', 'heart', 'logo', 'bell'}


def first_onset(x):
    """Début du premier coup : premier passage de l'enveloppe à la moitié de sa première crête locale."""
    k = max(1, int(0.001 * SR))
    e = np.convolve(np.abs(x), np.ones(k) / k, mode='same')
    w = int(0.03 * SR)
    first_peak = e[:w].max()
    return int(np.argmax(e >= 0.5 * first_peak))


def ebur128(x):
    r = subprocess.run(['ffmpeg', '-v', 'info', '-nostats', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-',
                        '-af', 'ebur128=peak=true', '-f', 'null', '-'], input=x.astype(np.float32).tobytes(),
                       capture_output=True, check=True).stderr.decode()
    summ = r[r.rfind('Summary:'):]
    return float(re.search(r'I:\s+(-?[\d.]+) LUFS', summ).group(1)), float(re.search(r'Peak:\s+(-?[\d.]+|-inf) dBFS', summ).group(1))


def main():
    events_path, song_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    events = json.load(open(events_path))
    song = load(song_path)
    a = int(round(START * SR))
    N = int(round(DUR * SR))
    music = song[a:a + N].copy()
    t = np.arange(N) / SR
    fi = np.clip(t / 0.012, 0, 1)                                   # attaque sans clic
    fo = 0.5 + 0.5 * np.cos(np.pi * np.clip((t - FADE[0]) / (FADE[1] - FADE[0]), 0, 1))
    music *= (fi * fo)[:, None]

    pad = int(1.6 * SR)                                              # les queues de son ont de la place
    bus = np.zeros((N + pad, 2))
    report = []
    for e in events:
        fn, level = SOUNDS[e['k']]
        x = fn(e['v']) if fn.__code__.co_argcount and 'v' in e else fn()
        x = norm(x, level)
        f = min(len(x) // 4, int(0.004 * SR))
        x[-f:] *= np.linspace(1, 0, f)
        # sons à plusieurs coups (carillons, clochette) : le PREMIER coup tombe sur l'événement
        pk = first_onset(x) if e['k'] in ONSET else peak_index(x)
        start = int(round(e['t'] * SR)) - pk
        pan = float(np.clip(e.get('x', 0), -1, 1)) * 0.5
        th = (pan + 1) * np.pi / 4
        s0, s1 = max(0, start), min(len(bus), start + len(x))
        seg = x[s0 - start:s1 - start]
        bus[s0:s1, 0] += seg * np.cos(th) * np.sqrt(2) * 0.85
        bus[s0:s1, 1] += seg * np.sin(th) * np.sqrt(2) * 0.85
        report.append(f"{e['t']:6.3f}s  {e['k']:<8} crête à +{pk / SR * 1000:5.1f} ms  pan {pan:+.2f}")

    # petite pièce (même réponse que la boucle), convolution linéaire
    ir_len = int(0.55 * SR)
    rng = np.random.default_rng(11)
    ti = np.arange(ir_len) / SR
    decay = np.exp(-ti / 0.11) * (1 - np.exp(-ti / 0.004))
    irs = [band(rng.standard_normal(ir_len), lo=250, hi=6000) * decay for _ in range(2)]
    irs = [ir / np.sqrt((ir ** 2).sum()) for ir in irs]
    M = len(bus) + ir_len
    wet = np.stack([np.fft.irfft(np.fft.rfft(bus[:, c], M) * np.fft.rfft(irs[c], M), M)[:len(bus)] for c in range(2)], 1)
    sfx = (bus + 0.16 * wet)[:N]

    mixed = 0.5 * music + sfx + ambience(N) * fo[:, None]
    # fin : tout s'éteint ensemble sur les derniers 0,35 s (la clochette sonne encore)
    end = 0.5 + 0.5 * np.cos(np.pi * np.clip((t - (DUR - 0.35)) / 0.35, 0, 1))
    mixed *= end[:, None]

    lufs0, tp0 = ebur128(mixed)
    target, ceiling = -14.0, 10 ** (-1.6 / 20)
    z = int(0.3 * SR)                                                # silence autour : le limiteur circulaire ne replie rien
    def lim(y):
        return limiter(np.concatenate([np.zeros((z, 2)), y, np.zeros((z, 2))]), ceiling)[z:-z]
    y = lim(mixed * 10 ** ((target - lufs0) / 20))
    lufs1, tp1 = ebur128(y)
    for _ in range(4):
        if target - 0.5 <= lufs1 <= target + 0.3 and tp1 <= -1.0:
            break
        y = lim(y * 10 ** ((target - lufs1) / 20))
        lufs1, tp1 = ebur128(y)
    save(out_path, y)
    if '--stems' in sys.argv:
        d = sys.argv[sys.argv.index('--stems') + 1]
        g = np.sqrt((y ** 2).mean() / max(1e-12, (mixed ** 2).mean()))
        save(os.path.join(d, 'musique.wav'), 0.5 * music * g)
        save(os.path.join(d, 'bruitages.wav'), sfx * g)
    print('\n'.join(report))
    print(f'mix brut : {lufs0:.2f} LUFS, crête vraie {tp0:.2f} dBTP')
    print(f'master   : {lufs1:.2f} LUFS, crête vraie {tp1:.2f} dBTP -> {out_path}')


if __name__ == '__main__':
    main()
