"""Sons d'interface de la boucle dealmarket, synthétisés en numpy, puis mixés avec la musique.

    python3 sfx.py events.json musique_boucle.wav sortie.wav [--sfx-only sons.wav]

- Chaque son est synthétisé (aucun échantillon externe) et placé de sorte que SA CRÊTE MESURÉE
  tombe sur l'instant de l'événement (événements lus depuis soundEvents() de la page).
- Les sons mélodiques sont accordés sur la tonalité mesurée du morceau (fa♯, si, do♯, sol♯).
- Tout est circulaire sur la période de la boucle (la durée de la musique bouclée, 16 s) : les queues de son qui dépassent la fin
  reviennent au début, la petite réverbération est une convolution circulaire, le limiteur
  traite trois périodes à la suite et garde celle du milieu. La boucle est donc sans couture.
- Mastering : volume intégré visé −14 LUFS, crête vraie ≤ −1 dBTP (mesurés avec ffmpeg ebur128).
"""
import json, subprocess, sys, re
import numpy as np

SR = 48000
RNG_SEED = 7

# ----------------------------------------------------------------------------- notes
A4 = 440.0
def note(name, octave):
    idx = {'C': -9, 'C#': -8, 'D': -7, 'D#': -6, 'E': -5, 'F': -4, 'F#': -3, 'G': -2, 'G#': -1, 'A': 0, 'A#': 1, 'B': 2}[name]
    return A4 * 2 ** ((idx + 12 * (octave - 4)) / 12)
# échelle utilisée : fa♯, sol♯, si, do♯ (les hauteurs les plus présentes dans le morceau, sans tierce)
LADDER = [note('F#', 5), note('G#', 5), note('B', 5), note('C#', 6), note('F#', 6), note('G#', 6),
          note('B', 6), note('C#', 7), note('F#', 7), note('G#', 7), note('B', 7)]

# ----------------------------------------------------------------------------- briques
def tt(dur):
    return np.arange(int(round(dur * SR))) / SR

def env(dur, attack, tau, hold=0.0):
    t = tt(dur)
    a = np.clip(t / max(attack, 1e-5), 0, 1)
    a = np.sin(a * np.pi / 2) ** 2                      # attaque douce (pas de clic numérique)
    d = np.exp(-np.maximum(t - attack - hold, 0) / tau)
    return a * d

def osc(freq, dur, phase=0.0):
    """Sinus de fréquence constante ou glissante (freq peut être un tableau)."""
    t = tt(dur)
    f = np.broadcast_to(np.asarray(freq, dtype=float), t.shape)
    return np.sin(2 * np.pi * np.cumsum(f) / SR + phase)

def glide(f0, f1, dur, curve_tau):
    """Glissement exponentiel de f0 vers f1."""
    t = tt(dur)
    return f1 + (f0 - f1) * np.exp(-t / curve_tau)

def band(x, lo=None, hi=None, order=2):
    """Filtre passe-bande à phase nulle (réponse de Butterworth appliquée dans le domaine fréquentiel)."""
    n = len(x)
    m = 1 << int(np.ceil(np.log2(n * 2)))
    X = np.fft.rfft(x, m)
    f = np.fft.rfftfreq(m, 1 / SR)
    H = np.ones_like(f)
    if lo:
        H *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * order))
    if hi:
        H *= 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    return np.fft.irfft(X * H, m)[:n]

_rng = np.random.default_rng(RNG_SEED)
def noise(dur):
    return _rng.standard_normal(int(round(dur * SR)))

def mix(*parts):
    n = max(len(p) for p in parts)
    out = np.zeros(n)
    for p in parts:
        out[:len(p)] += p
    return out

def norm(x, level):
    return x / (np.abs(x).max() + 1e-12) * level

def tick(freq, tau, dur=0.03, noise_amt=0.35, noise_lo=3000):
    """Petit clic tonal : un tintement très court et un souffle encore plus court."""
    return mix(osc(freq, dur) * env(dur, 0.0006, tau), band(noise(dur), lo=noise_lo) * env(dur, 0.0003, tau * 0.35) * noise_amt)

def bell(freq, dur, tau, bright=0.3):
    """Timbre de cloche douce : fondamentale, octave, douzième, légère inharmonicité."""
    e = env(dur, 0.002, tau)
    e2 = env(dur, 0.001, tau * 0.45)
    return osc(freq, dur) * e + bright * osc(freq * 2.001, dur) * e2 + 0.12 * bright * osc(freq * 3.003, dur) * env(dur, 0.001, tau * 0.25)

# ----------------------------------------------------------------------------- les sons
def s_click():
    body = osc(glide(260, 185, 0.07, 0.02), 0.07) * env(0.07, 0.0008, 0.020)
    return mix(norm(tick(3400, 0.004), 0.55), norm(body, 0.9))

def s_release():
    body = osc(glide(330, 280, 0.04, 0.01), 0.04) * env(0.04, 0.0006, 0.009)
    return mix(norm(tick(4300, 0.003), 0.5), norm(body, 0.6)) * 0.6

def s_grab():
    body = osc(glide(220, 170, 0.08, 0.025), 0.08) * env(0.08, 0.001, 0.028)
    return mix(norm(tick(2900, 0.004), 0.6), norm(body, 0.9)) * 0.85

def s_detent(v):
    i = (int(v) - 25) // 5                          # 25 → 0 … 55 → 6
    f = LADDER[min(max(i, 0), len(LADDER) - 1)]
    d = 0.05
    ping = osc(f, d) * env(d, 0.0005, 0.011) + 0.25 * osc(f * 2, d) * env(d, 0.0004, 0.005)
    return mix(norm(ping, 0.8), norm(band(noise(0.01), lo=4500) * env(0.01, 0.0002, 0.0012), 0.35))

def s_detent_max():
    d = 0.35
    body = osc(glide(190, 150, d, 0.03), d) * env(d, 0.001, 0.045)
    chime = bell(note('F#', 6), d, 0.09, 0.25) + 0.55 * bell(note('C#', 7), d, 0.06, 0.2)
    return mix(norm(body, 0.7), norm(chime, 0.8), norm(tick(3000, 0.003), 0.4))

def s_stretch():
    d = 0.45
    f = glide(120, 168, d, 0.25)
    hum = osc(f, d) + 0.3 * osc(f * 2, d)
    e = np.sin(np.clip(tt(d) / 0.12, 0, 1) * np.pi / 2) ** 2 * np.exp(-np.maximum(tt(d) - 0.12, 0) / 0.14)
    return norm(hum * e, 1.0)

def s_rubber():
    d = 0.16
    f = glide(520, 230, d, 0.05)
    thwip = osc(f, d) * env(d, 0.003, 0.045)
    air = band(noise(d), lo=700, hi=2500) * env(d, 0.004, 0.03)
    return mix(norm(thwip, 1.0), norm(air, 0.25))

def s_toggle():
    d = 0.18
    a = osc(note('C#', 6), d) * env(d, 0.0008, 0.018)
    b = np.concatenate([np.zeros(int(0.028 * SR)), bell(note('F#', 6), d - 0.028, 0.07, 0.25)])
    return mix(norm(tick(2800, 0.003), 0.45), norm(a, 0.45), norm(b, 0.85))

def s_tab():
    d = 0.11
    sweep = band(noise(d), lo=1400, hi=5200) * env(d, 0.045, 0.02)
    return mix(norm(sweep, 0.55), np.concatenate([np.zeros(int(0.045 * SR)), norm(tick(3600, 0.003), 0.6)]))

def s_drop():
    d = 0.22
    thud = osc(glide(118, 66, d, 0.05), d) * env(d, 0.0012, 0.07)
    tap = band(noise(0.03), hi=1800) * env(0.03, 0.0005, 0.006)
    return mix(norm(thud, 1.0), norm(tap, 0.35))

def s_ring():
    d = 1.1
    t = tt(d)
    shimmer = osc(note('F#', 5), d) + 0.9 * osc(note('F#', 5) * 1.004, d) + 0.35 * osc(note('C#', 6), d)
    e = np.sin(np.clip(t / 0.012, 0, 1) * np.pi / 2) ** 2 * np.exp(-t / 0.32)
    return norm(shimmer * e, 1.0)

def s_pin(v):
    f = [note('B', 5), note('C#', 6), note('F#', 6), note('G#', 6)][int(v) % 4]
    d = 0.14
    pop = osc(glide(f / 1.3, f, d, 0.012), d) * env(d, 0.001, 0.04)
    return mix(norm(pop, 0.9), norm(tick(3800, 0.002), 0.3))

def s_open():
    d = 0.32
    t = tt(d)
    e = np.exp(-((t - 0.11) / 0.055) ** 2)          # souffle centré sur sa crête
    whoosh = band(noise(d), lo=380, hi=2600) * e
    body = np.concatenate([np.zeros(int(0.09 * SR)), osc(glide(150, 110, d - 0.09, 0.05), d - 0.09) * env(d - 0.09, 0.008, 0.05)])
    return mix(norm(whoosh, 0.75), norm(body, 0.55))

def s_hover():
    """Survol : un effleurement aigu et très court, bien plus doux qu'un clic."""
    d = 0.07
    ping = osc(note('C#', 7), d) * env(d, 0.003, 0.014) + 0.35 * osc(note('F#', 7), d) * env(d, 0.002, 0.007)
    air = band(noise(d), lo=5000) * env(d, 0.002, 0.006)
    return mix(norm(ping, 0.8), norm(air, 0.25))

def s_bubble():
    """Le repère s'ouvre en bulle : un « bloup » rond qui monte (si → fa♯), avec un léger souffle."""
    d = 0.24
    t = tt(d)
    pop = osc(glide(note('B', 4), note('F#', 5), d, 0.035), d) * env(d, 0.003, 0.07)
    shine = 0.3 * osc(glide(note('B', 5), note('F#', 6), d, 0.035), d) * env(d, 0.002, 0.04)
    air = band(noise(d), lo=900, hi=4200) * np.exp(-((t - 0.025) / 0.02) ** 2)
    return mix(norm(pop + shine, 0.9), norm(air, 0.22))

def s_badge():
    d = 0.16
    pop = osc(glide(note('C#', 6), note('F#', 6), d, 0.015), d) * env(d, 0.001, 0.045)
    return mix(norm(pop, 0.9), norm(tick(4200, 0.002), 0.25))

def s_roll():
    d = 0.08
    a = tick(2600, 0.003, d)
    b = np.concatenate([np.zeros(int(0.032 * SR)), tick(3200, 0.003, d - 0.032)])
    return mix(norm(a, 0.7), norm(b, 0.9))

def s_spin(v):
    return norm(tick(1900 + 120 * int(v), 0.004, 0.03, noise_amt=0.2), 1.0)

def s_success():
    d = 1.0
    n1 = bell(note('F#', 5), d, 0.42, 0.35)
    n2 = np.concatenate([np.zeros(int(0.075 * SR)), bell(note('C#', 6), d - 0.075, 0.38, 0.3)])
    return mix(norm(n1, 0.85), norm(n2, 0.75), norm(tick(3000, 0.003), 0.25))

def s_letter(v):
    f = [2100, 2250, 2400, 2600][int(v) % 4]
    d = 0.05
    body = osc(glide(520, 420, d, 0.01), d) * env(d, 0.0008, 0.008)
    return mix(norm(tick(f, 0.003, d), 0.6), norm(body, 0.6))

def s_island():
    d = 0.22
    bloop = osc(glide(170, 340, d, 0.035), d) * env(d, 0.004, 0.065)
    return norm(bloop + 0.2 * osc(glide(340, 680, d, 0.035), d) * env(d, 0.004, 0.04), 1.0)

def s_expand():
    d = 0.3
    t = tt(d)
    swell = band(noise(d), hi=1300) * np.exp(-((t - 0.07) / 0.045) ** 2)
    tone = osc(glide(230, 345, d, 0.05), d) * env(d, 0.02, 0.08)
    return mix(norm(swell, 0.5), norm(tone, 0.8))

def s_step():
    d = 0.05
    body = osc(620, d) * env(d, 0.0006, 0.006)
    return mix(norm(tick(3100, 0.003, d), 0.7), norm(body, 0.5))

def s_notify():
    d = 1.1
    n1 = bell(note('C#', 6), d, 0.36, 0.3)
    n2 = np.concatenate([np.zeros(int(0.095 * SR)), bell(note('F#', 6), d - 0.095, 0.42, 0.3)])
    return mix(norm(n1, 0.75), norm(n2, 0.9))

def s_bar(v):
    f = LADDER[int(v) % len(LADDER)]
    d = 0.08
    return norm(osc(f, d) * env(d, 0.0008, 0.016) + 0.2 * osc(2 * f, d) * env(d, 0.0005, 0.006), 1.0)

def s_deal():
    d = 0.2
    pop = osc(glide(note('F#', 6), note('B', 6), d, 0.012), d) * env(d, 0.001, 0.05)
    return mix(norm(pop, 0.9), norm(tick(4000, 0.002), 0.3))

def s_tip():
    return norm(tick(2700, 0.004, 0.04, noise_amt=0.25), 1.0)

def s_close():
    d = 0.24
    fwump = osc(glide(200, 120, d, 0.04), d) * env(d, 0.003, 0.06)
    air = band(noise(d), hi=1000) * env(d, 0.01, 0.04)
    return mix(norm(fwump, 1.0), norm(air, 0.3))

# niveau de chaque famille de sons (crête, avant le bus) — réglé à l'oreille… et au vu-mètre
SOUNDS = {
    'click': (s_click, 0.50), 'release': (s_release, 0.30), 'grab': (s_grab, 0.50),
    'detent': (s_detent, 0.20), 'detent-max': (s_detent_max, 0.50), 'stretch': (s_stretch, 0.10),
    'rubber': (s_rubber, 0.26), 'toggle': (s_toggle, 0.36), 'tab': (s_tab, 0.24), 'drop': (s_drop, 0.55),
    'ring': (s_ring, 0.13), 'pin': (s_pin, 0.22), 'open': (s_open, 0.22), 'badge': (s_badge, 0.20),
    'hover': (s_hover, 0.08), 'bubble': (s_bubble, 0.24),
    'roll': (s_roll, 0.26), 'spin': (s_spin, 0.10), 'success': (s_success, 0.40), 'letter': (s_letter, 0.24),
    'island': (s_island, 0.30), 'expand': (s_expand, 0.22), 'step': (s_step, 0.24), 'notify': (s_notify, 0.42),
    'bar': (s_bar, 0.07), 'deal': (s_deal, 0.24), 'tip': (s_tip, 0.14), 'close': (s_close, 0.30),
}

def peak_index(x):
    """Crête mesurée : maximum de l'enveloppe (valeur absolue lissée sur 1 ms)."""
    k = max(1, int(0.001 * SR))
    e = np.convolve(np.abs(x), np.ones(k) / k, mode='same')
    return int(np.argmax(e))

# ----------------------------------------------------------------------------- audio et mesures
def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)

def save(path, x):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-',
                    '-c:a', 'pcm_f32le', path], input=x.astype(np.float32).tobytes(), check=True)

def ebur128(x):
    """Volume intégré (LUFS) et crête vraie (dBTP), mesurés par ffmpeg sur trois périodes à la suite."""
    tiled = np.concatenate([x, x, x])
    r = subprocess.run(['ffmpeg', '-v', 'info', '-nostats', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-',
                        '-af', 'ebur128=peak=true', '-f', 'null', '-'], input=tiled.astype(np.float32).tobytes(),
                       capture_output=True, check=True).stderr.decode()
    summ = r[r.rfind('Summary:'):]
    lufs = float(re.search(r'I:\s+(-?[\d.]+) LUFS', summ).group(1))
    tp = float(re.search(r'Peak:\s+(-?[\d.]+|-inf) dBFS', summ).group(1))
    return lufs, tp

def limiter(x, ceiling, look=0.003, release=0.08):
    """Limiteur à anticipation, circulaire : gain = min des gains requis sur la fenêtre, lissé."""
    a = np.abs(x).max(axis=1)
    need = np.minimum(1.0, ceiling / np.maximum(a, 1e-9))
    L = int(look * SR)
    # minimum glissant (circulaire) sur la fenêtre d'anticipation
    ext = np.concatenate([need, need[:2 * L + 1]])
    from numpy.lib.stride_tricks import sliding_window_view
    mn = sliding_window_view(ext, 2 * L + 1).min(axis=1)[:len(need)]
    mn = np.roll(mn, L)
    # relâchement exponentiel, attaque instantanée (déjà anticipée), sur deux tours pour la circularité
    g = np.empty_like(mn)
    rc = np.exp(-1 / (release * SR))
    cur = 1.0
    for rnd in range(2):
        for i in range(len(mn)):
            cur = mn[i] if mn[i] < cur else rc * cur + (1 - rc) * mn[i]
            g[i] = cur
    # lissage court pour éviter toute distorsion
    k = max(1, int(0.0015 * SR))
    gk = np.convolve(np.concatenate([g[-k:], g, g[:k]]), np.ones(k) / k, mode='same')[k:-k]
    # g ≤ mn et mn est le minimum sur ±look : un lissage plus court que look ne laisse passer aucune crête
    return x * gk[:, None]

# ----------------------------------------------------------------------------- programme
def main():
    events_path, music_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    sfx_only = sys.argv[sys.argv.index('--sfx-only') + 1] if '--sfx-only' in sys.argv else None
    events = json.load(open(events_path))
    music = load(music_path)
    N = len(music)                                     # la musique bouclée fixe la période
    print(f'période : {N / SR:.6f} s ({N} échantillons)')

    bus = np.zeros((N, 2))
    report = []
    cache = {}
    for e in events:
        fn, level = SOUNDS[e['k']]
        key = (e['k'], e.get('v'))
        if key not in cache:
            x = fn(e['v']) if fn.__code__.co_argcount else fn()
            x = norm(x, level)
            # micro-fondus aux deux bouts : aucun son ne commence ni ne finit sur une marche
            f = min(len(x) // 4, int(0.004 * SR))
            x[-f:] *= np.linspace(1, 0, f)
            cache[key] = (x, peak_index(x))
        x, pk = cache[key]
        start = int(round(e['t'] * SR)) - pk               # la crête tombe sur l'événement
        pan = float(np.clip(e.get('x', 0), -1, 1)) * 0.38
        th = (pan + 1) * np.pi / 4                         # panoramique à puissance constante
        gl, gr = np.cos(th), np.sin(th)
        idx = (start + np.arange(len(x))) % N              # circulaire : la queue revient au début
        np.add.at(bus[:, 0], idx, x * gl * np.sqrt(2) * 0.85)
        np.add.at(bus[:, 1], idx, x * gr * np.sqrt(2) * 0.85)
        report.append(f"{e['t']:7.3f}s  {e['k']:<11} crête à +{pk / SR * 1000:5.1f} ms  pan {pan:+.2f}")

    # petite pièce : convolution circulaire avec une réponse de bruit décroissant, décorrélée G/D
    ir_len = int(0.55 * SR)
    rng = np.random.default_rng(11)
    t = np.arange(ir_len) / SR
    decay = np.exp(-t / 0.11) * (1 - np.exp(-t / 0.004))
    irs = [band(rng.standard_normal(ir_len), lo=250, hi=6000) * decay for _ in range(2)]
    irs = [ir / np.sqrt((ir ** 2).sum()) for ir in irs]
    wet = np.stack([np.fft.irfft(np.fft.rfft(bus[:, c]) * np.fft.rfft(np.pad(irs[c], (0, N - ir_len))), N) for c in range(2)], axis=1)
    sfx = bus + 0.16 * wet

    if sfx_only:
        save(sfx_only, sfx / max(1e-9, np.abs(sfx).max()) * 0.8)

    mixed = 0.5 * music + sfx
    lufs0, tp0 = ebur128(mixed)
    target = -14.0
    gain = 10 ** ((target - lufs0) / 20)
    y = mixed * gain
    # limiteur (marge pour la crête vraie), puis vérification et petite correction si besoin
    ceiling = 10 ** (-1.6 / 20)
    y = limiter(y, ceiling)
    lufs1, tp1 = ebur128(y)
    for _ in range(4):
        if lufs1 <= target + 0.3 and lufs1 >= target - 0.5 and tp1 <= -1.0:
            break
        y = y * 10 ** ((target - lufs1) / 20)
        y = limiter(y, ceiling)
        lufs1, tp1 = ebur128(y)
    save(out_path, y)
    if '--stems' in sys.argv:            # pistes séparées au gain final (contrôle du mix)
        d = sys.argv[sys.argv.index('--stems') + 1]
        g = np.sqrt((y ** 2).mean() / max(1e-12, (mixed ** 2).mean()))
        save(d + '/music_stem.wav', 0.5 * music * g); save(d + '/sfx_stem.wav', sfx * g)
    print('\n'.join(report))
    print(f'mix brut : {lufs0:.2f} LUFS, crête vraie {tp0:.2f} dBTP ; gain {20 * np.log10(gain):+.2f} dB')
    print(f'master   : {lufs1:.2f} LUFS, crête vraie {tp1:.2f} dBTP -> {out_path}')
    # continuité de la boucle : écart entre la dernière et la première image d'échantillons
    jump = np.abs(y[0] - y[-1]).max()
    typical = np.median(np.abs(np.diff(y, axis=0)).max(axis=1))
    print(f'raccord de boucle : saut {jump:.4f} (pas typique {typical:.4f})')

if __name__ == '__main__':
    main()
