"""09 · Generación de informes y exportación de capas."""
from datetime import datetime

from nicegui import app, run, ui

from ... import cambios, datos, geo, historial, informes
from ...config import CLASES, USUARIO, area, fmt, info_estacion, preferencias
from .. import capas
from ..marco import aviso_estacion, img, pagina, sin_modelo_o_datos


@ui.page("/informes")
def pantalla_informes():
    with pagina("informes", "Generación y exportación de informes"):
        if not sin_modelo_o_datos():
            return
        p = preferencias()
        est_act = datos.actual()
        an = datos.anios(est_act)
        items = [d for d in historial.listar() if d["tipo"] == "Detección" and d["parametros"].get("est", "SECA") in datos.estaciones()]
        opciones = {"actual": f"Ciudad completa · {datos.etiqueta(an[0])} → {datos.etiqueta(an[-1])} (rápido)"}
        opciones.update({d["id"]: f"{d['nombre']} · {d['parametros']['a0']}→{d['parametros']['a1']} · {d['fecha']}" for d in items})
        elegido = app.storage.user.pop("informe", None)
        st = {"analisis": elegido if elegido in opciones else "actual", "secciones": set(informes.SECCIONES), "formato": "pdf", "autor": ""}

        with ui.row().classes("w-full no-wrap gap-0 ti-estirar").style("min-height:calc(100vh - 56px)"):
            with ui.column().classes("gap-4 p-4").style("width:310px;flex-shrink:0;background:var(--ti-panel);border-right:1px solid var(--ti-borde)"):
                ui.label("1 · Análisis").classes("ti-titulo")
                ui.select(opciones, value=st["analisis"], on_change=lambda e: (st.update(analisis=e.value), vista())).props("outlined dense").classes("w-full")
                ui.label("2 · Contenido").classes("ti-titulo")
                for k, n in informes.SECCIONES.items():
                    ui.checkbox(n, value=True, on_change=lambda e, k=k: st["secciones"].add(k) if e.value else st["secciones"].discard(k)).props("dense")
                ui.label("3 · Formato").classes("ti-titulo")
                ui.toggle({"pdf": "PDF", "word": "Word", "excel": "Excel"}, value="pdf", on_change=lambda e: st.update(formato=e.value)).props("no-caps spread").classes("w-full")
                ui.input("Autor", placeholder="Nombre del autor", on_change=lambda e: st.update(autor=e.value)).props("outlined dense").classes("w-full")
                boton = ui.button("Generar informe", icon="description", on_click=lambda: generar()).props("unelevated color=primary text-color=dark size=md no-caps").classes("w-full")
            with ui.column().classes("flex-1 min-w-0 items-center p-6").style("background:var(--ti-mapa)"):
                hoja = ui.column().classes("gap-3 p-8").style("width:600px;background:#fff;color:#1F2A2E;border-radius:4px")
            with ui.column().classes("gap-2 p-4").style("width:290px;flex-shrink:0;background:var(--ti-panel);border-left:1px solid var(--ti-borde)"):
                ui.label("Exportar capas y datos").classes("ti-etiqueta")
                anio_capa = ui.select({a: f"Clasificación {datos.etiqueta(a).lower()}" for a in an}, value=an[-1], label="Año").props("outlined dense").classes("w-full")
                for nombre, formato, fn in [
                    ("Clasificación del año", "GeoTIFF · 10 m", lambda: (geo.geotiff(datos.clases(anio_capa.value), "0 sin dato/lago, 1 construido, 2 veg. natural, 3 cultivos, 4 suelo desnudo"), f"clasificacion_{est_act.lower()}_{anio_capa.value}.tif")),
                    ("Mapa de cambios", "GeoTIFF · transiciones", lambda: (geo.geotiff(resultado()[0].codigo(), "decenas=clase inicial, unidades=clase final"), f"transiciones_{resultado()[1]}_{resultado()[2]}.tif")),
                    ("Zonas con cambio", "GeoJSON · polígonos", lambda: (geo.geojson_cambios(resultado()[0], {0: "", **CLASES}), f"zonas_cambio_{resultado()[1]}_{resultado()[2]}.geojson")),
                    ("Año de urbanización", "GeoTIFF", lambda: (geo.geotiff(cambios.anio_urbanizacion(datos.serie_clases(bool(p["suavizado"])), an, int(p["min_pixeles"])), "año de urbanización (0 = no)"), f"anio_urbanizacion_{est_act.lower()}.tif")),
                    ("Áreas por clase y año", "CSV", lambda: (cambios.areas(datos.serie_clases(bool(p["suavizado"])), an).round(4).to_csv().encode("utf-8-sig"), f"areas_por_anio_{est_act.lower()}.csv")),
                ]:
                    with ui.row().classes("ti-panel2 w-full items-center no-wrap gap-2 p-2").style("border:1px solid var(--ti-borde)"):
                        with ui.column().classes("gap-0 flex-1 min-w-0"):
                            ui.label(nombre).classes("text-[13px] font-semibold")
                            ui.label(formato).classes("text-[11px] ti-suave")
                        ui.button(icon="download", on_click=lambda fn=fn: ui.download.content(*fn())).props("flat round dense color=primary").tooltip("Descargar")
                ui.label("GeoTIFF y GeoJSON van en UTM 19S (EPSG:32719) y se abren en QGIS o ArcGIS. "
                         "Las capas de cambio usan el análisis elegido a la izquierda.").classes("text-[11px] ti-suave")

        def parametros():
            if st["analisis"] == "actual":
                return {"est": est_act, "a0": an[0], "a1": an[-1], "suav": bool(p["suavizado"]), "min": int(p["min_pixeles"]), "zona": None}, "Ciudad completa"
            d = next(x for x in historial.listar() if x["id"] == st["analisis"])
            prm = d["parametros"]
            return prm, (prm["zona"]["nombre"] if prm.get("zona") else "Ciudad completa")

        def resultado():
            prm, _ = parametros()
            e = prm.get("est", "SECA")
            ae = datos.anios(e)
            s = datos.serie_clases(bool(prm["suav"]), e)
            mascara = geo.mascara_poligono(prm["zona"]["puntos"]) if prm.get("zona") else None
            return cambios.Resultado(s[ae.index(prm["a0"])], s[ae.index(prm["a1"])], int(prm["min"]), zona=mascara), prm["a0"], prm["a1"]

        def est_sel() -> str:
            return parametros()[0].get("est", "SECA")

        def vista():
            res, a0, a1 = resultado()
            _, zona = parametros()
            e = est_sel()
            hoja.clear()
            with hoja:
                with ui.row().classes("w-full items-center no-wrap gap-3 pb-2").style("border-bottom:2px solid #1D6E77"):
                    img("/assets/logo.png", "width:56px;height:56px;object-fit:contain")
                    with ui.column().classes("gap-0"):
                        ui.label("TERRA INTEL · INFORME DE DETECCIÓN DE CAMBIOS").classes("text-[10px] font-bold").style("color:#1D6E77;letter-spacing:1px")
                        ui.label(f"{zona}, Puno · {datos.etiqueta(a0, e)} → {datos.etiqueta(a1, e)}").classes("text-lg font-bold")
                        ui.label(f"Sentinel-2 L2A · {info_estacion(e)['nombre'].lower()} · modelo U-Net · lago Titicaca excluido · {datetime.now():%d/%m/%Y}").classes("text-[10px]").style("color:#5A6B71")
                with ui.element("div").classes("grid gap-2 w-full").style("grid-template-columns:repeat(4,minmax(0,1fr))"):
                    for t, v in [("Área analizada", area(res.area_total)), ("Superficie modificada", area(res.area_cambio)),
                                 ("Porcentaje de cambio", f"{fmt(res.pct_cambio, 1)} %"), ("Nueva área construida", area(res.nuevo_construido))]:
                        with ui.column().classes("gap-0 p-2 rounded").style("background:#EEF4F5"):
                            ui.label(t).classes("text-[9px]").style("color:#5A6B71")
                            ui.label(v).classes("text-sm font-bold")
                with ui.element("div").classes("grid gap-2 w-full").style("grid-template-columns:repeat(3,minmax(0,1fr))"):
                    for u, t in [(capas.url("rgb", a0, est=e), f"Imagen inicial · {datos.etiqueta(a0, e).lower()}"), (capas.url("rgb", a1, est=e), f"Imagen final · {datos.etiqueta(a1, e).lower()}"),
                                 (capas.url("cambio", a0, a1, fondo=1, suav=int(res is not None and parametros()[0]["suav"]), min=parametros()[0]["min"], est=e), "Cambios detectados")]:
                        with ui.column().classes("gap-1"):
                            img(u, "width:100%;aspect-ratio:7/10;object-fit:cover;background:#E9EEF0", t)
                            ui.label(t).classes("text-[9px]").style("color:#5A6B71")
                if not datos.validada(e):
                    ui.label(informes.limites(e).split(". ")[-1]).classes("text-[10px] p-2 rounded").style("background:#FDF1DC;color:#6B4A10")
                ui.label(informes._texto_resumen(datos.etiqueta(a0, e), datos.etiqueta(a1, e), res, res.area_total)).classes("text-[11px]").style("color:#3A4A50;line-height:1.5")
                ui.label("Vista previa de la primera página. El informe completo incluye las secciones elegidas.").classes("text-[10px]").style("color:#8A9A9F")

        async def generar():
            boton.disable()
            n = ui.notification("Generando informe…", spinner=True, timeout=None)
            res, a0, a1 = resultado()
            _, zona = parametros()
            sec = [k for k in informes.SECCIONES if k in st["secciones"]]
            e = est_sel()
            serie = cambios.areas(datos.serie_clases(bool(parametros()[0]["suav"]), e), datos.anios(e))
            base = f"Terra_Intel_informe_{e.lower()}_{a0}_{a1}_{datetime.now():%Y%m%d_%H%M}"
            if st["formato"] == "pdf":
                contenido = await run.io_bound(informes.pdf, a0, a1, res, serie, sec, st["autor"], zona, e)
                nombre = base + ".pdf"
            elif st["formato"] == "word":
                contenido = await run.io_bound(informes.word, a0, a1, res, sec, st["autor"], zona, e)
                nombre = base + ".docx"
                if contenido is None:
                    n.dismiss()
                    boton.enable()
                    ui.notify("Para Word instala python-docx (pip install python-docx)", type="warning")
                    return
            else:
                contenido = await run.io_bound(informes.excel, a0, a1, res, serie, e)
                nombre = base + ".xlsx"
            carpeta = USUARIO / "informes"
            carpeta.mkdir(parents=True, exist_ok=True)
            (carpeta / nombre).write_bytes(contenido)
            n.dismiss()
            boton.enable()
            ui.download.content(contenido, nombre)
            ui.notify(f"Informe listo: {nombre} (copia en usuario/informes)", type="positive")

        vista()
