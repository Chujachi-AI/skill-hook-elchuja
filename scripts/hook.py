#!/usr/bin/env python3
"""Edita el arranque de un video vertical a cámara: texto pegado a la voz, transiciones, pantallas animadas y un sonido por evento.
uso: hook.py revisa  config.json                      valida y muestra la línea de tiempo (no renderiza)
     hook.py cuadro  config.json --t 3.2 --salida x.png   cuadro limpio de la toma (para ver dónde cabe el texto o hacer una silueta)
     hook.py hoja    config.json --t 1,2.5,4           hoja con cuadros ya editados
     hook.py muestra config.json --de 0 --dura 5       pedazo con sonido, para aprobar
     hook.py final   config.json                       video completo"""
import argparse, hashlib, json, math, os, pathlib, re, shutil, subprocess, sys, wave
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import sonido
from pantallas import Pantallas, navegador

RAIZ = pathlib.Path(__file__).resolve().parent.parent
W, H, FH = 1080, 1920, 810; Y0 = (H - FH) // 2; BL = 250.0; IZQ, DER = 110, 970            # franja 4:3 y margen seguro de Reels
L, B = 300, 800                                                                              # los dos pesos de la letra
U = 25.0                                                                                     # los tiempos de las animaciones se cuentan en cuadros de 25 por segundo
ZONAS = dict(pecho=(540, 1390, "c"), izquierda=(IZQ, 1400, "i"), derecha=(DER, 1400, "d"), centro=(540, 1030, "c"), arriba=(540, 520, "c"), abajo=(540, 1490, "c"))
TIPOS = ("toma", "chat", "cuadricula", "marca", "editor"); FRAN = ("toma", "chat"); ENCIMA = ("cuadricula", "marca", "editor")
PARTES = dict(cuadricula=(28, 29, 44), marca=(31, 31, 41), editor=(36, 37, 49))                # hasta dónde entra, desde dónde sale y total; en medio se queda quieta
FOTO = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
suave = lambda u: (lambda q: q * q * (3 - 2 * q))(min(1, max(0, u)))
limpia = lambda s: re.sub(r"[^\w%]", "", s.lower())
def falla(m): raise SystemExit("ERROR: " + m)


def busca_ffmpeg():
    f = shutil.which("ffmpeg")
    if f: return f
    try: import imageio_ffmpeg; return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError: falla("falta ffmpeg (Mac: brew install ffmpeg · Windows: winget install Gyan.FFmpeg · o pip install imageio-ffmpeg)")
FF = busca_ffmpeg()


# ---------------------------------------------------------------- leer video
def info(f):
    r = subprocess.run([FF, "-hide_banner", "-i", str(f)], capture_output=True).stderr.decode(errors="ignore"); d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r); v = re.search(r"Video:.*", r)
    return dict(dur=int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]) if d else 0, video=bool(v), audio="Audio:" in r, hdr="hlg" if v and "arib-std-b67" in v[0] else "pq" if v and "smpte2084" in v[0] else None)


def lut_hdr(tipo, trabajo):
    """Los iPhone graban en HDR; aquí se arma la tabla que lo pasa a color normal."""
    f = trabajo / f"hdr2_{tipo}.cube"
    if not f.exists():
        n = 33; g = np.linspace(0, 1, n); b, v, r = np.meshgrid(g, g, g, indexing="ij"); s = np.stack([r, v, b], -1).reshape(-1, 3)
        if tipo == "hlg": a = .17883277; E = np.where(s <= .5, s * s / 3, (np.exp((s - (.5 - a * math.log(4 * a))) / a) + 1 - 4 * a) / 12); D = E * np.maximum(E @ [.2627, .678, .0593], 1e-6)[:, None] ** .2 / .203
        else: p = s ** (1 / 78.84375); D = (np.maximum(p - .8359375, 0) / (18.8515625 - 18.6875 * p)) ** (1 / .1593017578125) * 10000 / 203
        # baja las luces como un televisor (curva BT.2390, de 1000 a 203 nits) sobre el canal más alto: así la piel no se quema ni cambia de tono
        pq = lambda y: ((.8359375 + 18.8515625 * (np.maximum(y, 0) * .0203) ** .1593017578125) / (1 + 18.6875 * (np.maximum(y, 0) * .0203) ** .1593017578125)) ** 78.84375
        ipq = lambda e: (np.maximum(e ** (1 / 78.84375) - .8359375, 0) / (18.8515625 - 18.6875 * e ** (1 / 78.84375))) ** (1 / .1593017578125) / .0203
        m = np.maximum(D.max(1), 1e-6); top = pq(1000 / 203); e = np.minimum(pq(m) / top, 1); mx = pq(1.0) / top; ks = 1.5 * mx - .5; u = np.clip((e - ks) / (1 - ks), 0, 1)
        h = np.where(e < ks, e, (2 * u ** 3 - 3 * u ** 2 + 1) * ks + (u ** 3 - 2 * u ** 2 + u) * (1 - ks) + (-2 * u ** 3 + 3 * u ** 2) * mx); D = D * (ipq(h * top) / m)[:, None]
        D = D @ np.linalg.inv([[.6274, .3293, .0433], [.0691, .9195, .0114], [.0164, .0880, .8956]]).T; D = np.clip(D, 0, 1) ** (1 / 2.4)
        f.write_text(f"LUT_3D_SIZE {n}\n" + "\n".join("%.5f %.5f %.5f" % tuple(q) for q in D) + "\n")
    return f


class Lector:
    """Cuadros seguidos de un video, ya recortados a w×h. Si se acaba, repite el último."""
    def __init__(self, c, f, inicio, fps, w, h, x=.5, y=.5, base=False):
        self.w, self.h, self.g = w, h, None; f = str(f)
        if f.lower().endswith(FOTO):
            im = cv2.imdecode(np.fromfile(f, "u1"), cv2.IMREAD_COLOR); k = max(w / im.shape[1], h / im.shape[0]); im = cv2.resize(im, (max(w, round(im.shape[1] * k)), max(h, round(im.shape[0] * k))), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC); x0, y0 = int((im.shape[1] - w) * x), int((im.shape[0] - h) * y); self.g = im[y0:y0 + h, x0:x0 + w]; self.p = None; return
        vf = [] if base else [f"fps={fps}"] + c.color(f) + [f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos", f"crop={w}:{h}:(iw-ow)*{x}:(ih-oh)*{y}"]
        self.p = subprocess.Popen([FF, "-v", "fatal", "-ss", f"{max(0, inicio):.4f}", "-i", f, "-an", "-vf", ",".join(vf + ["format=bgr24"]), "-f", "rawvideo", "-"], stdout=subprocess.PIPE, cwd=c.trabajo)
    def sig(self):
        if self.p:
            q = self.p.stdout.read(self.w * self.h * 3)
            if len(q) == self.w * self.h * 3: self.g = np.frombuffer(q, "u1").reshape(self.h, self.w, 3)
            elif self.g is None: falla("un clip no tiene cuadros en el segundo pedido; revisa «inicio»")
            else: self.cierra()
        return self.g
    def cierra(self):
        if self.p: self.p.stdout.close(); self.p.terminate(); self.p.wait(); self.p = None


# ---------------------------------------------------------------- letra
class Letra:
    def __init__(self, ligera=None, gruesa=None): self.r = {L: ligera, B: gruesa}; self.f, self.m = {}, {}
    def fuente(self, px, peso):
        if (px, peso) not in self.f:
            f = ImageFont.truetype(str(self.r[peso] or RAIZ / "assets/fuentes/Manrope-Variable.ttf"), px)
            if not self.r[peso]: f.set_variation_by_axes([peso])
            self.f[px, peso] = f
        return self.f[px, peso]
    def mapa(self, t, em, peso):
        """Alfa de la palabra con las letras juntas (-5.5 %)."""
        em = max(8, round(em)); k = (t, em, peso)
        if k not in self.m:
            f = self.fuente(em, peso); xs, x = [], 0.0
            for a, b in zip(t, t[1:] + " "): xs.append(x); x += f.getlength(a + b) - f.getlength(b) - .055 * em
            m = em // 3; im = Image.new("L", (math.ceil(x + .055 * em) + 2 * m, round(1.6 * em)), 0); d = ImageDraw.Draw(im)
            for a, q in zip(t, xs): d.text((m + q, 1.1 * em), a, fill=255, font=f, anchor="ls")
            self.m[k] = (np.asarray(im).astype("f4") / 255, m, 1.1 * em, x + .055 * em)
        return self.m[k]
    def ancho(self, t, em, peso): return self.mapa(t, em, peso)[3]
    def pinta(self, t, x, y, em, peso, y0, h): a, m, b, _ = self.mapa(t, em, peso); return cv2.warpAffine(a, np.float32([[1, 0, x - m], [0, 1, y - b - y0]]), (W, h), flags=cv2.INTER_LINEAR)


def corre(m, dx, dy=0): return cv2.warpAffine(m, np.float32([[1, 0, dx], [0, 1, dy]]), (m.shape[1], m.shape[0]))
def luz(img, a):
    """Palabra encendida: borde azul y rojo, halo, estela y rayas de pantalla."""
    g = lambda m, s, **k: cv2.GaussianBlur(m, (0, 0), s, **k); s = g(a, 1.7); c = np.dstack([corre(s, -5), s, corre(s, 5)]); h = g(c, 6) * .5 + g(c, 18) * .32 + corre(g(c, 22, sigmaY=.8), 16) * .35
    r = np.ones(a.shape[1], "f4"); r[np.arange(a.shape[1]) % 5 < 1.6] = .74; q = np.clip(1 - (1 - np.clip(c, 0, 1)) * (1 - np.clip(h, 0, .85)), 0, 1) * r[None, :, None]; return img + np.maximum(255 - img, 0) * q


# ---------------------------------------------------------------- config
class Config:
    def __init__(self, ruta):
        self.ruta = pathlib.Path(ruta).resolve()
        if not self.ruta.is_file(): falla(f"no existe {self.ruta}")
        try: self.d = d = json.loads(self.ruta.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as e: falla(f"el config no es JSON válido: {e}")
        self.dir = self.ruta.parent; self.trabajo = self.dir / d.get("trabajo", "_trabajo"); self.trabajo.mkdir(exist_ok=True); self.avisos = []; self.fps = float(d.get("fps", 30)); self.est = d.get("estilo", {}); self.hdr = {}
        self.video = self.archivo(d.get("video") or falla("falta «video»")); self.salida = self.dir / d.get("salida", "hook.mp4"); self.cara = self.est.get("cara", [540, 700])
        if self.salida.resolve() == self.video: falla("«salida» no puede ser el mismo archivo que «video»")
        self.letra = Letra(*[self.archivo(self.est[k]) if self.est.get(k) else None for k in ("fuente_ligera", "fuente_gruesa")]); self.base(); self.palabras = self.lee_palabras(); self.escenas = [self.escena(dict(e), k) for k, e in enumerate(sorted(d.get("escenas", []), key=lambda e: e["de"]))]; self.textos = []; self.nb = 0
        fuera = [e["tipo"] for e in self.escenas if e["tipo"] != "toma"]
        if fuera and not navegador(): self.avisos.append(f"no hay Chrome ni Edge: se omiten las pantallas ({', '.join(fuera)}); el texto, las tomas y el sonido siguen igual"); self.escenas = [e for e in self.escenas if e["tipo"] == "toma"]
        for a, b in zip(self.escenas, self.escenas[1:]):
            if b["de"] < a["a"] - 1e-6: falla(f"las escenas «{a['tipo']}» ({a['de']}–{a['a']}) y «{b['tipo']}» ({b['de']}) se enciman")
        for e in self.escenas:
            if e["tipo"] in FRAN and e["entra"] == "cierre" and any(q["a"] > e["de"] - .4 and q["de"] < e["de"] for q in self.escenas): self.avisos.append(f"«cierre» en {e['de']} necesita 0.4 s de cámara antes; se usará corte"); e["entra"] = "corte"
        for t in sorted(d.get("textos", []), key=lambda t: t["de"]): self.textos.append(self.texto(t))
        for e in self.escenas:
            if e["tipo"] in FRAN and e["entra"] == "cierre":
                for t in self.textos:                                                       # la letra sale justo cuando la imagen empieza a cerrarse
                    if t["de"] < e["de"] and t["a"] > e["de"] - 9 / U:
                        if max(p["s"] for p in t["p"]) < e["de"] - 9 / U - .1: t["a"] = e["de"] - 9 / U
                        else: self.avisos.append(f"el texto de {t['de']} s sigue en pantalla cuando se cierra la franja ({e['de'] - 9 / U:.2f} s)")
        self.zoom = self.zooms()
    def archivo(self, f):
        p = pathlib.Path(f).expanduser(); p = (p if p.is_absolute() else self.dir / p).resolve()
        if not p.is_file(): falla(f"no encuentro el archivo {p}")
        return p
    def color(self, f):
        if f not in self.hdr: self.hdr[f] = info(f)["hdr"]
        t = self.hdr[f]; return [] if not t else ["scale=in_color_matrix=bt2020:out_range=pc", "format=gbrp10le", f"lut3d=file={lut_hdr(t, self.trabajo).name}", "setparams=color_primaries=bt709:color_trc=bt709"]
    def base(self):
        """Copia de trabajo: vertical 1080×1920, cuadros parejos y solo los tramos elegidos. El original no se toca."""
        i = info(self.video); tr = self.d.get("tramos") or [[0, i["dur"]]]
        if not i["video"]: falla("«video» no tiene imagen")
        if not i["audio"]: falla("«video» no tiene audio y todo el montaje se mide contra la voz")
        for a, b in tr:
            if not 0 <= a < b <= i["dur"] + .1: falla(f"el tramo [{a}, {b}] se sale del video ({i['dur']:.2f} s)")
        enc = self.d.get("encuadre", [.5, .5]); k = hashlib.md5(repr(("v2", str(self.video), self.video.stat().st_mtime, tr, self.fps, enc)).encode()).hexdigest()[:10]; self.mp4, self.wav = self.trabajo / f"base_{k}.mp4", self.trabajo / f"base_{k}.wav"; self.cortes = [round(float(x), 3) for x in np.cumsum([b - a for a, b in tr])[:-1]]
        if not (self.mp4.exists() and self.wav.exists()):
            print("preparando la copia de trabajo…", flush=True); col = ",".join(self.color(str(self.video)) + [f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos", f"crop={W}:{H}:(iw-ow)*{enc[0]}:(ih-oh)*{enc[1]}", "setsar=1", "format=yuv420p"]); F = []
            for n, (a, b) in enumerate(tr): F += [f"[0:v]trim={a}:{b},setpts=PTS-STARTPTS,fps={self.fps},{col}[v{n}]", f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,aresample=48000:async=1:first_pts=0,aformat=channel_layouts=mono,afade=t=in:d=0.008,afade=t=out:st={max(0, b - a - .008):.4f}:d=0.008[a{n}]"]
            F.append("".join(f"[v{n}][a{n}]" for n in range(len(tr))) + f"concat=n={len(tr)}:v=1:a=1[v][a]"); tmp = self.trabajo / "parcial.mp4"; tw = self.trabajo / "parcial.wav"
            r = subprocess.run([FF, "-v", "error", "-y", "-i", str(self.video), "-filter_complex", ";".join(F), "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "13", "-g", str(int(self.fps)), "-bf", "0", "-r", str(self.fps), str(tmp), "-map", "[a]", "-c:a", "pcm_s16le", str(tw)], cwd=self.trabajo, capture_output=True)
            if r.returncode: falla("ffmpeg no pudo preparar el video: " + r.stderr.decode(errors="ignore")[-600:])
            os.replace(tmp, self.mp4); os.replace(tw, self.wav)
        w = wave.open(str(self.wav)); self.voz = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype("f8") / 32768; w.close(); self.dur = min(info(self.mp4)["dur"], float(self.d.get("hasta", 1e9))); self.N = int(self.dur * self.fps + 1e-6)
    def lee_palabras(self):
        p = self.d.get("palabras")
        if not p: return []
        p = p if isinstance(p, list) else json.loads(self.archivo(p).read_text(encoding="utf-8-sig")); return [(q["t"], float(q["i"])) if isinstance(q, dict) else (q[0], float(q[1])) for q in p]
    def tiempos(self, toks, de, a, donde):
        """Le pone segundo a cada palabra: con «@», de la transcripción o, si no hay, repartidas."""
        R = []; it = None
        for n, t in enumerate(toks):
            m = re.fullmatch(r"(.+)@([\d.]+)", t); t, s = (m[1], float(m[2])) if m else (t, None); cambia = t.lstrip("-*~").startswith("="); w = limpia(t)
            if s is None and self.palabras:
                if it is None:
                    it = next((k for k, q in enumerate(self.palabras) if q[1] >= de - .35 and (cambia or limpia(q[0]) == w)), None)
                    if it is None: falla(f"{donde}: no encontré «{t}» en las palabras a partir de {de} s")
                if it >= len(self.palabras): falla(f"{donde}: ya no hay más palabras en la transcripción para «{t}»")
                o, s = self.palabras[it]
                if not cambia and limpia(o) != w: falla(f"{donde}: escribiste «{t}» pero en {s} s se oye «{o}». Corrígelo, sáltala con «-{o}» o cámbiala con «={t}»")
                it += 1
            elif s is not None and it is not None: it += 1
            elif s is None: s = de + (a - de) * .75 * n / max(1, len(toks)); "x" in R or self.avisos.append(f"{donde}: sin transcripción ni «@»; reparto las palabras y no van pegadas a la voz") if n == 0 else None
            if s >= a: falla(f"{donde}: «{t}» suena en {s} s, después de que se quita ({a} s)")
            R.append((t, max(s, de)))
        return R
    def escena(self, e, k):
        t = e.get("tipo"); d = f"escena {k + 1} ({t})"
        if t not in TIPOS: falla(f"{d}: tipo desconocido; usa {', '.join(TIPOS)}")
        if not 0 <= e["de"] < e["a"]: falla(f"{d}: «a» debe ir después de «de»")
        if e["de"] >= self.dur: falla(f"{d}: empieza después del final ({self.dur:.2f} s)")
        if e["a"] > self.dur: self.avisos.append(f"{d}: se recorta al final del video"); e["a"] = self.dur
        e["dur"] = e["a"] - e["de"]
        if t in FRAN: e.setdefault("entra", "circulo" if t == "chat" else "corte"); e["entra"] in ("corte", "cierre", "circulo") or falla(f"{d}: «entra» es corte, cierre o circulo")
        if t == "toma":
            f = e["archivo"] = self.archivo(e.get("archivo") or falla(f"{d}: falta «archivo»"))
            if f.suffix.lower() not in FOTO and info(f)["dur"] - e.get("inicio", 0) < e["dur"] - .05: self.avisos.append(f"{d}: el clip se acaba antes; se congela su último cuadro")
            if e.get("silueta"): e["silueta"] = self.archivo(e["silueta"])
        if t in PARTES and e["dur"] < PARTES[t][2] / U * .6: self.avisos.append(f"{d}: dura {e['dur']:.1f} s; se ve mejor con {PARTES[t][2] / U:.1f} s o más")
        if t == "cuadricula": e["imagenes"] = [self.archivo(f) for f in e.get("imagenes", [])] or falla(f"{d}: faltan «imagenes»"); len(e["imagenes"]) >= 9 or self.avisos.append(f"{d}: hay {len(e['imagenes'])} imágenes para 9 cuadros; se repiten")
        if t == "marca":
            if not (e.get("tarjetas") or e.get("dibujo")): falla(f"{d}: pon «tarjetas» o «dibujo»")
            for j in e.get("tarjetas", []): any(j.get(q) for q in ("texto", "colores", "imagen")) or falla(f"{d}: cada tarjeta lleva «texto», «colores» o «imagen»")
        if t == "chat":
            if not e.get("frase"): falla(f"{d}: falta «frase»")
            e["modo"] = e.get("modo", "tecleo"); s, D = e["de"], e["dur"]; e["clic"] = e.get("clic", s + D * 22 / 128); e["enviar"] = e.get("enviar", s + D * 83 / 128); tk = e["frase"].split()
            if any("@" in q for q in tk) or e["modo"] == "dictado" and self.palabras: P = self.tiempos(tk, e["clic"], e["enviar"], d)
            else: x0 = e["clic"] + .3; x1 = e["enviar"] - .35; P = [(w, x0 + (x1 - x0) * n / len(tk)) for n, w in enumerate(tk)]
            e["pal"] = [(w.lstrip("="), s) for w, s in P]; e["frase"] = " ".join(w for w, _ in e["pal"]); q = [s, e["clic"], e["pal"][0][1], e["enviar"], e["a"]]; e["anc"] = q
            if any(b - a < .08 for a, b in zip(q, q[1:])): falla(f"{d}: el orden debe ser de < clic < primera palabra < enviar < a, y quedó {[round(v, 2) for v in q]}")
        return e
    def texto(self, t):
        d = f"texto en {t['de']} s"; z = t.get("zona") or next(("centro" for e in self.escenas if e["tipo"] == "toma" and e["de"] - .05 <= t["de"] < e["a"]), "pecho"); z in ZONAS or falla(f"{d}: zona desconocida; usa {', '.join(ZONAS)}"); x, y, al = ZONAS[z]; x, y, al = t.get("x", x), t.get("y", y), t.get("alinea", al)
        filas = [r.split() for r in t["t"].split("/") if r.strip()]; toks = [w for r in filas for w in r]; P = iter(self.tiempos(toks, t["de"], t["a"], d)); cambia = t.get("modo") == "cambia"; M = []
        for r in filas:
            ws = []
            for _ in r:
                w, s = next(P)
                if w[0] == "-": continue
                est = "h" if w[0] == "~" else None; pe = B if w[0] in "*~" else L; ws.append((w.lstrip("*~").lstrip("="), s, pe, est))
            if ws: M.append(((72 if cambia else 158 if all(q[2] == B for q in ws) else 128 if any(q[2] == B for q in ws) else 84) * t.get("tam", 1), ws))
        if not M: falla(f"{d}: no quedó ninguna palabra")
        an = lambda ws, em: [self.letra.ancho(w[0], em, w[2]) for w in ws]; tope = DER - IZQ; aire = t.get("aire", .07 if len(M) > 2 else .02); M = [(em * min(1, tope / (sum(an(ws, em)) + .2 * em * (len(ws) - 1))), ws) for em, ws in M]; ys = [0]; R = []
        for (e0, _), (e1, _) in zip(M, M[1:]): ys.append(ys[-1] + (.76 + aire) * e1 - .075 * min(e0, e1))      # renglones encimados
        for k, (em, ws) in enumerate(M):
            A = an(ws, em); tot = sum(A) + .2 * em * (len(ws) - 1); q = x - (0 if al == "i" else tot / 2 if al == "c" else tot)
            for w, a in zip(ws, A): R.append(dict(t=w[0], s=w[1], peso=w[2], est=w[3] or ("g" if em >= 125 and w[2] == B else "n"), x=x - (0 if al == "i" else a / 2 if al == "c" else a) if cambia else q, y=y if cambia else y - ys[-1] + ys[k], em=em, fila=k, solo=cambia, an=a)); q += a + .2 * em
        if min(p["x"] for p in R) < 40 or max(p["x"] + p["an"] for p in R) > W - 40: self.avisos.append(f"{d}: se acerca mucho a la orilla")
        return dict(de=t["de"], a=t["a"], p=R)
    def zooms(self):
        """El encuadre cambia solo en cortes: los de «tramos», los que pidas en «zoom» y cuando se regresa a cámara."""
        libre = lambda s: not any(e["de"] <= s < e["a"] for e in self.escenas if e["tipo"] in FRAN)
        if "zoom" in self.d: Z = sorted((float(a), float(b)) for a, b in self.d["zoom"])
        else: Z = [(s, 1.07 if k % 2 == 0 else 1.0) for k, s in enumerate(s for s in self.cortes if libre(s))]
        return [(0.0, 1.0)] + [z for z in Z if z[0] > 0] if not Z or Z[0][0] > 0 else Z
    def en(self, t, tipos=TIPOS): return next((e for e in self.escenas if e["tipo"] in tipos and e["de"] <= t + 1e-6 < e["a"]), None)
    def local(self, e, t):
        """Segundo real → tiempo local de la animación."""
        s = t - e["de"]
        if e["tipo"] == "chat": return float(np.interp(t, e["anc"], [0, 22, 32, 83, 128]))
        ent, sal, tot = PARTES[e["tipo"]]; k, D = s * U, e["dur"] * U
        if D <= tot: return k * tot / D
        return k if k < ent else max(ent if k < D - (tot - sal) else sal, tot - (D - k))
    def real(self, e, k):
        if e["tipo"] == "chat": return float(np.interp(k, [0, 22, 32, 83, 128], e["anc"]))
        ent, sal, tot = PARTES[e["tipo"]]; D = e["dur"] * U; return e["de"] + (k * D / tot if D <= tot else k if k <= ent else D - (tot - k)) / U


# ---------------------------------------------------------------- eventos de sonido: salen de las mismas listas que la imagen
def eventos(c):
    E = []; pon = lambda t, tipo, db=0, que="", **k: E.append(dict(t=max(0, t), tipo=tipo, db=db, que=que, **k)); fuertes = [p["s"] for t in c.textos for p in t["p"] if p["est"] in "gh"]
    pon(0, "grave", 1, "arranque")
    for n, t in enumerate(c.textos):
        ya = False
        for q, p in enumerate(t["p"]):
            x = min(.85, max(.15, (p["x"] + p["an"] / 2) / W)); pon(p["s"], "texto", 0, p["t"], x=x, fam=(n, q + n), max=.45)
            if p["est"] in "gh" and not ya: ya = True; pon(p["s"], "golpe", -1, p["t"]); pon(p["s"], "barrido", -6, p["t"], x=x, max=.6)
            elif q == 0: pon(p["s"], "aire", -9, p["t"], x=x, max=.6, ancla="pico")
            if p["est"] == "h": pon(p["s"], "brillo", -7, p["t"] + " se enciende", x=x)
    for n, (s, z) in enumerate(c.zoom[1:]):
        if not c.en(s, FRAN): pon(s, "aire", -6, "cambia el encuadre", ancla="pico")
    for n, e in enumerate(c.escenas):
        a, b, t = e["de"], e["a"], e["tipo"]; R = lambda k: c.real(e, k); doble = any(abs(s - a) < .12 for s in fuertes)
        if t in FRAN:
            pon(a, "aire", -5, "aire de corte", ancla="pico", mueve=(.2, .8) if n % 2 else (.8, .2))
            if e["entra"] == "cierre": pon(a, "succion", 1, "se cierra la franja", ancla="fin", sale=.01); pon(a, "camara", 1, "silueta"); pon(a + .08, "grave", 2, "entra la toma", max=.9)
            elif e["entra"] == "circulo": pon(a + .08, "subida", -6, "se abre el círculo", ancla="fin"); pon(a + .04, "grave", 1, "se abre el círculo", max=.9)
            elif not doble: pon(a, "golpe", 0, "corte"); pon(a, "corte", -4, "corte", x=.3 + .4 * (n % 2))
        sigue = any(abs(q["de"] - b) < .05 for q in c.escenas)
        if t in FRAN and not sigue and b < c.dur - .1: pon(b, "aire", -5, "regresa a cámara", ancla="pico"); pon(b, "golpe", -2, "regresa a cámara")
        if t == "chat":
            pon(e["clic"], "clic", 0, "clic", x=.6); [pon(R(k), "aire", -5, "se mueve la cámara", ancla="pico", mueve=m, max=.8) for k, m in ((9, (.5, .35)), (19, (.3, .7)), (31, (.7, .3)), (80, (.3, .75)), (96, (.7, .3)), (105, (.3, .7)), (116, (.6, .5)))]
            for q, (w, s) in enumerate(e["pal"]):
                if e["modo"] == "dictado": pon(s, "tecla", -4, w, x=.35 + .3 * (q % 2))
                else: fin = e["pal"][q + 1][1] if q + 1 < len(e["pal"]) else e["enviar"] - .2; m = max(1, min(len(w) // 2, int((fin - s) / .07))); [pon(s + (fin - s) * .85 * j / m, "tecla", -6, w, x=.35 + .3 * ((q + j) % 2), max=.2) for j in range(m)]
            pon(e["enviar"], "clic", 0, "enviar", x=.75); pon(e["enviar"] + .04, "barrido", -3, "sube el mensaje", x=.7); pon(R(86), "brillo", -4, "contesta"); pon(R(98), "pieza", -6, "entra el resultado", x=.7); [pon(R(88 + 6 * k + 7), "pieza", -5, "palomita", x=.35) for k in range(1, min(4, len(e.get("respuesta", RESP))))]; [pon(R(k), "clic", -11, "se traza", x=.55 + .1 * (j % 4), max=.12) for j, k in enumerate(range(102, 116, 2))]; pon(R(121), "grave", -3, "asienta la ventana", max=.8)
        if t == "cuadricula":
            pon(R(1), "aire", -6, "líneas", ancla="pico", mueve=(.2, .8), max=.6); O = [0, 8, 2, 6, 3, 5, 7, 1, 4]; [pon(R(5 + 2 * q), "pieza", -3, "entra una imagen", x=.2 + .3 * (k % 3), max=.25) for q, k in enumerate(O)]; [pon(R(29 + 1.35 * q), "clic", -8, "sale una imagen", x=.2 + .3 * (k % 3), max=.2) for q, k in enumerate(O)]; pon(R(36), "aire", -6, "se abre la cuadrícula", ancla="pico", mueve=(.7, .3))
        if t == "marca":
            if e.get("dibujo"): [pon(R(k), "pieza", -8, "punto del trazo", x=x, max=.2) for k, x in ((5, .35), (9, .6), (13, .45), (17, .55))]; pon(R(22), "brillo", -8, "se rellena"); pon(R(22), "grave", -4, "se rellena", max=.7)
            [pon(R(11 + 4 * k), "barrido", -6, "entra una tarjeta", ancla="pico", mueve=(.95, .75) if k % 2 else (.05, .25), max=.6) for k in range(min(5, len(e.get("tarjetas", []))))]; pon(R(35), "aire", -4, "salen las piezas", ancla="pico", mueve=(.5, .9))
        if t == "editor":
            pon(R(7), "aire", -3, "se aleja al editor", ancla="pico"); pon(R(16), "grave", -2, "asienta el editor", max=.8); [pon(R(k), q, db, w, max=.3) for k, q, db, w in ((12, "clic", -1, "corta el clip"), (16, "clic", -5, "elige el pedazo"), (21, "tecla", -3, "borra el pedazo"), (29, "pieza", -4, "junta los clips"))]; pon(R(42), "aire", -4, "regresa a la toma", ancla="pico")
    return [e for e in E if e["t"] < c.dur]


# ---------------------------------------------------------------- imagen
RESP = ["Va, lo hago contigo:", "Ordenar las ideas", "Armar el plan", "Dejarlo listo"]
DIAM = [.05, .15, .29, .52, .89, 1.35, 2.0, 2.6]
def zoom(f, s, cx, cy): return f if abs(s - 1) < 1e-3 else cv2.warpAffine(f, np.float32([[s, 0, cx * (1 - s)], [0, s, cy * (1 - s)]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


class Montaje:
    def __init__(self, c, de=0.0, muestras=3):
        self.c, self.M = c, muestras; self.i = int(round(de * c.fps)); self.b = Lector(c, c.mp4, max(0, (self.i - .25) / c.fps), c.fps, W, H, base=True); self.tm = {}; self.prev = None; self.foto = {}; self.pan = None; self.yx = np.mgrid[0:H, 0:W].astype("f4"); P = [e for e in c.escenas if e["tipo"] != "toma"]
        if P: self.idx = {id(e): k for k, e in enumerate(P)}; self.pan = Pantallas(self.datos(P))
        e = c.en(de, FRAN); n = self.i - max(0, int(round(e["de"] * c.fps)) - 1) if e and e["entra"] == "circulo" and de - e["de"] < .32 else 0      # si se empieza a media apertura, hace falta el cuadro de antes
        if n > 0: self.b.cierra(); self.i -= n; self.b = Lector(c, c.mp4, max(0, (self.i - .25) / c.fps), c.fps, W, H, base=True); [self.cuadro() for _ in range(n)]
    def datos(self, P):
        c = self.c; es = c.est; R = []; uri = lambda f: pathlib.Path(f).resolve().as_uri(); v = c.voz; n = len(v) // 960; vz = np.sqrt((v[:n * 960].reshape(-1, 960) ** 2).mean(1)); vz = np.clip(vz / max(1e-6, np.percentile(vz, 97)), 0, 1) ** .6 if n else np.zeros(1)
        for e in P:
            q = dict(tipo=e["tipo"])
            if e["tipo"] == "chat":
                r = e.get("resultado", {}); T = [s for _, s in e["pal"]] + [e["enviar"] - .2]
                q.update(saludo=e.get("saludo", "Hola"), ayuda=e.get("ayuda", "¿En qué te ayudo?"), frase=e["frase"], modo=e["modo"], clic=e["clic"], respuesta=e.get("respuesta", RESP), titulo=r.get("titulo", "Tu plan"), imagen=uri(c.archivo(r["imagen"])) if r.get("imagen") else None, palabras=[[w, c.local(e, s), (c.local(e, max(s + .05, T[k + 1])) - c.local(e, s)) * .85] for k, (w, s) in enumerate(e["pal"])])
            if e["tipo"] == "cuadricula": q["imagenes"] = [uri(f) for f in e["imagenes"]]
            if e["tipo"] == "marca": q.update(tarjetas=[dict(j, imagen=uri(c.archivo(j["imagen"]))) if j.get("imagen") else j for j in e.get("tarjetas", [])], svg=c.archivo(e["dibujo"]).read_text(encoding="utf-8-sig") if e.get("dibujo") else None, color=e.get("color_dibujo", "#ffffff"), dibujo_x=e.get("dibujo_x", 540), dibujo_y=e.get("dibujo_y", 1160))
            if e["tipo"] == "editor":
                S = np.linspace(.03, .9, 6) * c.dur; q["miniaturas"] = []
                for k, s in enumerate(S): f = c.trabajo / f"mini_{c.mp4.stem}_{k}.jpg"; f.exists() or self.guarda(f, cv2.resize(self.base_en(s)[420:1300], (330, 269), interpolation=cv2.INTER_AREA)); q["miniaturas"].append(uri(f))
                N = [max(t["p"], key=lambda p: p["em"] + (p["peso"] == B) * 50)["t"] for t in c.textos if t["de"] < e["de"]][-3:]; D = next((max(t["p"], key=lambda p: p["em"])["t"] for t in c.textos if e["de"] <= t["de"] < e["a"]), ""); q.update(proyecto=e.get("proyecto", "Mi video"), etiquetas=e.get("etiquetas") or [""] * (3 - len(N)) + N + [D], de=e["de"], zoom0=1.07 if any(o["tipo"] == "marca" and abs(o["a"] - e["de"]) < .05 for o in c.escenas) else 1); q["etiquetas"] = (list(q["etiquetas"]) + [""] * 4)[:4]
            R.append(q)
        return dict(acento=es.get("acento", "#2f6bff"), oscuro=es.get("oscuro", "#15171c"), papel=es.get("papel", "#f4f4f2"), voz=[round(float(x), 3) for x in vz], escenas=R)
    @staticmethod
    def guarda(f, im): cv2.imencode(pathlib.Path(f).suffix, im)[1].tofile(str(f))
    def base_en(self, s): r = Lector(self.c, self.c.mp4, max(0, (int(s * self.c.fps) - .25) / self.c.fps), self.c.fps, W, H, base=True); g = r.sig().copy(); r.cierra(); return g
    def camara(self, f, t):
        """Zoom por corte, y cada plano entra apenas más cerca y se asienta."""
        c = self.c; q = [z for z in c.zoom if z[0] <= t + 1e-6][-1]; ini = max([q[0]] + [e["a"] for e in c.escenas if e["tipo"] in FRAN and e["a"] <= t + 1e-6]); s = q[1] * (1 + .05 * (1 - min(1, (t - ini) * U / 8 + .12)) ** 3 * (ini > 0)); return zoom(f, s, c.cara[0], c.cara[1])
    def baja(self): return max(0, 1010 - self.c.cara[1])
    def franja(self, f, u):
        f = cv2.warpAffine(f, np.float32([[1, 0, 0], [0, 1, self.baja() * u]]), (W, H), borderMode=cv2.BORDER_REPLICATE); q = int(round(Y0 * u)); f[:q] = 0; f[H - q:] = 0; return f
    def toma(self, e, t, i):
        c = self.c; k = id(e); s = t - e["de"]
        if k not in self.tm: self.tm[k] = Lector(c, e["archivo"], e.get("inicio", 0) + s, c.fps, W, FH, e.get("x", .5), e.get("y", .5)), i
        f = self.tm[k][0].sig(); u = 1.03 + .04 * s / e["dur"] + .07 * (1 - min(1, (s * U + 1) / 7)) ** 3; f = cv2.warpAffine(f, np.float32([[u, 0, W / 2 * (1 - u)], [0, u, FH / 2 * (1 - u)]]), (W, FH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype("f4") * e.get("luz", .6)
        if e["entra"] == "cierre" and s < .16 - 1e-6:
            if e.get("silueta"):
                if k not in self.foto: g = self.camara(self.base_en(e["de"] - 1 / c.fps), e["de"] - 1 / c.fps); m = cv2.imdecode(np.fromfile(str(e["silueta"]), "u1"), cv2.IMREAD_UNCHANGED); m = m[..., 3] if m.ndim == 3 and m.shape[2] == 4 and m[..., 3].min() < 250 else m if m.ndim == 2 else m[..., 0]; m = self.camara(cv2.resize(m, (W, H)), e["de"] - 1 / c.fps); self.foto[k] = self.franja(g, 1)[Y0:Y0 + FH].astype("f4"), self.franja(m, 1)[Y0:Y0 + FH, :, None].astype("f4") / 255
                g, m = self.foto[k]; f = f * (1 - m) + (g if s < .08 - 1e-6 else np.full_like(g, BL)) * m
            else: f = f + (255 - f) * .85 * (1 - s / .16)
        o = np.zeros((H, W, 3), "f4"); o[Y0:Y0 + FH] = f; return o
    def pantalla(self, e, t): c = self.c; return self.pan.cuadro(self.idx[id(e)], [(c.local(e, min(e["a"] - 1e-4, t + .017 * s / self.M)), t + .017 * s / self.M) for s in range(self.M)])
    def textos(self, o, t):
        for e in self.c.textos:
            if e["de"] <= t + 1e-6 < e["a"]: o = self.escribe(o, e, t)
        return o
    def escribe(self, o, e, t):
        """Cada palabra nace ya blanca con su sonido, sube a su renglón en 8 cuadros y el renglón de abajo recorta al de arriba."""
        t += 1e-6; V = [p for p in e["p"] if p["s"] <= t]; V = V[-1:] if V and V[-1]["solo"] else V
        if not V: return o
        cam = not self.c.en(t, FRAN); y0 = int(max(0, min(p["y"] - p["em"] for p in V) - 110)); h = int(min(H, max(p["y"] + .4 * p["em"] for p in V) + 130)) - y0; al, hal = np.zeros((h, W), "f4"), np.zeros((h, W), "f4"); g = lambda m, s: cv2.GaussianBlur(m, (0, 0), s)
        for p in sorted(V, key=lambda p: p["fila"]):
            d = (t - p["s"]) * U; dy = 26 * (1 - min(1, d / 7)) ** 3 * min(1.3, p["em"] / 90); a = self.c.letra.pinta(p["t"], p["x"], p["y"] + dy, p["em"], p["peso"], y0, h)
            if p["fila"]: r = max(3, int(p["em"] * .03)); m = 1 - cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1,) * 2)); al *= m; hal *= m
            if p["est"] == "h": hal = np.maximum(hal, a)
            else: al = np.maximum(al, a * ((.3, .6)[int(d)] if p["est"] == "g" and d < 2 else 1))
        o = o.astype("f4"); q = o[y0:y0 + h]
        if hal.any(): q = luz(q * (1 - np.clip(g(hal, 26) * 1.1, 0, .55))[..., None] if cam else q, hal)
        if al.any(): s = corre(g(al, 9), 0, 5) * (.62 if cam else .5); s = 1 - (1 - s) * (1 - np.clip(g(al, 30) * .9, 0, .5)) if cam else s; q = q * (1 - s)[..., None]; q = q * (1 - al[..., None]) + BL * al[..., None]
        o[y0:y0 + h] = q; return o
    def cuadro(self):
        """El siguiente cuadro del video, ya editado."""
        c, i = self.c, self.i; t = i / c.fps; b = self.b.sig(); e = c.en(t); listo = False
        if e and e["tipo"] in FRAN:
            if e["tipo"] == "toma": o = self.toma(e, t, i)
            else: o = self.pantalla(e, t)[0]
            n = int((t - e["de"]) * U + 1e-6)
            if e["entra"] == "circulo" and n < 8 and self.prev is not None: m = np.clip(DIAM[n] * W / 2 - np.hypot(self.yx[1] - W / 2, self.yx[0] - H / 2) + .5, 0, 1)[..., None]; o = self.prev * (1 - m) + o * m
            else: self.prev = None if n >= 8 else self.prev
        else:
            f = self.camara(b, t); p = next((q for q in c.escenas if q["tipo"] in FRAN and q["entra"] == "cierre" and 0 < q["de"] - t <= 9 / U), None)
            if p: f = self.franja(f.copy(), suave((t - p["de"]) * U / 9 + 1 + 1 / 9))
            if e:
                col, al, hs = self.pantalla(e, t)
                if e["tipo"] == "editor": f = self.textos(f, t); listo = True                      # aquí la letra va dentro del video y se aleja con él
                f = f.astype("f4")
                if not all(abs(x) < .5 and abs(y) < .5 and abs(w - W) < .5 for x, y, w in hs):
                    o, m = np.zeros((H, W, 3), "f4"), np.zeros((H, W), "f4"); g = cv2.resize(f, None, fx=.6, fy=.6, interpolation=cv2.INTER_AREA) if hs[0][2] < 720 else f; uno = np.ones(g.shape[:2], "f4")
                    for x, y, w in hs: k = w / g.shape[1]; Q = np.float32([[k, 0, x], [0, k, y]]); o += cv2.warpAffine(g, Q, (W, H)) / len(hs); m += cv2.warpAffine(uno, Q, (W, H)) / len(hs)
                    f = o
                    if e["tipo"] == "editor": al = al * (1 - m[..., None]); col = col * (1 - m[..., None])
                o = f * (1 - al) + col
            else: o = f.astype("f4") if f.dtype != np.float32 else f
        if e is None or e["tipo"] not in FRAN or t + 1 / c.fps >= e["a"] - 1e-6: self.guardado = o
        sig = c.en((i + 1) / c.fps)
        if not listo: o = self.textos(o, t)
        if sig is not None and sig is not e and sig["tipo"] in FRAN and sig["entra"] == "circulo": self.prev = self.guardado.copy()
        self.i += 1; return np.clip(o + .5, 0, 255).astype("u1")
    def cierra(self):
        self.b.cierra(); [r[0].cierra() for r in self.tm.values()]
        if self.pan: self.pan.cierra()


# ---------------------------------------------------------------- comandos
def render(c, de, a, salida, muestras):
    m = c.d.get("musica"); m = dict(m, archivo=str(c.archivo(m["archivo"]))) if m else None; EV = eventos(c); car = c.d.get("sonidos"); car = str((c.dir / car).resolve()) if car else None
    if car and not os.path.isdir(car): falla(f"no existe la carpeta de sonidos {car}")
    y, rep = sonido.mezcla(FF, c.voz, EV, c.N / c.fps, car, m, c.d.get("lufs", -14), c.d.get("efectos_db", 0)); n0, n1 = int(round(de * c.fps)), min(c.N, int(round(a * c.fps))); wav = c.trabajo / "mezcla.wav"; q = (y[int(n0 / c.fps * 48000):int(n1 / c.fps * 48000)] * 32767).astype("<i2"); w = wave.open(str(wav), "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000); w.writeframes(q.tobytes()); w.close()
    M = Montaje(c, de, muestras); tmp = c.trabajo / ("parcial_" + salida.name); p = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(c.fps), "-i", "-", "-i", str(wav), "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-shortest", str(tmp)], stdin=subprocess.PIPE)
    try:
        for k in range(n1 - n0):
            p.stdin.write(M.cuadro().tobytes())
            if k % int(c.fps) == 0: print(f"  {k}/{n1 - n0} cuadros", flush=True)
    finally: M.cierra(); p.stdin.close(); r = p.wait()
    if r: falla("ffmpeg no pudo guardar el video")
    os.replace(tmp, salida); print(f"listo: {salida}  ({(n1 - n0) / c.fps:.2f} s)"); print(f"sonido: {rep['eventos']} eventos · {rep['lufs']} LUFS · pico {rep['pico_db']} dB · efectos contra la voz {rep['efectos_vs_voz']:+} dB" + (f" · música {rep['musica_vs_voz']:+} dB" if m else ""))
    if rep["provisionales"]: print("sonidos PROVISIONALES hechos por código:", ", ".join(rep["provisionales"]), "→ pon los tuyos en la carpeta «sonidos»")


def main():
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding="utf-8", errors="replace") if hasattr(s, "reconfigure") else None
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("que", choices=["revisa", "cuadro", "hoja", "muestra", "final"]); ap.add_argument("config"); ap.add_argument("--t", default="0"); ap.add_argument("--de", type=float, default=0); ap.add_argument("--dura", type=float, default=5); ap.add_argument("--salida"); ap.add_argument("--muestras", type=int, default=4, help="desenfoque de movimiento de las pantallas (1 = rápido)"); z = ap.parse_args(); c = Config(z.config); T = [float(v) for v in z.t.split(",")]
    for a in c.avisos: print("aviso:", a)
    if z.que == "revisa":
        E = eventos(c); print(f"{c.dur:.2f} s a {c.fps:g} cuadros · {len(c.textos)} textos · {len(c.escenas)} escenas · {len(E)} sonidos ({len(E) / c.dur * 60:.0f} por minuto)")
        for s, l in sorted([(e["de"], f"{e['de']:6.2f}–{e['a']:<6.2f} [{e['tipo']}]" + (f" entra: {e['entra']}" if "entra" in e else "")) for e in c.escenas] + [(t["de"], f"{t['de']:6.2f}–{t['a']:<6.2f} " + " ".join(f"{p['t']}@{p['s']:.2f}" for p in t["p"])) for t in c.textos] + [(a, f"{a:6.2f}        zoom ×{b:g}") for a, b in c.zoom]): print(" ", l)
        return
    if any(not 0 <= t < c.dur for t in T + [z.de]): falla(f"el segundo pedido se sale del video ({c.dur:.2f} s)")
    if z.que == "cuadro": f = pathlib.Path(z.salida or c.trabajo / "cuadro.png"); M = Montaje.__new__(Montaje); M.c = c; Montaje.guarda(f, M.base_en(T[0])); print("listo:", f.resolve()); return
    if z.que == "hoja":
        O = []
        for t in T:
            M = Montaje(c, max(0, t - 1 / c.fps), 1)
            try: M.cuadro() if t > 0 else None; o = M.cuadro()
            finally: M.cierra()
            O.append(cv2.putText(cv2.resize(o, (360, 640), interpolation=cv2.INTER_AREA), f"{t:g}s", (10, 26), 0, .7, (0, 255, 255), 2))
        n = min(6, len(O)); O += [O[0] * 0] * (-len(O) % n); f = pathlib.Path(z.salida or c.trabajo / "hoja.jpg"); Montaje.guarda(f, np.vstack([np.hstack(O[k:k + n]) for k in range(0, len(O), n)])); print("listo:", f.resolve()); return
    if z.que == "muestra": render(c, z.de, min(c.dur, z.de + z.dura), c.salida.with_name(c.salida.stem + "_muestra.mp4"), z.muestras)
    else: render(c, 0, c.dur, c.salida, z.muestras)


if __name__ == "__main__": main()
