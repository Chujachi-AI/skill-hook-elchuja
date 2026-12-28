#!/usr/bin/env python3
"""Opcional: escucha la copia de trabajo y guarda cada palabra con su segundo → palabras.json junto al config.
Necesita: pip install faster-whisper. La PRIMERA vez baja de internet un modelo de voz (de 0.5 a 1.5 GB según --modelo); después trabaja sin conexión.
uso: palabras.py config.json [--idioma es] [--modelo small]"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("config"); a.add_argument("--idioma", default="es"); a.add_argument("--modelo", default="small"); z = a.parse_args()
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try: from faster_whisper import WhisperModel
    except ImportError: raise SystemExit("ERROR: falta faster-whisper → pip install faster-whisper (o escribe los segundos a mano con palabra@segundo)")
    import hook
    ruta = pathlib.Path(z.config).resolve(); d = json.loads(ruta.read_text(encoding="utf-8-sig")); c = hook.Config.__new__(hook.Config); c.ruta, c.d, c.dir = ruta, d, ruta.parent; c.trabajo = c.dir / d.get("trabajo", "_trabajo"); c.trabajo.mkdir(exist_ok=True); c.fps = float(d.get("fps", 30)); c.hdr = {}; c.video = c.archivo(d["video"]); c.base()
    S, _ = WhisperModel(z.modelo, device="cpu", compute_type="int8").transcribe(str(c.wav), language=z.idioma, word_timestamps=True, condition_on_previous_text=False); P = [dict(t=w.word.strip(), i=round(w.start, 2)) for s in S for w in s.words]
    f = ruta.with_name("palabras.json"); f.write_text("[\n" + ",\n".join(json.dumps(p, ensure_ascii=False) for p in P) + "\n]\n", encoding="utf-8"); print(" ".join(f"{p['t']}@{p['i']}" for p in P)); print("listo:", f)


if __name__ == "__main__": main()
