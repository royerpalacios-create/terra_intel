"""Utilidades geográficas: reproyección para el mapa web, zonas dibujadas, imágenes y exportación."""
import io
import json
from functools import lru_cache

import numpy as np

from . import datos
from .config import colores


@lru_cache(maxsize=1)
def malla_wgs84():
    """Para cada píxel de una grilla en lon/lat (la que usa el mapa), la fila/columna de la grilla UTM de origen.

    Así cualquier capa se reproyecta con una indexación (rápido) y se superpone bien sobre el mapa base.
    """
    from rasterio.warp import transform as tr, transform_bounds

    g = datos.grilla()
    a, _, x0, _, e, y1 = g["transform"]
    h, w = g["alto"], g["ancho"]
    x1, y0 = x0 + w * a, y1 + h * e
    oeste, sur, este, norte = transform_bounds(g["crs"], "EPSG:4326", x0, y0, x1, y1, densify_pts=50)
    lons = oeste + (np.arange(w) + 0.5) * (este - oeste) / w
    lats = norte - (np.arange(h) + 0.5) * (norte - sur) / h
    LON, LAT = np.meshgrid(lons, lats)
    xs, ys = tr("EPSG:4326", g["crs"], LON.ravel().tolist(), LAT.ravel().tolist())
    col = np.floor((np.asarray(xs) - x0) / a).astype(np.int32)
    fila = np.floor((np.asarray(ys) - y1) / e).astype(np.int32)
    fuera = (col < 0) | (col >= w) | (fila < 0) | (fila >= h)
    fila[fuera], col[fuera] = 0, 0
    return fila.reshape(h, w), col.reshape(h, w), fuera.reshape(h, w), (sur, oeste, norte, este)


def limites():
    sur, oeste, norte, este = malla_wgs84()[3]
    return [[sur, oeste], [norte, este]]


def centro():
    sur, oeste, norte, este = malla_wgs84()[3]
    return ((sur + norte) / 2, (oeste + este) / 2)


def a_wgs84(img: np.ndarray) -> np.ndarray:
    fila, col, fuera, _ = malla_wgs84()
    out = img[fila, col].copy()
    out[fuera] = 0
    return out


def png(arr: np.ndarray) -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG", optimize=False, compress_level=3)
    return buf.getvalue()


def colorear(clases: np.ndarray) -> np.ndarray:
    pal = colores()
    rgba = np.zeros(clases.shape + (4,), np.uint8)
    for k, c in pal.items():
        if k:
            sel = clases == k
            rgba[sel, :3] = c
            rgba[sel, 3] = 255
    return rgba


def colorear_cambio(res, solo_hacia: int | None = None, fondo=None) -> np.ndarray:
    """Cambios con el color de su clase final; sin cambio transparente (o gris si fondo)."""
    pal = colores()
    rgba = np.zeros(res.a.shape + (4,), np.uint8)
    if fondo:
        rgba[res.valido] = (*fondo, 255)
    sel = res.cambiado if solo_hacia is None else res.cambiado & (res.b == solo_hacia)
    for k in range(1, 5):
        m = sel & (res.b == k)
        rgba[m, :3] = pal[k]
        rgba[m, 3] = 255
    return rgba


def rampa(valores: np.ndarray, vmin: float, vmax: float, cmap="viridis") -> np.ndarray:
    import matplotlib

    t = np.clip((valores.astype(float) - vmin) / max(vmax - vmin, 1), 0, 1)
    rgba = (matplotlib.colormaps[cmap](t) * 255).astype(np.uint8)
    rgba[valores <= 0, 3] = 0
    return rgba


def mezclar(base_rgba: np.ndarray, capa_rgba: np.ndarray, opacidad: float = 1.0, fondo=(14, 20, 23)) -> np.ndarray:
    """Superpone una capa RGBA sobre una imagen; sin dato → color de fondo. Devuelve RGB uint8."""
    b = base_rgba[..., :3].astype(np.float32)
    b[base_rgba[..., 3] == 0] = fondo
    a = capa_rgba[..., 3:4].astype(np.float32) / 255 * opacidad
    return (capa_rgba[..., :3] * a + b * (1 - a)).astype(np.uint8)


# ───────────────────────────── zonas dibujadas ─────────────────────────────
def latlon_a_utm(puntos):
    from rasterio.warp import transform as tr

    g = datos.grilla()
    xs, ys = tr("EPSG:4326", g["crs"], [p[1] for p in puntos], [p[0] for p in puntos])
    return list(zip(xs, ys))


def mascara_poligono(puntos_latlon) -> np.ndarray:
    """Máscara booleana de la grilla para un polígono dibujado en el mapa ([[lat, lon], …])."""
    from rasterio.features import rasterize
    from rasterio.transform import Affine

    g = datos.grilla()
    utm = latlon_a_utm(puntos_latlon)
    geom = {"type": "Polygon", "coordinates": [utm + [utm[0]]]}
    return rasterize([(geom, 1)], out_shape=(g["alto"], g["ancho"]), transform=Affine(*g["transform"]),
                     fill=0, dtype="uint8").astype(bool)


def medidas_poligono(puntos_latlon) -> tuple[float, float]:
    """Superficie (km²) y perímetro (km) en UTM."""
    p = np.asarray(latlon_a_utm(puntos_latlon))
    x, y = p[:, 0], p[:, 1]
    area = 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 1e6
    per = float(np.sum(np.hypot(np.diff(np.r_[x, x[0]]), np.diff(np.r_[y, y[0]])))) / 1000
    return float(area), per


def distancia_km(puntos_latlon) -> float:
    p = np.asarray(latlon_a_utm(puntos_latlon))
    return float(np.sum(np.hypot(np.diff(p[:, 0]), np.diff(p[:, 1])))) / 1000


def pixel_de(lat: float, lon: float):
    """Fila y columna de la grilla para un punto del mapa (None si cae fuera)."""
    (x, y), = latlon_a_utm([(lat, lon)])
    g = datos.grilla()
    a, _, x0, _, e, y1 = g["transform"]
    c, f = int((x - x0) // a), int((y - y1) // e)
    if 0 <= f < g["alto"] and 0 <= c < g["ancho"]:
        return f, c, x, y
    return None


# ───────────────────────────── exportación ─────────────────────────────
def geotiff(arr2d: np.ndarray, descripcion: str = "", nodata=0) -> bytes:
    from rasterio.io import MemoryFile
    from rasterio.transform import Affine

    g = datos.grilla()
    perfil = dict(driver="GTiff", height=arr2d.shape[0], width=arr2d.shape[1], count=1, dtype=arr2d.dtype.name,
                  crs=g["crs"], transform=Affine(*g["transform"]), nodata=nodata, compress="deflate")
    with MemoryFile() as mf:
        with mf.open(**perfil) as d:
            d.write(arr2d, 1)
            if descripcion:
                d.set_band_description(1, descripcion)
        return mf.read()


def geojson_cambios(res, nombres: dict) -> bytes:
    """Polígonos de las zonas con cambio (en UTM 19S) con su transición y superficie."""
    from rasterio.features import shapes
    from rasterio.transform import Affine

    g = datos.grilla()
    cod = res.codigo()
    feats = []
    for geom, v in shapes(cod, mask=cod > 0, transform=Affine(*g["transform"]), connectivity=8):
        v = int(v)
        anillo = np.asarray(geom["coordinates"][0])
        area = 0.5 * abs(np.dot(anillo[:, 0], np.roll(anillo[:, 1], -1)) - np.dot(anillo[:, 1], np.roll(anillo[:, 0], -1)))
        feats.append({"type": "Feature", "geometry": geom,
                      "properties": {"desde": nombres[v // 10], "hacia": nombres[v % 10], "area_m2": round(float(area), 1)}})
    fc = {"type": "FeatureCollection", "crs": {"type": "name", "properties": {"name": g["crs"]}}, "features": feats}
    return json.dumps(fc, ensure_ascii=False).encode("utf-8")
