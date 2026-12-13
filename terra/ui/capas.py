"""Capas de imagen servidas al navegador como PNG (para el mapa, el deslizador y las vistas previas)."""
from functools import lru_cache

import numpy as np
from fastapi import Response
from nicegui import app

from .. import cambios, datos, geo
from ..config import preferencias


def _png(arr: np.ndarray) -> Response:
    return Response(content=arr, media_type="image/png", headers={"Cache-Control": "max-age=3600"})


def _v() -> str:
    p = preferencias()
    return f"d{int(p['daltonismo'])}"


def url(tipo: str, *partes, **q) -> str:
    """URL de una capa, p. ej. url('clases', 2025, wgs=1). Incluye la paleta para que el navegador no use una vieja."""
    q.setdefault("v", _v())
    q.setdefault("est", datos.actual())
    ruta = "/".join(str(p) for p in partes)
    qs = "&".join(f"{k}={int(v) if isinstance(v, bool) else v}" for k, v in q.items())
    return f"/capa/{tipo}/{ruta}.png?{qs}"


def _salida(rgba: np.ndarray, wgs: int) -> bytes:
    return geo.png(geo.a_wgs84(rgba) if wgs else rgba)


@lru_cache(maxsize=64)
def _rgb(anio: int, falso: int, wgs: int, v: str, est: str) -> bytes:
    return _salida(datos.rgb_anio(anio, bool(falso), est), wgs)


@lru_cache(maxsize=64)
def _clases(anio: int, suav: int, wgs: int, ocultas: str, v: str, est: str) -> bytes:
    c = datos.clases(anio, bool(suav), est).copy()
    for k in ocultas.split(","):
        if k.strip().isdigit():
            c[c == int(k)] = 0
    return _salida(geo.colorear(c), wgs)


@lru_cache(maxsize=64)
def _cambio(a0: int, a1: int, mn: int, suav: int, hacia: int, wgs: int, fondo: int, v: str, est: str) -> bytes:
    an = datos.anios(est)
    s = datos.serie_clases(bool(suav), est)
    res = cambios.Resultado(s[an.index(a0)], s[an.index(a1)], mn)
    rgba = geo.colorear_cambio(res, hacia or None, (80, 92, 97) if fondo else None)
    return _salida(rgba, wgs)


@lru_cache(maxsize=16)
def _urb(suav: int, mn: int, wgs: int, v: str, est: str) -> bytes:
    an = datos.anios(est)
    u = cambios.anio_urbanizacion(datos.serie_clases(bool(suav), est), an, mn)
    return _salida(geo.rampa(u, an[1], an[-1]), wgs)


def limpiar():
    for f in (_rgb, _clases, _cambio, _urb):
        f.cache_clear()


def registrar():
    @app.get("/capa/rgb/{anio}.png")
    def rgb(anio: int, falso: int = 0, wgs: int = 0, v: str = "", est: str = "SECA"):
        return _png(_rgb(anio, falso, wgs, v, est))

    @app.get("/capa/clases/{anio}.png")
    def clases(anio: int, suav: int = 1, wgs: int = 0, ocultas: str = "", v: str = "", est: str = "SECA"):
        return _png(_clases(anio, suav, wgs, ocultas, v, est))

    @app.get("/capa/cambio/{a0}/{a1}.png")
    def cambio(a0: int, a1: int, min: int = 10, suav: int = 1, hacia: int = 0, wgs: int = 0, fondo: int = 0, v: str = "",
               est: str = "SECA"):
        return _png(_cambio(a0, a1, min, suav, hacia, wgs, fondo, v, est))

    @app.get("/capa/urbanizacion/x.png")
    def urb(suav: int = 1, min: int = 10, wgs: int = 0, v: str = "", est: str = "SECA"):
        return _png(_urb(suav, min, wgs, v, est))
