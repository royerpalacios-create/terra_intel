"""Terra Intel — punto de entrada.

    python main.py               abre la aplicación en una ventana propia (si está pywebview) o en el navegador
    python main.py --navegador   la abre siempre en el navegador
    python main.py --servidor    modo servidor: escucha en 0.0.0.0:$PORT (8080 por defecto), sin abrir ventana y con
                                 Configuración en solo lectura (nadie puede cambiar el modelo ni los datos desde la web)
"""
import os
import sys
import threading

from nicegui import app, ui

from terra import datos
from terra.config import ASSETS, NOMBRE_APP
from terra.ui import capas
from terra.ui.paginas import (clasificacion, comparacion, configuracion, dataset, deteccion, explorador,  # noqa: F401
                              historial, informes, inicio, resultados)

app.add_static_files("/assets", str(ASSETS))
capas.registrar()


def _preparar():
    """Clasifica en segundo plano los años que aún no tienen mapa (solo la primera vez o tras cambiar el modelo)."""
    try:
        for est, a in datos.pendientes():
            print(f"[Terra Intel] clasificando {datos.etiqueta(a, est)}…", flush=True)
            datos.clases_anio(a, est)
    except FileNotFoundError as e:
        print(f"[Terra Intel] {e}")


app.on_startup(lambda: threading.Thread(target=_preparar, daemon=True).start())


def _secreto() -> str:
    """Clave para firmar la sesión. En un servidor, define la variable de entorno TERRA_SECRETO con un valor propio."""
    return os.environ.get("TERRA_SECRETO") or "terra-intel-local"


def principal():
    if "--servidor" in sys.argv:
        os.environ["TERRA_SOLO_LECTURA"] = "1"
        ui.run(title=NOMBRE_APP, favicon=str(ASSETS / "emblema.png"), dark=True, language="es", reload=False,
               host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), show=False,
               storage_secret=_secreto())
        return
    nativo = "--navegador" not in sys.argv
    if nativo:
        try:
            import webview  # noqa: F401  (pywebview: ventana de escritorio)
        except ImportError:
            nativo = False
    ui.run(title=NOMBRE_APP, favicon=str(ASSETS / "emblema.png"), dark=True, language="es", reload=False, port=8080,
           native=nativo, window_size=(1440, 900) if nativo else None, storage_secret=_secreto(),
           show=not nativo)


if __name__ in {"__main__", "__mp_main__"}:
    principal()
