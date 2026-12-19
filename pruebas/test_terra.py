"""Pruebas automáticas de Terra Intel (sin interfaz):  python -m pytest pruebas -q

Comprueban, con los datos incluidos en datos/, que el catálogo de estaciones, la clasificación, la detección de
cambios, la reproyección y los informes funcionan y dan resultados coherentes."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from terra import cambios, datos, geo, informes  # noqa: E402
from terra.config import CLASES, KM2_PIXEL  # noqa: E402


@pytest.fixture(scope="module")
def est():
    return "SECA" if "SECA" in datos.estaciones() else datos.estaciones()[0]


def test_catalogo_tiene_estaciones_y_anios():
    ests = datos.estaciones()
    assert ests, "no hay compuestos en datos/compuestos"
    for e in ests:
        an = datos.anios(e)
        assert an == sorted(an) and len(an) >= 2
        assert datos.etiqueta(an[0], e).endswith(str(an[0]))


def test_todos_los_compuestos_comparten_la_grilla():
    g = datos.grilla()
    for e in datos.estaciones():
        for a in datos.anios(e):
            r10, r20 = datos.leer(a, e)
            assert r10.shape == (5, g["alto"], g["ancho"])
            assert r20.shape == (6, g["alto"] // 2, g["ancho"] // 2)


def test_clasificacion_coherente(est):
    a = datos.anios(est)[-1]
    c = datos.clases_anio(a, est)
    r10, _ = datos.leer(a, est)
    assert c.dtype == np.uint8 and set(np.unique(c)) <= {0, 1, 2, 3, 4}
    assert not c[r10[4] == 0].any(), "hay clases fuera de los píxeles con dato (lago)"
    tierra = (c > 0).sum() * KM2_PIXEL
    assert 80 < tierra < 100, f"área terrestre inesperada: {tierra:.1f} km²"


def test_clasificador_en_un_recorte_igual_que_en_la_cache(est):
    a = datos.anios(est)[0]
    r10, r20 = datos.leer(a, est)
    f0, c0 = 400, 300
    sub10 = r10[:, f0:f0 + 256, c0:c0 + 256]
    sub20 = r20[:, f0 // 2:(f0 + 256) // 2, c0 // 2:(c0 + 256) // 2]
    p = datos.clasificador().clasificar(sub10, sub20, bloque=256)
    ref = datos.clases_anio(a, est)[f0:f0 + 256, c0:c0 + 256]
    centro = (slice(32, -32), slice(32, -32))      # los bordes del recorte pierden contexto
    assert (p[centro] == ref[centro]).mean() > 0.97


def test_deteccion_de_cambios_conserva_el_area(est):
    an = datos.anios(est)
    s = datos.serie_clases(True, est)
    r = cambios.Resultado(s[0], s[-1], 10)
    assert r.area_total > 0 and 0 <= r.pct_cambio <= 100
    m = r.matriz.values
    assert abs(m.sum() - r.area_total) < 0.05                   # la matriz reparte toda el área
    assert abs(r.resumen["Neto"].sum()) < 0.05                  # lo que gana una clase lo pierde otra
    A = cambios.areas(s, an)
    assert list(A.columns) == list(CLASES.values())


def test_zona_dibujada_es_subconjunto(est):
    s = datos.serie_clases(True, est)
    lat, lon = geo.centro()
    pol = [(lat - .01, lon - .01), (lat - .01, lon + .01), (lat + .01, lon + .01), (lat + .01, lon - .01)]
    zona = geo.mascara_poligono(pol)
    total = cambios.Resultado(s[0], s[-1], 10)
    parcial = cambios.Resultado(s[0], s[-1], 10, zona=zona)
    assert 0 < parcial.area_total < total.area_total


def test_reproyeccion_wgs84(est):
    rgba = datos.rgb_anio(datos.anios(est)[-1], est=est)
    w = geo.a_wgs84(rgba)
    assert w.shape[2] == 4 and w[..., 3].any()
    (s, o), (n, e) = geo.limites()
    assert -16.2 < s < n < -15.6 and -70.3 < o < e < -69.8


def test_informes_se_generan(est):
    an = datos.anios(est)
    s = datos.serie_clases(True, est)
    r = cambios.Resultado(s[0], s[-1], 10)
    serie = cambios.areas(s, an)
    pdf = informes.pdf(an[0], an[-1], r, serie, list(informes.SECCIONES), "prueba", "Ciudad completa", est)
    assert pdf[:4] == b"%PDF" and len(pdf) > 50_000
    assert informes.excel(an[0], an[-1], r, serie, est)[:2] == b"PK"


def test_metricas_del_modelo_bien_formadas():
    met = informes.metricas_modelo()
    if met is None:
        pytest.skip("sin metricas.json")
    assert 0 < met["exactitud"] <= 1
    assert datos.estaciones_modelo()
    json.dumps(met)


def test_sectores_suman_el_total():
    from terra import cambios, datos, sectores

    est = "SECA"
    s = datos.serie_clases(True, est)
    r = cambios.Resultado(s[0], s[-1], 10)
    tab = sectores.por_sector(r)
    dist = sectores.por_distancia(r)
    assert list(tab.index) == sectores.SECTORES
    assert abs(tab["Nuevo construido (km²)"].sum() - r.nuevo_construido) < 1e-6
    assert abs(dist["Nuevo construido (km²)"].sum() - r.nuevo_construido) < 1e-6
    assert abs(tab["% del nuevo construido"].sum() - 100) < 1e-6
    sector, distancia, (f, c), _ = sectores.malla()
    assert sector[int(f), int(c)] == 0 and distancia[int(f), int(c)] < 0.02   # la plaza cae en el centro
    assert "sector" in sectores.texto(tab, dist)
