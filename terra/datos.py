"""Acceso a las imágenes del dataset: compuestos Sentinel-2 por estación y año, imágenes en color y mapas clasificados.

Estaciones (ver config.ESTACIONES):
  - SECA   (mayo–septiembre): S2PUNO_COMP_SECA_<año>_R10.tif / _R20.tif           (serie SR)
  - HUMEDA (diciembre del año anterior–marzo): S2PUNO_COMP_SR_HUMEDA_<año>_R10.tif / _R20.tif
  - cualquier otra que exista como S2PUNO_COMP_SR_<ESTACION>_<año>_R10.tif se agrega sola.
Solo se usa la serie SR (L2A); la TOA (L1C) no se mezcla (regla 7 del dataset).

Fuentes (en este orden):
  1. datos/compuestos/ dentro de la app (viene incluida con seca y húmeda 2016–2025).
  2. La carpeta del dataset en Google Drive para escritorio, si se configura en Configuración.
Los mapas clasificados se guardan en datos/cache/ y se rehacen solos si cambia el modelo.
La estación activa es una preferencia (Configuración o el selector de la barra superior).
"""
import json
import re
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np

from .config import (CACHE, COMPUESTOS, ESTACIONES_MODELO_V10, ORDEN_ESTACIONES, guardar_preferencias, info_estacion,
                     preferencias)

EXCLUIR = ("_originales", "_previos", "_historial", "STAGING")
_lock = threading.Lock()
_PATRON = re.compile(r"S2PUNO_COMP_(?:SR_)?([A-Z]+)_(\d{4})_(R10|R20)\.tif")
ORDEN = ORDEN_ESTACIONES


def _buscar(raiz: Path) -> dict[str, dict[int, dict[str, Path]]]:
    encontrados: dict[str, dict[int, dict[str, Path]]] = {}
    if not raiz or not Path(raiz).exists():
        return encontrados
    for f in Path(raiz).rglob("S2PUNO_COMP_*_R*0.tif"):
        if any(x in str(f) for x in EXCLUIR):
            continue
        m = _PATRON.fullmatch(f.name)
        if not m or m.group(1) in ("SR", "TOA"):
            continue
        encontrados.setdefault(m.group(1), {}).setdefault(int(m.group(2)), {})[m.group(3)] = f
    return encontrados


@lru_cache(maxsize=1)
def _catalogo_cache(carpeta: str) -> dict[str, dict[int, dict[str, Path]]]:
    c = _buscar(COMPUESTOS)
    if carpeta:
        for est, anios_ in _buscar(Path(carpeta)).items():
            for a, d in anios_.items():
                actual_ = c.setdefault(est, {}).setdefault(a, {})
                actual_.update({k: v for k, v in d.items() if k not in actual_})
    out = {}
    for est in sorted(c, key=lambda e: (ORDEN.index(e) if e in ORDEN else 99, e)):
        completos = {a: d for a, d in sorted(c[est].items()) if {"R10", "R20"} <= set(d)}
        if completos:
            out[est] = completos
    return out


def catalogo_completo() -> dict[str, dict[int, dict[str, Path]]]:
    return _catalogo_cache(preferencias().get("carpeta_dataset", ""))


def estaciones() -> list[str]:
    return list(catalogo_completo())


def actual() -> str:
    """Estación activa (preferencia); si no hay imágenes de esa estación, la primera disponible."""
    est = preferencias().get("estacion", "SECA")
    ests = estaciones()
    return est if est in ests or not ests else ests[0]


def fijar_estacion(est: str) -> None:
    p = preferencias()
    p["estacion"] = est
    guardar_preferencias(p)


def _e(est: str | None) -> str:
    return est or actual()


def catalogo(est: str | None = None) -> dict[int, dict[str, Path]]:
    return catalogo_completo().get(_e(est), {})


def recargar_catalogo():
    _catalogo_cache.cache_clear()
    _leer.cache_clear()
    rgb_anio.cache_clear()
    _estiramiento.cache_clear()
    grilla.cache_clear()


def anios(est: str | None = None) -> list[int]:
    return list(catalogo(est))


def etiqueta(anio: int, est: str | None = None) -> str:
    """Nombre corto de un periodo, p. ej. «Seca 2024» o «Húmeda 2024»."""
    return f"{info_estacion(_e(est))['corto']} {anio}"


def leer(anio: int, est: str | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Bandas R10 (B2 B3 B4 B8 n_obs) y R20 (B5 B6 B7 B8A B11 B12) del compuesto."""
    return _leer(anio, _e(est))


@lru_cache(maxsize=48)
def _leer(anio: int, est: str) -> tuple[np.ndarray, np.ndarray]:
    import rasterio

    d = catalogo(est)[anio]
    with rasterio.open(d["R10"]) as s:
        r10 = s.read()
    with rasterio.open(d["R20"]) as s:
        r20 = s.read()
    return r10, r20


def observaciones(anio: int, est: str | None = None) -> float:
    """Mediana de escenas despejadas por píxel (banda n_obs): indica la calidad del compuesto."""
    r10, _ = leer(anio, _e(est))
    n = r10[4][r10[4] > 0]
    return float(np.median(n)) if n.size else 0.0


@lru_cache(maxsize=1)
def grilla() -> dict:
    """CRS, transformación afín y tamaño de la grilla común (todas las estaciones y años comparten la grilla)."""
    import rasterio

    cat = catalogo_completo()
    est = next(iter(cat))
    a = next(iter(cat[est]))
    with rasterio.open(cat[est][a]["R10"]) as s:
        return {"crs": s.crs.to_string(), "transform": tuple(s.transform)[:6], "alto": s.height, "ancho": s.width}


@lru_cache(maxsize=1)
def _estiramiento() -> tuple[float, float]:
    """Mismo estiramiento de color para todas las estaciones y años (percentiles 1–99 de B4 B3 B2 de la serie
    de referencia, la seca): así los colores se pueden comparar entre años y entre estaciones."""
    ref = "SECA" if "SECA" in estaciones() else estaciones()[0]
    muestras = []
    for a in anios(ref):
        r10, _ = leer(a, ref)
        v = r10[[2, 1, 0]][:, r10[4] > 0]
        muestras.append(v[:, :: max(1, v.shape[1] // 50000)])
    v = np.concatenate(muestras, axis=1).astype(np.float32)
    return float(np.percentile(v, 1)), float(np.percentile(v, 99))


@lru_cache(maxsize=24)
def _rgb(anio: int, falso_color: bool, est: str) -> np.ndarray:
    r10, _ = leer(anio, est)
    lo, hi = _estiramiento()
    bandas = r10[[3, 2, 1]] if falso_color else r10[[2, 1, 0]]
    if falso_color:
        lo_nir, hi_nir = float(np.percentile(r10[3][r10[4] > 0], 1)), float(np.percentile(r10[3][r10[4] > 0], 99))
        x = np.stack([(bandas[0] - lo_nir) / (hi_nir - lo_nir), (bandas[1] - lo) / (hi - lo), (bandas[2] - lo) / (hi - lo)])
    else:
        x = (bandas.astype(np.float32) - lo) / (hi - lo)
    x = (np.clip(x, 0, 1) ** (1 / 1.4) * 255).astype(np.uint8).transpose(1, 2, 0)
    alfa = ((r10[4] > 0) & (r10[0] > 0)).astype(np.uint8) * 255
    return np.dstack([x, alfa])


def rgb_anio(anio: int, falso_color: bool = False, est: str | None = None) -> np.ndarray:
    """Imagen uint8 [H, W, 4] en color real (B4 B3 B2) o falso color (B8 B4 B3); sin dato transparente."""
    return _rgb(anio, bool(falso_color), _e(est))


rgb_anio.cache_clear = _rgb.cache_clear  # type: ignore[attr-defined]


# ───────────────────────────── mapas clasificados ─────────────────────────────
_clasificador = None


def clasificador():
    global _clasificador
    if _clasificador is None:
        from .modelo import Clasificador

        _clasificador = Clasificador()
    return _clasificador


def reiniciar_modelo():
    global _clasificador
    _clasificador = None
    _clases_anio.cache_clear()
    _serie.cache_clear()


def estaciones_modelo() -> list[str]:
    """Estaciones con las que se entrenó (y evaluó) el modelo activo."""
    try:
        info = clasificador().info
    except Exception:  # noqa: BLE001  (sin modelo)
        return []
    if info.get("estaciones"):
        return list(info["estaciones"])
    from .informes import metricas_modelo

    met = metricas_modelo() or {}
    return list(met.get("estaciones") or ESTACIONES_MODELO_V10)


def validada(est: str | None = None) -> bool:
    """True si el modelo activo se entrenó y evaluó con imágenes de esta estación."""
    return _e(est) in estaciones_modelo()


def _sello() -> str:
    c = clasificador()
    return f"{c.ruta.name}:{c.ruta.stat().st_size}"


def _archivos_cache(anio: int, est: str) -> tuple[Path, Path]:
    base = f"clases_{anio}" if est == "SECA" else f"clases_{est}_{anio}"   # la seca conserva el nombre de v1.0
    return CACHE / f"{base}.npy", CACHE / f"{base}.json"


@lru_cache(maxsize=48)
def _clases_anio(anio: int, est: str) -> np.ndarray:
    CACHE.mkdir(parents=True, exist_ok=True)
    f, meta = _archivos_cache(anio, est)
    with _lock:
        sello = _sello()
        if f.exists() and meta.exists() and json.loads(meta.read_text()).get("modelo") == sello:
            return np.load(f)
        r10, r20 = leer(anio, est)
        c = clasificador().clasificar(r10, r20, bloque=2048)
        np.save(f, c)
        meta.write_text(json.dumps({"modelo": sello, "anio": anio, "estacion": est}))
        return c


def clases_anio(anio: int, est: str | None = None) -> np.ndarray:
    """Mapa de clases (0 sin dato/lago, 1–4). Usa la caché si es del mismo modelo; si no, clasifica."""
    return _clases_anio(anio, _e(est))


clases_anio.cache_clear = _clases_anio.cache_clear  # type: ignore[attr-defined]


def pendientes(est: str | None = None) -> list[tuple[str, int]]:
    """(estación, año) que aún no tienen mapa clasificado para el modelo actual. Sin estación: todas."""
    ests = [est] if est else estaciones()
    try:
        sello = _sello()
    except FileNotFoundError:
        return [(e, a) for e in ests for a in anios(e)]
    out = []
    for e in ests:
        for a in anios(e):
            _, meta = _archivos_cache(a, e)
            if not (meta.exists() and json.loads(meta.read_text()).get("modelo") == sello):
                out.append((e, a))
    return out


@lru_cache(maxsize=6)
def _serie(suavizar: bool, est: str) -> np.ndarray:
    from .cambios import suavizar_temporal

    pila = np.stack([_clases_anio(a, est) for a in anios(est)])
    return suavizar_temporal(pila) if suavizar else pila


def serie_clases(suavizar: bool, est: str | None = None) -> np.ndarray:
    return _serie(bool(suavizar), _e(est))


serie_clases.cache_clear = _serie.cache_clear  # type: ignore[attr-defined]


def clases(anio: int, suavizar: bool | None = None, est: str | None = None) -> np.ndarray:
    s = preferencias()["suavizado"] if suavizar is None else suavizar
    e = _e(est)
    return serie_clases(bool(s), e)[anios(e).index(anio)]
