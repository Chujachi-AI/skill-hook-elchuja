#!/usr/bin/env python3
"""Opcional: escucha la copia de trabajo y guarda cada palabra con su segundo → palabras.json junto al config.
Necesita: pip install faster-whisper "av<19" (con PyAV 19 falla). La PRIMERA vez baja de internet un modelo de voz (de 0.5 a 1.5 GB según --modelo); después trabaja sin conexión.
Si ese sitio está bloqueado (pasa en el chat de Claude), usa el modelo «base» de la rama «voz» de este mismo repositorio (unos 130 MB).
uso: palabras.py config.json [--idioma es] [--modelo small]"""
import argparse, json, pathlib, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

REPO = "https://github.com/Chujachi-AI/skill-hook-elchuja"


def modelo(WhisperModel, nombre):
    """El modelo que se pidió o, si no se puede bajar, el de la rama «voz»."""
    o = dict(device="cpu", compute_type="int8")
    try: return WhisperModel(nombre, **o)
    except Exception as e: print(f"no se pudo bajar el modelo «{nombre}» ({type(e).__name__}); uso el de {REPO}, rama «voz»", flush=True)
    d = pathlib.Path.home() / ".cache" / "skill-hook-elchuja" / "voz"; b = d / "model.bin"
    if not b.exists():
        if not (d / ".git").exists():
            d.parent.mkdir(parents=True, exist_ok=True); q = subprocess.run(["git", "clone", "-q", "--depth", "1", "--single-branch", "--branch", "voz", REPO, str(d)], capture_output=True)
            if q.returncode: raise SystemExit("ERROR: tampoco se pudo bajar la rama «voz»: " + q.stderr.decode(errors="ignore")[-300:] + "\nEscribe los segundos a mano con palabra@segundo")
        t = d / "model.tmp"; t.write_bytes(b"".join(f.read_bytes() for f in sorted(d.glob("model.bin.parte*")))); t.replace(b)      # viene en partes porque GitHub no acepta archivos de más de 100 MB
    return WhisperModel(str(d), **o)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("config"); a.add_argument("--idioma", default="es"); a.add_argument("--modelo", default="small"); z = a.parse_args()
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try: from faster_whisper import WhisperModel
    except ImportError: raise SystemExit("ERROR: falta faster-whisper → pip install faster-whisper \"av<19\" (o escribe los segundos a mano con palabra@segundo)")
    import hook
    ruta = pathlib.Path(z.config).resolve(); d = json.loads(ruta.read_text(encoding="utf-8-sig")); c = hook.Config.__new__(hook.Config); c.ruta, c.d, c.dir = ruta, d, ruta.parent; c.trabajo = c.dir / d.get("trabajo", "_trabajo"); c.trabajo.mkdir(exist_ok=True); c.fps = float(d.get("fps", 30)); c.hdr = {}; c.video = c.archivo(d["video"]); c.base()
    S, _ = modelo(WhisperModel, z.modelo).transcribe(str(c.wav), language=z.idioma, word_timestamps=True, condition_on_previous_text=False); P = [dict(t=w.word.strip(), i=round(w.start, 2)) for s in S for w in s.words]
    f = ruta.with_name("palabras.json"); f.write_text("[\n" + ",\n".join(json.dumps(p, ensure_ascii=False) for p in P) + "\n]\n", encoding="utf-8"); print(" ".join(f"{p['t']}@{p['i']}" for p in P)); print("listo:", f)


if __name__ == "__main__": main()
