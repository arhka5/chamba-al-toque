"""Genera el sitio y lo abre en tu navegador (http://127.0.0.1:8000).

Uso (desde la carpeta del proyecto):
    python herramientas/ver_local.py                 # con datos de ejemplo (60 convocatorias de prueba)
    python herramientas/ver_local.py out/ofertas.json   # con datos reales bajados por el scraper
    python herramientas/ver_local.py --espacios      # marca dónde van las fotos (img/fotos/)
Ctrl+C para cerrar. Si cambias algo, vuelve a ejecutarlo.
"""
import functools
import http.server
import os
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PUERTO = 8000


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    datos = Path(args[0]) if args else RAIZ / "data" / "ejemplo-ofertas.json"
    tmp = RAIZ / "out" / "local"
    tmp.mkdir(parents=True, exist_ok=True)
    copia = tmp / "ofertas.json"  # copia para que el build no toque tus datos (escribe state.json al lado)
    shutil.copy(datos, copia)
    salida = RAIZ / "public"
    shutil.rmtree(salida, ignore_errors=True)
    env = dict(os.environ)
    if "--espacios" in sys.argv:
        env["CHAMBA_VER_ESPACIOS"] = "1"
    cmd = [sys.executable, str(RAIZ / "site" / "build.py"), "--data", str(copia), "--out", str(salida),
           "--base-url", f"http://127.0.0.1:{PUERTO}"]
    if not args:
        cmd += ["--hoy", "2026-12-02"]  # los datos de ejemplo son de esa fecha
    subprocess.run(cmd, check=True, env=env, cwd=RAIZ)
    url = f"http://127.0.0.1:{PUERTO}/"
    print(f"\nListo: {url}  (Ctrl+C para cerrar)")
    webbrowser.open(url)
    manejador = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(salida))
    with http.server.ThreadingHTTPServer(("127.0.0.1", PUERTO), manejador) as srv:
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
