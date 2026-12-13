"""Configuración general de Terra Intel: rutas, clases, colores y preferencias del usuario."""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
COMPUESTOS = DATOS / "compuestos"          # S2PUNO_COMP_SECA_<año>_R10.tif / _R20.tif
MODELOS = DATOS / "modelos"                # terra_intel_unet.pt (+ metricas.json, curva)
CACHE = DATOS / "cache"                    # mapas clasificados por año (se regeneran solos)
USUARIO = RAIZ / "usuario"                 # historial, preferencias, informes generados
ASSETS = RAIZ / "assets"

NOMBRE_APP = "Terra Intel"


def solo_lectura() -> bool:
    """Modo servidor (python main.py --servidor): Configuración no permite cambiar el modelo ni los datos."""
    import os

    return os.environ.get("TERRA_SOLO_LECTURA") == "1"
AREA_ESTUDIO = "Ciudad de Puno"

CLASES = {1: "Construido", 2: "Vegetación natural", 3: "Cultivos", 4: "Suelo desnudo"}
CLASES_CORTAS = {1: "Construido", 2: "Veg. natural", 3: "Cultivos", 4: "Suelo desnudo"}
COLORES = {0: (255, 255, 255), 1: (215, 25, 28), 2: (26, 150, 65), 3: (253, 174, 97), 4: (166, 97, 26)}
# paleta alternativa para daltonismo (azul/naranja, distinta luminosidad)
COLORES_DALTONISMO = {0: (255, 255, 255), 1: (213, 94, 0), 2: (0, 114, 178), 3: (240, 228, 66), 4: (153, 153, 153)}
PIXEL_M = 10.0
KM2_PIXEL = PIXEL_M * PIXEL_M / 1e6

PREFERENCIAS_POR_DEFECTO = {
    "unidad": "km²",            # km² | ha
    "daltonismo": False,
    "suavizado": True,
    "min_pixeles": 10,          # 10 píxeles = 0,1 ha
    "mapa_base": "satelite",    # satelite | calles | ninguno
    "carpeta_dataset": "",      # carpeta SENTINEL2_PUNO_DATASET (Drive para escritorio), opcional
    "estacion": "SECA",         # estación activa: SECA | HUMEDA | (otras que aparezcan en el dataset)
}

# Estaciones del dataset (ventanas de los compuestos del notebook SENTINEL2_PUNO_DATASET_FINAL).
# Si en la carpeta aparece otra estación (S2PUNO_COMP_SR_<NOMBRE>_<año>), se agrega sola con su nombre.
ESTACIONES = {   # en orden del ciclo del año hidrológico del Altiplano
    "HUMEDA": {"nombre": "Estación húmeda", "corto": "Húmeda", "meses": "diciembre (año anterior)–marzo",
               "icono": "water_drop"},
    "POSLLUVIAS": {"nombre": "Fin de lluvias", "corto": "Abril", "meses": "abril", "icono": "wb_twilight"},
    "SECA": {"nombre": "Estación seca", "corto": "Seca", "meses": "mayo–septiembre", "icono": "wb_sunny"},
    "PRELLUVIAS": {"nombre": "Inicio de lluvias", "corto": "Oct–nov", "meses": "octubre–noviembre", "icono": "cloud"},
}
ORDEN_ESTACIONES = list(ESTACIONES)
# El modelo de la v1.0 (RUN 20261208T144558Z, etapa S12) se entrenó con los parches SR de seca y húmeda.
ESTACIONES_MODELO_V10 = ["SECA", "HUMEDA"]


def info_estacion(est: str) -> dict:
    return ESTACIONES.get(est, {"nombre": f"Estación {est.lower()}", "corto": est.capitalize(), "meses": "—",
                                "icono": "event"})


def preferencias() -> dict:
    f = USUARIO / "preferencias.json"
    p = dict(PREFERENCIAS_POR_DEFECTO)
    if f.exists():
        try:
            p.update(json.loads(f.read_text(encoding="utf-8")))
        except (ValueError, OSError):
            pass
    return p


def guardar_preferencias(p: dict) -> None:
    USUARIO.mkdir(exist_ok=True)
    (USUARIO / "preferencias.json").write_text(json.dumps(p, indent=2, ensure_ascii=False), encoding="utf-8")


def colores() -> dict:
    return COLORES_DALTONISMO if preferencias().get("daltonismo") else COLORES


def hexa(rgb) -> str:
    return "#%02x%02x%02x" % tuple(rgb)


def fmt(x: float, dec: int = 2) -> str:
    """Número con coma decimal y espacio de miles (formato peruano)."""
    s = f"{x:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", " ")


def area(km2: float, dec: int = 2) -> str:
    if preferencias().get("unidad") == "ha":
        return f"{fmt(km2 * 100, 1)} ha"
    return f"{fmt(km2, dec)} km²"
