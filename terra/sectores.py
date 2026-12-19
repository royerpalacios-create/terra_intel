"""¿Dónde ocurrieron los cambios? Sectores cardinales y anillos de distancia desde la Plaza de Armas de Puno.

La ciudad se divide en un centro (radio 1 km alrededor de la plaza) y ocho sectores de 45°
(norte, noreste, este, sureste, sur, suroeste, oeste, noroeste). Cada sector va de la plaza
hasta el borde del área de estudio. El lago Titicaca queda fuera porque no tiene clase.
"""
from functools import lru_cache

import numpy as np
import pandas as pd

from . import datos
from .config import KM2_PIXEL, fmt

PLAZA_DE_ARMAS = (-15.8406, -70.0280)     # lat, lon (Plaza Mayor de Puno)
RADIO_CENTRO_KM = 1.0
SECTORES = ["Centro", "Norte", "Noreste", "Este", "Sureste", "Sur", "Suroeste", "Oeste", "Noroeste"]
CORTOS = ["C", "N", "NE", "E", "SE", "S", "SO", "O", "NO"]
ANILLOS = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 99)]


def nombre_anillo(a, b) -> str:
    return f"más de {a} km" if b >= 99 else f"{a}–{b} km"


@lru_cache(maxsize=1)
def malla():
    """Para cada píxel: código de sector (0 = centro, 1–8 = N…NO), distancia a la plaza (km) y fila/col de la plaza."""
    from rasterio.warp import transform as tr

    g = datos.grilla()
    a, _, x0, _, e, y1 = g["transform"]
    h, w = g["alto"], g["ancho"]
    (px,), (py,) = tr("EPSG:4326", g["crs"], [PLAZA_DE_ARMAS[1]], [PLAZA_DE_ARMAS[0]])
    xs = x0 + (np.arange(w) + 0.5) * a
    ys = y1 + (np.arange(h) + 0.5) * e
    dx = xs[None, :] - px          # este +
    dy = ys[:, None] - py          # norte +
    dist = np.hypot(dx, dy) / 1000
    ang = (np.degrees(np.arctan2(dx, dy)) + 360) % 360          # 0 = norte, sentido horario
    sector = (np.round(ang / 45).astype(np.int8) % 8) + 1
    sector[dist <= RADIO_CENTRO_KM] = 0
    fila, col = (py - y1) / e, (px - x0) / a
    return sector, dist.astype(np.float32), (fila, col), abs(a)


def _tabla(res, codigos, etiquetas) -> pd.DataFrame:
    valido, cambiado = res.valido, res.cambiado
    nuevo = cambiado & (res.b == 1) & (res.a != 1)
    perdido = cambiado & (res.a == 1) & (res.b != 1)
    tot_nuevo = max(nuevo.sum(), 1)
    filas = []
    for k, nom in enumerate(etiquetas):
        s = codigos == k
        an = (valido & s).sum()
        filas.append({
            "Sector": nom,
            "Área analizada (km²)": an * KM2_PIXEL,
            "Superficie con cambio (km²)": (cambiado & s).sum() * KM2_PIXEL,
            "% del sector que cambió": 100 * (cambiado & s).sum() / max(an, 1),
            "Nuevo construido (km²)": (nuevo & s).sum() * KM2_PIXEL,
            "% del nuevo construido": 100 * (nuevo & s).sum() / tot_nuevo,
            "Construido perdido (km²)": (perdido & s).sum() * KM2_PIXEL,
        })
    return pd.DataFrame(filas).set_index("Sector")


def por_sector(res) -> pd.DataFrame:
    return _tabla(res, malla()[0], SECTORES)


def por_distancia(res) -> pd.DataFrame:
    dist = malla()[1]
    cod = np.full(dist.shape, -1, np.int8)
    for i, (a, b) in enumerate(ANILLOS):
        cod[(dist > a) & (dist <= b) if a else (dist <= b)] = i
    return _tabla(res, cod, [nombre_anillo(a, b) for a, b in ANILLOS]).rename_axis("Distancia a la plaza")


def texto(tab: pd.DataFrame, dist: pd.DataFrame | None = None) -> str:
    """Resumen en una o dos frases de dónde creció la ciudad."""
    n = tab["Nuevo construido (km²)"]
    if n.sum() < 0.005:
        return "No se detectó nueva área construida en este periodo."
    orden = n.drop("Centro").sort_values(ascending=False)
    orden = orden[orden > 0.005]
    pct = tab["% del nuevo construido"]
    partes = [f"{s.lower()} ({fmt(orden[s])} km², {fmt(pct[s], 0)} %)" for s in orden.index[:3]]
    t = "El nuevo construido se concentró en el sector " + partes[0]
    if len(partes) > 1:
        t += ", seguido de " + " y ".join(partes[1:])
    t += f". En el centro (radio de {fmt(RADIO_CENTRO_KM, 0)} km alrededor de la Plaza de Armas) {'apareció' if round(n['Centro'], 2) == 1 else 'aparecieron'} {fmt(n['Centro'])} km²."
    if dist is not None:
        lejos = dist["% del nuevo construido"].iloc[3:].sum()
        t += f" El {fmt(lejos, 0)} % del nuevo construido está a más de 3 km de la plaza."
    return t


def rosa_echart(tab: pd.DataFrame, columna: str = "Nuevo construido (km²)", color: str = "#F28B82") -> dict:
    """Opciones de ECharts para una rosa de los vientos (barras polares) de los 8 sectores."""
    dirs = SECTORES[1:]
    return {
        "angleAxis": {"type": "category", "data": CORTOS[1:], "startAngle": 90 + 22.5, "clockwise": True,
                      "axisLabel": {"color": "#D8E2E5", "fontWeight": "bold"}, "axisLine": {"lineStyle": {"color": "#3A4A50"}}},
        "radiusAxis": {"axisLabel": {"show": False}, "axisTick": {"show": False}, "splitLine": {"lineStyle": {"color": "#2A3A40"}},
                       "axisLine": {"show": False}},
        "polar": {"radius": "75%"},
        "tooltip": {"trigger": "item", "valueFormatter": "(v) => v.toFixed(2) + ' km²'"},
        "series": [{"type": "bar", "coordinateSystem": "polar", "name": columna, "barCategoryGap": "8%",
                    "data": [{"value": round(float(tab.loc[d, columna]), 3), "name": d} for d in dirs],
                    "itemStyle": {"color": color}}],
    }


def imagen_nuevo(res, claro: bool = True) -> np.ndarray:
    """Fondo neutro, construido que ya existía en gris y nuevo construido en rojo (para leer los sectores)."""
    fondo, previo = ((255, 255, 255), (150, 158, 162)) if claro else ((14, 20, 23), (95, 108, 114))
    out = np.full(res.a.shape + (3,), fondo, np.uint8)
    out[res.valido] = (232, 236, 238) if claro else (36, 46, 50)
    out[res.valido & (res.a == 1)] = previo
    out[res.cambiado & (res.b == 1) & (res.a != 1)] = (229, 83, 75)
    return out


def dibujar(rgb: np.ndarray, color=(242, 193, 78), etiquetas: bool = True) -> np.ndarray:
    """Dibuja sobre una imagen de la grilla las divisiones de los sectores, el círculo del centro y sus nombres."""
    from PIL import Image, ImageDraw

    _, _, (fp, cp), res_m = malla()
    im = Image.fromarray(np.ascontiguousarray(rgb[..., :3]))
    d = ImageDraw.Draw(im)
    h, w = rgb.shape[:2]
    r = RADIO_CENTRO_KM * 1000 / res_m
    largo = 2 * max(h, w)
    for k in range(8):
        t = np.radians(22.5 + 45 * k)
        x0, y0 = cp + r * np.sin(t), fp - r * np.cos(t)
        d.line((x0, y0, cp + largo * np.sin(t), fp - largo * np.cos(t)), fill=color, width=3)
    d.ellipse((cp - r, fp - r, cp + r, fp + r), outline=color, width=3)
    if etiquetas:
        f = _fuente(max(14, w // 22))
        for k, c in enumerate(CORTOS[1:]):
            t = np.radians(45 * k)
            # punto sobre la bisectriz, lo más lejos posible dentro de la imagen
            for dd in np.linspace(largo, r * 1.4, 200):
                x, y = cp + dd * np.sin(t), fp - dd * np.cos(t)
                if 45 <= x <= w - 45 and 30 <= y <= h - 30:
                    break
            _etiqueta(d, x, y, c, f, color)
        _etiqueta(d, cp, fp, "C", f, color)
    return np.asarray(im)


def _fuente(tam):
    from PIL import ImageFont

    for n in ("arialbd.ttf", "DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(n, tam)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=tam)
    except TypeError:
        return ImageFont.load_default()


def _etiqueta(d, x, y, txt, f, color):
    x0, y0, x1, y1 = d.textbbox((0, 0), txt, font=f)
    tw, th = x1 - x0, y1 - y0
    d.rounded_rectangle((x - tw / 2 - 5, y - th / 2 - 4, x + tw / 2 + 5, y + th / 2 + 4), 4, fill=(14, 20, 23))
    d.text((x - tw / 2 - x0, y - th / 2 - y0), txt, font=f, fill=color)


def serie_por_sector(est: str, suav: bool = True, min_pix: int = 10) -> pd.DataFrame:
    """Nuevo construido acumulado por sector respecto del primer año, para cada año de la estación."""
    from . import cambios

    an = datos.anios(est)
    s = datos.serie_clases(suav, est)
    filas = []
    for i, a in enumerate(an):
        t = por_sector(cambios.Resultado(s[0], s[i], min_pix))["Nuevo construido (km²)"]
        filas.append({"Año": a, **t.to_dict()})
    return pd.DataFrame(filas).set_index("Año")
