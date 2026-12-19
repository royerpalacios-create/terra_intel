"""04 · Detección de cambios territoriales: proceso guiado, resultado visual, estadísticas y exportación."""
import base64
import json

import numpy as np
from nicegui import app, ui

from ... import cambios, datos, geo, historial, sectores
from ...config import CLASES, CLASES_CORTAS, area, colores, fmt, hexa, info_estacion, preferencias
from ..marco import aviso_estacion, chip, img, kpi, leyenda, pagina, sin_modelo_o_datos, tabla_html


def _data_url(rgb: np.ndarray) -> str:
    return "data:image/png;base64," + base64.b64encode(geo.png(rgb)).decode()


def _recorte(mascara: np.ndarray | None, margen: int = 20):
    if mascara is None or not mascara.any():
        return slice(None), slice(None)
    f, c = np.where(mascara)
    return slice(max(f.min() - margen, 0), f.max() + margen), slice(max(c.min() - margen, 0), c.max() + margen)


def _poligono_de_geojson(contenido: bytes):
    """Primer polígono de un GeoJSON (coordenadas lon/lat WGS84) → [[lat, lon], …]."""
    g = json.loads(contenido.decode("utf-8"))
    feats = g.get("features", [g])
    for f in feats:
        geom = f.get("geometry", f)
        if geom.get("type") == "Polygon":
            return [[y, x] for x, y in geom["coordinates"][0][:-1]]
        if geom.get("type") == "MultiPolygon":
            return [[y, x] for x, y in geom["coordinates"][0][0][:-1]]
    raise ValueError("El archivo no tiene polígonos")


@ui.page("/deteccion")
def deteccion():
    with pagina("deteccion", "Detección de cambios territoriales") as _:
        if not sin_modelo_o_datos():
            return
        p = preferencias()
        pedido = app.storage.user.pop("deteccion", None) or {}
        if pedido.get("est") and pedido["est"] != datos.actual() and pedido["est"] in datos.estaciones():
            datos.fijar_estacion(pedido["est"])   # al reabrir un análisis del historial de otra estación
            app.storage.user["deteccion"] = pedido
            ui.navigate.reload()
            return
        est = datos.actual()
        an = datos.anios(est)
        zona = pedido.get("zona") or app.storage.user.get("zona")
        st = {"area": pedido.get("area") or ("zona" if zona else "ciudad"),
              "a0": pedido.get("a0", an[0]), "a1": pedido.get("a1", an[-1]),
              "suav": pedido.get("suav", bool(p["suavizado"])), "min": pedido.get("min", int(p["min_pixeles"])),
              "hacia": 0, "zona": zona, "res": None}
        if st["area"] != "ciudad" and not zona:
            st["area"] = "ciudad"

        with ui.row().classes("w-full no-wrap gap-0 ti-estirar").style("min-height:calc(100vh - 56px)"):
            with ui.column().classes("gap-4 p-4").style("width:300px;flex-shrink:0;background:var(--ti-panel);border-right:1px solid var(--ti-borde)"):
                with ui.row().classes("items-center gap-2"):
                    ui.html('<span class="ti-paso">1</span>', sanitize=False)
                    ui.label("Área de análisis").classes("ti-titulo")
                opciones = {"ciudad": "Toda la ciudad (sin lago)", "zona": "Zona dibujada en el explorador", "archivo": "Cargar límite (.geojson)"}
                radio = ui.radio(opciones, value=st["area"], on_change=lambda e: st.update(area=e.value)).props("dense")
                zona_txt = ui.label(st["zona"]["nombre"] if st["zona"] else "Aún no hay zona: dibújala en el Explorador geográfico.").classes("text-xs ti-suave pl-7")

                async def subir(e):
                    try:
                        contenido = await e.file.read() if hasattr(e, "file") else e.content.read()
                        pts = _poligono_de_geojson(contenido)
                        sup, _ = geo.medidas_poligono(pts)
                        st["zona"] = {"puntos": pts, "superficie": sup, "nombre": f"Límite cargado ({area(sup)})"}
                        st["area"] = "archivo"
                        radio.value = "archivo"
                        zona_txt.set_text(st["zona"]["nombre"])
                        ui.notify("Límite cargado", type="positive")
                    except Exception as ex:  # noqa: BLE001
                        ui.notify(f"No se pudo leer el archivo: {ex}", type="negative")

                ui.upload(on_upload=subir, auto_upload=True, max_files=1).props('accept=".geojson,.json" flat dense label="Límite en GeoJSON (WGS84)"').classes("ti-subir")
                with ui.row().classes("items-center gap-2"):
                    ui.html('<span class="ti-paso">2</span>', sanitize=False)
                    ui.label("Periodos").classes("ti-titulo")
                ui.label(f"{info_estacion(est)['nombre']} ({info_estacion(est)['meses']}) de cada año. "
                         "Cambia la estación arriba a la derecha.").classes("text-xs ti-suave")
                with ui.row().classes("w-full no-wrap gap-2"):
                    ui.select({a: datos.etiqueta(a, est) for a in an}, value=st["a0"], label="Inicial", on_change=lambda e: st.update(a0=e.value)).props("outlined dense").classes("flex-1")
                    ui.select({a: datos.etiqueta(a, est) for a in an}, value=st["a1"], label="Final", on_change=lambda e: st.update(a1=e.value)).props("outlined dense").classes("flex-1")
                aviso_estacion(est, compacto=True)
                with ui.row().classes("items-center gap-2"):
                    ui.html('<span class="ti-paso">3</span>', sanitize=False)
                    ui.label("Filtros de ruido").classes("ti-titulo")
                ui.switch("Suavizado temporal (3 años)", value=st["suav"], on_change=lambda e: st.update(suav=e.value))
                ha = ui.label().classes("text-xs ti-suave")
                ui.slider(min=1, max=50, value=st["min"], on_change=lambda e: (st.update(min=int(e.value)), ha.set_text(_txt_min(e.value)))).props("label")
                ha.set_text(_txt_min(st["min"]))
                ui.button("Ejecutar detección", icon="play_arrow", on_click=lambda: ejecutar()).props("unelevated color=primary text-color=dark size=md").classes("w-full")
                ui.label("El suavizado evita que un error del modelo en un solo año cuente como cambio; el tamaño mínimo descarta manchas pequeñas.").classes("text-xs ti-suave")
            resultados = ui.column().classes("flex-1 min-w-0 p-5 gap-4")

        with resultados:
            with ui.column().classes("ti-panel p-8 items-center w-full gap-2"):
                ui.icon("change_circle").classes("text-[48px]").style("color:var(--ti-acento)")
                ui.label("Elige el área y los dos periodos, y pulsa «Ejecutar detección».").classes("text-base")
                ui.label("Verás las dos imágenes, las zonas que cambiaron, la superficie modificada y su porcentaje.").classes("ti-suave text-sm")

        def ejecutar():
            if st["a0"] >= st["a1"]:
                ui.notify("El año final debe ser posterior al inicial", type="warning")
                return
            if st["area"] in ("zona", "archivo") and not st["zona"]:
                ui.notify("No hay zona: dibújala en el explorador o carga un GeoJSON", type="warning")
                return
            mascara = geo.mascara_poligono(st["zona"]["puntos"]) if st["area"] != "ciudad" else None
            s = datos.serie_clases(st["suav"], est)
            res = cambios.Resultado(s[an.index(st["a0"])], s[an.index(st["a1"])], st["min"], zona=mascara)
            st["res"], st["mascara"] = res, mascara
            nombre = st["zona"]["nombre"] if mascara is not None else "Ciudad completa"
            mini = geo.png(_miniatura(res, mascara))
            tab = sectores.por_sector(res)
            nuevo = tab["Nuevo construido (km²)"].drop("Centro")
            st["sectores"], st["distancias"] = tab, sectores.por_distancia(res)
            item = historial.guardar("Detección", f"{nombre} · cambios · {info_estacion(est)['corto'].lower()}", {
                "est": est, "a0": st["a0"], "a1": st["a1"], "suav": st["suav"], "min": st["min"], "area": st["area"],
                "zona": st["zona"] if mascara is not None else None},
                {"area_total": res.area_total, "area_cambio": res.area_cambio, "pct": res.pct_cambio,
                 "nuevo_construido": res.nuevo_construido, "neto_construido": res.neto_construido,
                 "sector_principal": nuevo.idxmax() if nuevo.max() > 0.005 else ""}, mini)
            st["id"] = item["id"]
            mostrar()

        def mostrar():
            res, mascara = st["res"], st["mascara"]
            fs, cs = _recorte(mascara)
            pal = colores()
            rgb0 = geo.mezclar(datos.rgb_anio(st["a0"], est=est), np.zeros((1, 1, 4), np.uint8), 0)[fs, cs]
            rgb1 = geo.mezclar(datos.rgb_anio(st["a1"], est=est), np.zeros((1, 1, 4), np.uint8), 0)[fs, cs]
            capa = geo.colorear_cambio(res, st["hacia"] or None)
            base = datos.rgb_anio(st["a1"], est=est).copy()
            base[..., :3] = (base[..., :3] * 0.35 + 30).astype(np.uint8)
            res_img = geo.mezclar(base, capa, 1.0)
            if mascara is not None:
                borde = mascara ^ _erosion(mascara)
                res_img[borde] = (242, 193, 78)
                rgb0[borde[fs, cs]] = (242, 193, 78)
                rgb1[borde[fs, cs]] = (242, 193, 78)
            img_sect = sectores.imagen_nuevo(res, claro=False)
            if mascara is not None:
                img_sect[borde] = (242, 193, 78)
            img_sect = sectores.dibujar(img_sect)[fs, cs]
            res_img = res_img[fs, cs]
            tab, dist = st["sectores"], st["distancias"]
            resultados.clear()
            with resultados:
                with ui.row().classes("w-full items-center gap-3"):
                    ui.label(f"Resultado · {datos.etiqueta(st['a0'], est)} → {datos.etiqueta(st['a1'], est)}").classes("text-lg font-semibold")
                    chip("Análisis completado · guardado en el historial", "ok")
                    if not datos.validada(est):
                        chip("Estación no validada · orientativo", "aviso")
                    ui.space()
                    ui.select({0: "Todos los cambios", **{k: f"Solo hacia {CLASES[k].lower()}" for k in CLASES}}, value=st["hacia"],
                              on_change=lambda e: (st.update(hacia=e.value), mostrar())).props("outlined dense").classes("w-56")
                with ui.tabs().classes("w-full").props("align=left dense") as tabs:
                    t1 = ui.tab("Lado a lado")
                    t2 = ui.tab("Deslizador")
                with ui.tab_panels(tabs, value=t1).classes("w-full").style("background:transparent"):
                    with ui.tab_panel(t1).classes("p-0"):
                        with ui.element("div").classes("grid gap-3 w-full").style("grid-template-columns:repeat(3,minmax(0,1fr))"):
                            for titulo, arr, borde in ((f"Imagen inicial · {datos.etiqueta(st['a0'], est).lower()}", rgb0, "var(--ti-borde)"),
                                                       (f"Imagen final · {datos.etiqueta(st['a1'], est).lower()}", rgb1, "var(--ti-borde)"),
                                                       ("Resultado · zonas con cambio", res_img, "var(--ti-acento)")):
                                with ui.column().classes("gap-1 min-w-0"):
                                    ui.label(titulo).classes("text-xs font-semibold ti-tenue")
                                    with ui.element("div").classes("w-full flex justify-center").style(f"height:400px;background:var(--ti-mapa);border:1px solid {borde};border-radius:8px;overflow:hidden"):
                                        img(_data_url(arr), "height:100%;width:auto;max-width:100%;object-fit:contain", titulo)
                    with ui.tab_panel(t2).classes("p-0"):
                        _deslizador(rgb0, rgb1, res_img, st, est)
                leyenda(extra=[("#4a5a60", "Sin cambio")] + ([("#F2C14E", "Límite de la zona")] if mascara is not None else []))
                with ui.element("div").classes("grid gap-3 w-full").style("grid-template-columns:repeat(4,minmax(0,1fr))"):
                    kpi("Superficie modificada", area(res.area_cambio), f"de {area(res.area_total)} analizados")
                    kpi("Porcentaje de cambio", f"{fmt(res.pct_cambio, 1)} %")
                    kpi("Nueva área construida", area(res.nuevo_construido), color_valor="#F28B82")
                    kpi("Cambio neto de construido", ("+" if res.neto_construido >= 0 else "") + area(res.neto_construido))
                with ui.element("div").classes("grid gap-3 w-full").style("grid-template-columns:minmax(0,1.25fr) minmax(0,1fr)"):
                    with ui.column().classes("ti-panel p-4 gap-2 min-w-0"):
                        ui.label(f"Matriz de transición {st['a0']} → {st['a1']} (km²)").classes("ti-titulo")
                        m = res.matriz.values
                        filas = [[CLASES_CORTAS[i + 1]] + [fmt(v) for v in m[i]] for i in range(4)]

                        def estilo(i, j):
                            if i == j:
                                return "color:var(--ti-suave)"
                            return "color:#F28B82;font-weight:600" if j == 0 and m[i, j] > 0.05 else ""

                        ui.html(tabla_html(["Desde \\ Hacia"] + [CLASES_CORTAS[k] for k in CLASES], filas,
                                           ["28%", "18%", "18%", "18%", "18%"], estilo), sanitize=False).classes("w-full")
                        ui.label("Filas: clase en el año inicial · columnas: clase en el año final · diagonal: sin cambio.").classes("text-[11px] ti-suave")
                    with ui.column().classes("ti-panel p-4 gap-1 min-w-0"):
                        ui.label("Ganancia y pérdida por clase (km²)").classes("ti-titulo")
                        r = res.resumen
                        ui.echart({
                            "grid": {"left": 96, "right": 20, "top": 8, "bottom": 24},
                            "xAxis": {"type": "value", "axisLabel": {"color": "#9AABB1"}, "splitLine": {"lineStyle": {"color": "#2A3A40"}}},
                            "yAxis": {"type": "category", "inverse": True, "data": [CLASES_CORTAS[k] for k in CLASES], "axisLabel": {"color": "#B8C6CB"}},
                            "tooltip": {"trigger": "axis", "valueFormatter": "(v) => Math.abs(v).toFixed(2) + ' km²'"},
                            "series": [
                                {"type": "bar", "stack": "t", "name": "Pérdida", "data": [round(-v, 3) for v in r["Pérdida"]], "itemStyle": {"color": "#6F8389"}},
                                {"type": "bar", "stack": "t", "name": "Ganancia",
                                 "data": [{"value": round(v, 3), "itemStyle": {"color": hexa(pal[k])}} for k, v in zip(CLASES, r["Ganancia"])]}],
                        }).style("height:190px")
                        ui.label("Gris: pérdida · color: ganancia. Vegetación y suelo desnudo varían con las lluvias de cada año.").classes("text-[11px] ti-suave")
                _panel_sectores(img_sect, tab, dist, st, est)
                with ui.row().classes("w-full gap-2 items-center"):
                    ui.label("Exportar").classes("ti-titulo mr-2")
                    ui.button("Mapa de cambios (PNG)", icon="image", on_click=lambda: ui.download.content(geo.png(res_img), f"cambios_{est.lower()}_{st['a0']}_{st['a1']}.png")).props("outline dense no-caps")
                    ui.button("Matriz (CSV)", icon="table_view", on_click=lambda: ui.download.content(res.matriz.round(4).to_csv().encode("utf-8-sig"), f"matriz_{est.lower()}_{st['a0']}_{st['a1']}.csv")).props("outline dense no-caps")
                    ui.button("Por sector (CSV)", icon="explore", on_click=lambda: ui.download.content(_csv_sectores(tab, dist), f"sectores_{est.lower()}_{st['a0']}_{st['a1']}.csv")).props("outline dense no-caps")
                    ui.button("Transiciones (GeoTIFF)", icon="map", on_click=lambda: ui.download.content(geo.geotiff(res.codigo(), "decenas=clase inicial, unidades=clase final, 0=sin cambio"), f"transiciones_{est.lower()}_{st['a0']}_{st['a1']}.tif")).props("outline dense no-caps")
                    ui.button("Zonas con cambio (GeoJSON)", icon="polyline", on_click=lambda: ui.download.content(geo.geojson_cambios(res, {0: "", **CLASES}), f"zonas_cambio_{est.lower()}_{st['a0']}_{st['a1']}.geojson")).props("outline dense no-caps")
                    ui.space()

                    def informe():
                        app.storage.user["informe"] = st["id"]
                        ui.navigate.to("/informes")

                    ui.button("Generar informe", icon="description", on_click=informe).props("unelevated color=primary text-color=dark no-caps")

        if pedido.get("autorun"):
            ui.timer(0.05, ejecutar, once=True)


def _csv_sectores(tab, dist) -> bytes:
    import pandas as pd

    t = pd.concat([tab.assign(Tipo="Sector"), dist.rename_axis("Sector").assign(Tipo="Distancia a la plaza")])
    return t.round(4).to_csv().encode("utf-8-sig")


def _panel_sectores(img_sect, tab, dist, st, est):
    """¿Dónde ocurrieron los cambios? Sectores cardinales desde la Plaza de Armas y anillos de distancia."""
    tab = tab[tab["Área analizada (km²)"] > 0.01]
    nuevo = tab["Nuevo construido (km²)"]
    top = nuevo.drop("Centro", errors="ignore").idxmax() if nuevo.max() > 0.005 else None
    with ui.column().classes("ti-panel p-4 gap-3 w-full"):
        with ui.row().classes("w-full items-center gap-3"):
            ui.icon("explore").classes("text-[22px]").style("color:var(--ti-acento)")
            ui.label("¿Dónde ocurrieron los cambios?").classes("text-base font-semibold")
            if top:
                chip(f"Mayor crecimiento: {top.lower()}", "ok")
        ui.label(sectores.texto(st["sectores"], dist)).classes("text-sm").style("line-height:1.5")
        with ui.element("div").classes("grid gap-4 w-full").style("grid-template-columns:minmax(0,0.8fr) minmax(0,1fr) minmax(0,1.35fr)"):
            with ui.column().classes("gap-1 min-w-0"):
                ui.label("Rojo: nuevo construido · gris: construido que ya existía").classes("text-xs font-semibold ti-tenue")
                with ui.element("div").classes("w-full flex justify-center").style("height:380px;background:var(--ti-mapa);border:1px solid var(--ti-borde);border-radius:8px;overflow:hidden"):
                    img(_data_url(img_sect), "height:100%;width:auto;max-width:100%;object-fit:contain", "Sectores")
                ui.label(f"C = centro (radio {fmt(sectores.RADIO_CENTRO_KM, 0)} km). Cada sector abarca 45° desde la plaza hasta el borde del área.").classes("text-[11px] ti-suave")
            with ui.column().classes("gap-1 min-w-0"):
                ui.label("Nuevo construido por dirección (km²)").classes("text-xs font-semibold ti-tenue")
                ui.echart(sectores.rosa_echart(st["sectores"])).style("height:250px")
                ui.label("Distancia a la Plaza de Armas").classes("text-xs font-semibold ti-tenue mt-1")
                ui.echart({
                    "grid": {"left": 44, "right": 10, "top": 10, "bottom": 40},
                    "xAxis": {"type": "category", "data": list(dist.index), "axisLabel": {"color": "#9AABB1", "fontSize": 10, "interval": 0, "rotate": 20}},
                    "yAxis": {"type": "value", "axisLabel": {"color": "#9AABB1", "fontSize": 10}, "splitLine": {"lineStyle": {"color": "#2A3A40"}}},
                    "tooltip": {"trigger": "axis", "valueFormatter": "(v) => v.toFixed(2) + ' km²'"},
                    "series": [{"type": "bar", "name": "Nuevo construido", "data": [round(float(v), 3) for v in dist["Nuevo construido (km²)"]],
                                "itemStyle": {"color": "#F28B82", "borderRadius": [3, 3, 0, 0]}}],
                }).style("height:150px")
            with ui.column().classes("gap-1 min-w-0"):
                ui.label(f"Estadísticas por sector · {datos.etiqueta(st['a0'], est)} → {datos.etiqueta(st['a1'], est)}").classes("text-xs font-semibold ti-tenue")
                filas = [[s, fmt(r["Nuevo construido (km²)"]), f"{fmt(r['% del nuevo construido'], 0)} %",
                          fmt(r["Superficie con cambio (km²)"]), f"{fmt(r['% del sector que cambió'], 1)} %"] for s, r in tab.iterrows()]
                nombres = list(tab.index)

                def estilo(i, j):
                    return "color:#F28B82;font-weight:700" if nombres[i] == top else ""

                ui.html(tabla_html(["Sector", "Nuevo construido km²", "% del nuevo", "Cambio total km²", "% del sector"],
                                   filas, ["24%", "20%", "16%", "20%", "20%"], estilo), sanitize=False).classes("w-full")
                ui.label("«% del nuevo»: parte del nuevo construido de toda el área que cae en el sector. «% del sector»: cuánto del sector cambió de cobertura (cualquier clase). "
                         "El este es casi todo lago, por eso tiene poca superficie analizada. "
                         "El CSV «Por sector» trae además el construido perdido y la superficie analizada.").classes("text-[11px] ti-suave")


def _txt_min(px):
    return f"Tamaño mínimo de un cambio: {int(px)} píxeles = {fmt(px / 100, 2)} ha"


def _erosion(m):
    from scipy import ndimage

    return ndimage.binary_erosion(m, iterations=2)


def _miniatura(res, mascara):
    fs, cs = _recorte(mascara)
    capa = geo.colorear_cambio(res, fondo=(60, 72, 78))
    out = geo.mezclar(np.zeros(capa.shape, np.uint8), capa, 1.0)[fs, cs]
    from PIL import Image

    im = Image.fromarray(out)
    im.thumbnail((180, 260))
    return np.asarray(im)


def _deslizador(rgb0, rgb1, res_img, st, est):
    u0, u1, ur = _data_url(rgb0), _data_url(rgb1), _data_url(res_img)
    h = 480
    w = round(h * rgb0.shape[1] / rgb0.shape[0])
    estado = {"cambios": False}
    with ui.row().classes("w-full no-wrap gap-4 items-start"):
        with ui.element("div").classes("relative flex-shrink-0").style(f"width:{w}px;height:{h}px;background:var(--ti-mapa);border-radius:8px;overflow:hidden"):
            final = img(u1, f"position:absolute;inset:0;width:{w}px;height:{h}px")
            tapa = ui.element("div").style(f"position:absolute;left:0;top:0;height:{h}px;width:50%;overflow:hidden")
            with tapa:
                img(u0, f"width:{w}px;height:{h}px;max-width:none")
            linea = ui.element("div").style(f"position:absolute;top:0;left:50%;width:2px;height:{h}px;background:#E7EEF0")
        with ui.column().classes("gap-3 flex-1"):
            ui.label(f"Izquierda: {datos.etiqueta(st['a0'], est)} · derecha: {datos.etiqueta(st['a1'], est)}").classes("text-sm font-semibold")

            def mover(v):
                tapa.style(f"width:{v}%")
                linea.style(f"left:{v}%")

            ui.slider(min=0, max=100, value=50, on_change=lambda e: mover(e.value)).classes("w-full")

            def alternar(v):
                final._props["src"] = ur if v else u1
                final.update()

            ui.switch("Mostrar cambios en la imagen final", on_change=lambda e: alternar(e.value))
            ui.label("Mueve el deslizador sobre los bordes de la ciudad para ver dónde creció.").classes("text-xs ti-suave")
