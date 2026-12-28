"""Dibuja las pantallas (chat, cuadrícula, marca, editor) con el Chrome o Edge que ya tiene la compu, sin abrir ventana y con un perfil temporal vacío.
No entra a internet: solo abre assets/pantallas.html."""
import base64, glob, json, os, pathlib, shutil, subprocess, tempfile, time, urllib.request
import cv2, numpy as np

HTML = pathlib.Path(__file__).resolve().parent.parent / "assets" / "pantallas.html"


def navegador():
    if os.environ.get("CHROME_PATH"): return os.environ["CHROME_PATH"]
    env = [os.environ.get(k, "") for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    C = [os.path.join(e, *p) for e in env if e for p in (("Google", "Chrome", "Application", "chrome.exe"), ("Microsoft", "Edge", "Application", "msedge.exe"), ("BraveSoftware", "Brave-Browser", "Application", "brave.exe"))]
    C += [f"{r}/Applications/{a}.app/Contents/MacOS/{a}" for r in ("", os.path.expanduser("~")) for a in ("Google Chrome", "Microsoft Edge", "Brave Browser", "Chromium")]
    pw = os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or os.path.expanduser("~/.cache/ms-playwright")      # el Chromium que a veces ya trae el chat de Claude
    C += sorted(glob.glob(os.path.join(pw, "chromium-*", "chrome-linux*", "chrome")), reverse=True)
    for c in C:
        if os.path.isfile(c): return c
    return next((shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge") if shutil.which(n)), None)


class Pantallas:
    def __init__(self, datos):
        try: import websocket
        except ImportError: raise SystemExit("ERROR: falta websocket-client → pip install websocket-client")
        exe = navegador()
        if not exe: raise SystemExit("ERROR: no encontré Chrome ni Edge. Instala uno o pon su ruta en la variable CHROME_PATH")
        self.tmp = tempfile.mkdtemp(prefix="hook_"); self.n = 0; self.ws = None
        raiz = ["--no-sandbox", "--disable-dev-shm-usage"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []      # solo dentro de un contenedor (usuario root): ahí Chrome no abre sin esto
        self.p = subprocess.Popen([exe, *raiz, "--headless=new", "--remote-debugging-port=0", "--user-data-dir=" + self.tmp, "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync", "--disable-background-networking", "--hide-scrollbars", "--allow-file-access-from-files", "--force-color-profile=srgb", "--force-device-scale-factor=1", "--window-size=1080,1920", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            f = os.path.join(self.tmp, "DevToolsActivePort"); fin = time.time() + 30; puerto = None
            while time.time() < fin and not puerto:
                time.sleep(.2)
                try: puerto = open(f).read().split()[0]
                except (OSError, IndexError): pass
            if not puerto: raise SystemExit("ERROR: el navegador no arrancó")
            abre = urllib.request.build_opener(urllib.request.ProxyHandler({})).open; q = [t for t in json.load(abre(f"http://127.0.0.1:{puerto}/json/list", timeout=10)) if t["type"] == "page"][0]
            self.ws = websocket.create_connection(q["webSocketDebuggerUrl"], suppress_origin=True, timeout=60)
            self.c("Emulation.setDeviceMetricsOverride", width=1080, height=1920, deviceScaleFactor=1, mobile=False); self.c("Emulation.setDefaultBackgroundColorOverride", color=dict(r=0, g=0, b=0, a=0)); self.c("Page.navigate", url=HTML.as_uri()); fin = time.time() + 20
            while not self.ev("!!window.prepara && document.readyState=='complete'"):
                if time.time() > fin: raise SystemExit("ERROR: no cargó pantallas.html")
                time.sleep(.1)
            mal = self.ev(f"prepara({json.dumps(datos, ensure_ascii=False)})")
            if mal: raise SystemExit("ERROR: el navegador no pudo abrir estas imágenes: " + ", ".join(mal))
        except BaseException: self.cierra(); raise
    def c(self, metodo, **p):
        self.n += 1; self.ws.send(json.dumps(dict(id=self.n, method=metodo, params=p)))
        while True:
            r = json.loads(self.ws.recv())
            if r.get("id") == self.n:
                if "error" in r: raise RuntimeError(r["error"]["message"])
                return r["result"]
    def ev(self, x):
        r = self.c("Runtime.evaluate", expression=x, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r: raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", x))
        return r["result"].get("value")
    def cuadro(self, idx, ks):
        """Promedia varias muestras del mismo cuadro = desenfoque de movimiento. ks: [(cuadro local, segundo real)]. Devuelve color premultiplicado (BGR), alfa y huecos."""
        col = al = None; H = []
        for k, r in ks:
            H.append(self.ev(f"dibuja({idx},{k:.4f},{r:.4f})")); g = cv2.imdecode(np.frombuffer(base64.b64decode(self.c("Page.captureScreenshot", format="png", optimizeForSpeed=True)["data"]), "u1"), -1).astype("f4")
            a = g[..., 3:] / 255 if g.shape[2] == 4 else np.ones(g.shape[:2] + (1,), "f4"); c = g[..., :3] * a; col, al = (c, a) if col is None else (col + c, al + a)
        return col / len(ks), al / len(ks), H
    def cierra(self):
        try:
            if self.ws: self.c("Browser.close"); self.ws.close()
        except Exception: pass
        try: self.p.wait(5)
        except subprocess.TimeoutExpired: self.p.kill(); self.p.wait()
        shutil.rmtree(self.tmp, ignore_errors=True)                                     # solo su perfil temporal
