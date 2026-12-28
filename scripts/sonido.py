"""Sonido por evento: cada texto, corte y movimiento lleva su efecto, medido contra la voz.
Usa los archivos del usuario (una carpeta por tipo). Si un tipo no tiene archivos, genera uno sencillo por código: es PROVISIONAL."""
import os, re, subprocess
import numpy as np

SR = 48000
TIPOS = ("texto", "golpe", "grave", "barrido", "aire", "corte", "succion", "subida", "clic", "tecla", "pieza", "brillo", "camara")
EXT = (".wav", ".mp3", ".flac", ".aif", ".aiff", ".m4a", ".ogg")
SUBE = -14.0                                      # los efectos (menos los de palabra) bajan juntos para que mande la voz
dB = lambda x: 20 * np.log10(max(float(x), 1e-9))


# ---------------------------------------------------------------- herramientas
def banda(x, lo=None, hi=None):
    """Filtro suave sin desfase."""
    n = len(x); f = np.fft.rfftfreq(n, 1 / SR); g = np.ones(len(f))
    if lo: g *= 1 / (1 + (lo / np.maximum(f, 1e-3)) ** 4)
    if hi: g *= 1 / (1 + (f / hi) ** 4)
    return np.fft.irfft(np.fft.rfft(x, axis=0) * (g if x.ndim == 1 else g[:, None]), n, axis=0)


def media(x, k):
    """Promedio corrido centrado."""
    c = np.cumsum(np.concatenate([[0.0], np.pad(x, (k // 2, k - k // 2 - 1), mode="constant")])); y = (c[k:] - c[:-k]) / k
    return y[:len(x)] if len(y) >= len(x) else np.pad(y, (0, len(x) - len(y)))


def nivel(x):
    """Nivel del tramo más fuerte de 100 ms."""
    e = (x ** 2).mean(1) if x.ndim == 2 else x ** 2
    return 10 * np.log10(media(np.pad(e, 4800), 4800).max() + 1e-12)


def lee(ffmpeg, f):
    q = subprocess.run([ffmpeg, "-v", "error", "-i", f, "-vn", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True)
    return np.frombuffer(q.stdout, "<f4").reshape(-1, 2).astype("f8")


# ---------------------------------------------------------------- efectos provisionales
def _ruido(n, s): return np.random.default_rng(s).standard_normal(n)
def _t(d): return np.arange(int(d * SR)) / SR
def _tono(f0, f1, d, cae, curva=3.0):
    t = _t(d); u = t / d; f = f1 + (f0 - f1) * (1 - u) ** curva; return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / cae)
def _soplo(d, f0, f1, pico, s):
    """Aire: bandas de ruido que se prenden una tras otra, del grave al agudo o al revés."""
    t = _t(d); env = np.where(t < pico, (t / pico) ** 2.2, np.exp(-(t - pico) / max(.04, (d - pico) * .3))); y = np.zeros(len(t))
    for k in range(7):
        u = k / 6; f = f0 * (f1 / f0) ** u; y += banda(_ruido(len(t), s * 10 + k), f * .75, f * 1.35) / f ** .25 * np.exp(-((t / d - .12 - .7 * u) / .3) ** 2)
    return y * env
def _tick(f, d, s, mezcla=.5): t = _t(.09); return (np.sin(2 * np.pi * f * t) * (1 - mezcla) + banda(_ruido(len(t), s), f * .6, f * 2) * mezcla) * np.exp(-t / d)
def _dos(a, b, sep): o = int(sep * SR); y = np.zeros(o + len(b)); y[:len(a)] += a; y[o:] += b; return y


def sintetiza(tipo, v=0):
    """Variante v de un tipo. Las de «texto» vienen en cuatro familias."""
    k = 1 + .09 * v
    if tipo == "texto/seco": y = _tick(520 * k, .012, v, .7)
    elif tipo == "texto/pop": y = _tono(1050 * k, 430 * k, .09, .022)
    elif tipo == "texto/tecla": y = _dos(_tick(2300 * k, .006, v, .8), _tick(1500 * k, .009, v + 9, .8) * .5, .035)
    elif tipo == "texto/clic": y = _tick(3100 * k, .005, v, .35)
    elif tipo == "golpe": y = _tono(150 * k, 48 * k, .32, .085); y[:300] += _ruido(300, v) * np.linspace(.35, 0, 300)
    elif tipo == "grave": y = _tono(85 * k, 34 * k, .9, .26)
    elif tipo == "barrido": y = _soplo(.32, 700 * k, 5200 * k, .13, 20 + v)
    elif tipo == "aire": y = _soplo(.7, 350 * k, 3600 * k, .33, 40 + v) if v % 2 == 0 else _soplo(.62, 3000 * k, 420 * k, .28, 50 + v)
    elif tipo == "corte": y = _dos(_tick(2600 * k, .012, v, .9), _tick(3800 * k, .02, v + 5, .9) * .6, .018)
    elif tipo == "succion": y = _soplo(.9, 500 * k, 4500 * k, .1, 60 + v)[::-1].copy()
    elif tipo == "subida": t = _t(1.3); y = (_soplo(1.3, 400, 5200, 1.25, 70 + v) * 1.0 + .12 * np.sin(2 * np.pi * np.cumsum(180 * k * 2 ** (1.6 * t / 1.3)) / SR) * (t / 1.3) ** 2)
    elif tipo == "clic": y = _dos(_tick(2100 * k, .006, v, .6), _tick(2900 * k, .005, v + 3, .6) * .7, .055)
    elif tipo == "tecla": y = _dos(_tick(1700 * k, .008, v, .85), _tick(1100 * k, .012, v + 4, .8) * .45, .045)
    elif tipo == "pieza": y = _dos(_tick(1500 * k, .009, v, .5), _tick(2250 * k, .012, v + 2, .4), .022)
    elif tipo == "brillo": t = _t(.8); y = sum(np.sin(2 * np.pi * 880 * k * r * t) * np.exp(-t / c) * a for r, c, a in ((1, .22, 1), (1.5, .16, .6), (2.01, .1, .35)))
    elif tipo == "camara": y = _dos(_tick(1900 * k, .014, v, .95), _tick(1250 * k, .02, v + 6, .95) * .8, .07)
    else: raise ValueError(tipo)
    y = y / (np.abs(y).max() + 1e-9); q = min(480, len(y) // 4); y[-q:] *= np.linspace(1, 0, q); return np.stack([y, y], 1)


class Banco:
    """Rota entre las variantes de cada tipo."""
    def __init__(self, ffmpeg, carpeta=None):
        self.ff, self.c, self.g, self.prov, self.propios = ffmpeg, {}, {}, set(), set(); ls = lambda d: sorted(os.path.join(d, x) for x in os.listdir(d) if x.lower().endswith(EXT) and x[0] != ".") if os.path.isdir(d) else []
        raiz = carpeta or ""; self.a = {t: ls(os.path.join(raiz, t)) for t in TIPOS} if carpeta else {t: [] for t in TIPOS}; tx = os.path.join(raiz, "texto")
        fam = [ls(os.path.join(tx, d)) for d in sorted(os.listdir(tx)) if os.path.isdir(os.path.join(tx, d))] if carpeta and os.path.isdir(tx) else []
        self.fam = [f for f in fam if f] or ([self.a["texto"]] if self.a["texto"] else [[f"texto/{f}#{v}" for v in range(3)] for f in ("seco", "pop", "tecla", "clic")])
    def da(self, ref):
        if ref not in self.c:
            if "#" in ref and not os.path.isfile(ref): t, v = ref.split("#"); y = sintetiza(t, int(v)); self.prov.add(t)
            else: y = lee(self.ff, ref); self.propios.add(ref)
            if len(y) < 200 or np.abs(y).max() < 1e-5: raise SystemExit(f"ERROR: el efecto {ref} está vacío o no se pudo leer")
            m = np.abs(y).max(1); self.c[ref] = y[max(0, int(np.argmax(m > m.max() * .1)) - 96):]      # sin silencio al principio: el sonido nace con el evento
        return self.c[ref]
    def sig(self, tipo):
        n = self.g[tipo] = self.g.get(tipo, -1) + 1; A = self.a[tipo]; return A[n % len(A)] if A else f"{tipo}#{n % 3}"
    def familia(self, k, q): F = self.fam[k * 3 % len(self.fam) if len(self.fam) % 3 else k % len(self.fam)]; return F[q % len(F)]


# ---------------------------------------------------------------- mezcla
def mezcla(ffmpeg, voz, eventos, dur, carpeta=None, musica=None, lufs=-14.0, sube=0.0):
    """voz: mono a 48 kHz. eventos: dicts con t, tipo, db y opcionales ancla, x, mueve, max, fam. Devuelve el estéreo final y un reporte."""
    n = int(dur * SR); v = np.pad(voz[:n], (0, max(0, n - len(voz)))); e = np.sqrt(np.maximum(media(v ** 2, 4800), 0)); hab = e > max(e.max() * .12, 1e-4)
    REF = 10 * np.log10((v[hab] ** 2).mean() + 1e-12) if hab.any() else -23.0; FX = np.zeros((n + 4 * SR, 2)); B = Banco(ffmpeg, carpeta); usados = {}
    for ev in sorted(eventos, key=lambda q: q["t"]):
        tipo = ev["tipo"]; ref = B.familia(*ev["fam"]) if tipo == "texto" else B.sig(tipo); y = B.da(ref); usados[tipo] = usados.get(tipo, 0) + 1
        y = y[:int(ev.get("max", 1.6) * SR)].copy(); db = ev.get("db", 0)
        if tipo == "texto":                       # todas las familias se oyen igual: pico de 600–6000 Hz a -1 dB de la voz media, sin graves y con tope
            y = banda(np.pad(y, ((0, 2400), (0, 0))), 250); p = dB(np.abs(banda(y.mean(1), 600, 6000)).max()) - nivel(y); q = dB(np.abs(y).max()) - nivel(y); db = float(np.clip(min(-1 - p, 4 - q), -24, 6)) + db
        else: db += SUBE
        db += sube; k = max(2, int(.003 * SR)); y[:k] *= np.linspace(0, 1, k)[:, None]; k = min(int(ev.get("sale", .08) * SR), len(y) // 2); y[-k:] *= np.linspace(1, 0, k)[:, None] ** 1.5
        x = ev.get("x", .5); p = np.linspace(*(ev.get("mueve") or (x, x)), len(y)); y *= np.stack([np.cos(p * np.pi / 2), np.sin(p * np.pi / 2)], 1) * 2 ** .5; y *= 10 ** ((REF + db - nivel(y)) / 20)
        an = ev.get("ancla", "ini"); o = int(ev["t"] * SR) - (0 if an == "ini" else len(y) if an == "fin" else int(media((y ** 2).mean(1), 480).argmax()))
        if o < 0: y = y[-o:]; o = 0
        k = min(len(y), len(FX) - o)
        if k > 0: FX[o:o + k] += y[:k]
    fx = FX[:n]; V = np.repeat(v[:, None], 2, 1) * 10 ** (1.5 / 20); MU = np.zeros((n, 2)); ha = media(hab.astype("f8"), int(.12 * SR))[:, None]
    if musica:
        so = lee(ffmpeg, musica["archivo"])[int(musica.get("inicio", 0) * SR):][:n]; MU[:len(so)] = so; niv = 10 * np.log10((so ** 2).mean() + 1e-12); MU *= 10 ** ((REF + musica.get("db", -12) - niv) / 20) * 10 ** (-4.5 * ha / 20)
        MU -= .3 * ha * banda(MU, 900, 4500); q = min(int(.3 * SR), n // 2); MU[:q] *= np.linspace(0, 1, q)[:, None]; MU[-q:] *= np.linspace(1, 0, q)[:, None]      # se agacha y le abre lugar a la voz
    y, I, pico = maestro(ffmpeg, V + fx + MU, lufs); r = lambda z: 10 * np.log10((z[hab] ** 2).mean() + 1e-12) if hab.any() else -99
    return y, dict(eventos=len(eventos), por_tipo=usados, provisionales=sorted(B.prov), propios=len(B.propios), lufs=round(I, 1), pico_db=round(pico, 1), efectos_vs_voz=round(r(fx) - r(V), 1), musica_vs_voz=round(r(MU) - r(V), 1) if musica else None)


def mide(ffmpeg, y):
    r = subprocess.run([ffmpeg, "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "ebur128", "-f", "null", "-"], input=y.astype("<f4").tobytes(), capture_output=True).stderr.decode(errors="ignore")
    m = re.findall(r"I:\s+(-?[\d.]+|-inf|nan) LUFS", r); return float(m[-1]) if m and m[-1] not in ("-inf", "nan") else -70.0


def maestro(ffmpeg, y, lufs):
    """Lleva la mezcla a los LUFS pedidos con un limitador suave (techo -2 dB)."""
    I = mide(ffmpeg, y)
    if I <= -69: return y, I, dB(np.abs(y).max())
    for _ in range(3):
        y = y * 10 ** ((lufs - I) / 20); n = 240; m = np.abs(np.pad(y, ((0, -len(y) % n), (0, 0)))).max(1).reshape(-1, n).max(1); m = np.maximum.reduce([np.roll(m, j) for j in (-1, 0, 1)]); g = np.minimum(1, .77 / np.maximum(m, 1e-6)); w = np.hanning(11)[1:-1]
        g = np.convolve(np.pad(g, 4, mode="edge"), w / w.sum(), "valid"); y = np.clip(y * np.interp(np.arange(len(y)), np.arange(len(g)) * n + n / 2, g)[:, None], -.794, .794); I = mide(ffmpeg, y)
        if abs(I - lufs) < .3: break
    return y, I, dB(np.abs(y).max())
