"""07 · Explorador del dataset."""
import json

import numpy as np
from nicegui import ui

from ... import datos
from ...config import COMPUESTOS, DATOS, KM2_PIXEL, area, fmt, info_estacion
from .. import capas
from ..marco import chip, img, pagina


@ui.page("/dataset")
def dataset():
    resumen = {}
    f = DATOS / "dataset_resumen.json"
    if f.exists():
        resumen = json.loads(f.read_text(encoding="utf-8"))

    def acciones():
        if resumen.get("pruebas"):
            t = resumen["pruebas"]
            chip(f"{t['PASS']} pruebas aprobadas · {t['WARNING']} aviso · {t['FAIL']} fallos", "ok" if t["FAIL"] == 0 else "mal")

    with pagina("dataset", "Explorador del dataset", acciones):
        catc = datos.catalogo_completo()
        cat = {(e, a): d for e, por_anio in catc.items() for a, d in por_anio.items()}
        an = list(cat)
        st = {"anio": an[-1] if an else None}
        with ui.element("div").classes("w-full px-5 pt-4 grid gap-3").style("grid-template-columns:repeat(6,minmax(0,1fr))"):
            pc = resumen.get("parches_compuestos", {})
            me = resumen.get("muestras_escena", {})
            for t, v in [("Productos verificados", fmt(resumen.get("productos_verificados", 0), 0)),
                         ("Fechas seleccionadas", fmt(resumen.get("fechas_seleccionadas", 0), 0)),
                         ("Compuestos estacionales", fmt(resumen.get("compuestos", 0), 0)),
                         ("Parches de compuestos", fmt(sum(pc.values()), 0)),
                         ("Muestras de escenas", fmt(sum(me.values()), 0)),
                         (f"Compuestos en la app · {len(catc)} estaciones", f"{len(an)}")]:
                with ui.column().classes("ti-panel px-4 py-2 gap-0"):
                    ui.label(t).classes("text-[11px] ti-suave")
                    ui.label(v).classes("text-xl font-bold")
        with ui.row().classes("w-full no-wrap gap-4 p-5 items-start"):
            with ui.column().classes("gap-3").style("width:240px;flex-shrink:0"):
                with ui.column().classes("ti-panel p-3 gap-2 w-full"):
                    ui.label("Fechas seleccionadas por año").classes("text-xs font-semibold")
                    fa = resumen.get("fechas_por_anio", {})
                    ui.echart({"grid": {"left": 28, "right": 6, "top": 8, "bottom": 22},
                               "xAxis": {"type": "category", "data": [k[2:] for k in fa], "axisLabel": {"color": "#9AABB1", "fontSize": 9}},
                               "yAxis": {"type": "value", "axisLabel": {"color": "#9AABB1", "fontSize": 9}, "splitLine": {"lineStyle": {"color": "#2A3A40"}}},
                               "tooltip": {"trigger": "axis"},
                               "series": [{"type": "bar", "data": list(fa.values()), "itemStyle": {"color": "#2FB3A4"}}]}).style("height:150px")
                with ui.column().classes("ti-panel p-3 gap-1 w-full"):
                    ui.label("Partición espacial").classes("text-xs font-semibold")
                    for k, v in resumen.get("parches_compuestos", {}).items():
                        with ui.row().classes("w-full justify-between text-xs"):
                            ui.label({"TRAIN": "Entrenamiento", "VALIDATION": "Validación", "TEST": "Prueba"}.get(k, k)).classes("ti-tenue")
                            ui.label(f"{fmt(v, 0)} parches").classes("ti-mono")
                    ui.label(resumen.get("particion", "")).classes("text-[11px] ti-suave pt-1")
                with ui.column().classes("ti-panel p-3 gap-1 w-full"):
                    ui.label("Etiquetas").classes("text-xs font-semibold")
                    ui.label(resumen.get("etiquetas", "")).classes("text-[11px] ti-suave")
            with ui.column().classes("flex-1 min-w-0 gap-2"):
                with ui.row().classes("items-center gap-3"):
                    ui.label("Compuestos Sentinel-2 disponibles en la app").classes("ti-titulo")
                    ui.label("serie SR · " + " · ".join(f"{info_estacion(e)['corto'].lower()} ({info_estacion(e)['meses']})" for e in catc)
                             ).classes("text-xs ti-suave")
                filas = []
                for (e, a), d in cat.items():
                    r10, _ = datos.leer(a, e)
                    n = r10[4][r10[4] > 0]
                    mb = sum(p.stat().st_size for p in d.values()) / 1e6
                    origen = "App" if str(d["R10"]).startswith(str(COMPUESTOS)) else "Drive"
                    nobs = int(np.median(n)) if n.size else 0
                    filas.append({"id": f"{e}-{a}", "est": e, "estacion": info_estacion(e)["corto"], "anio": a,
                                  "archivo": d["R10"].name.replace("_R10.tif", "").replace("S2PUNO_", ""),
                                  "nobs": nobs, "calidad": "Alta" if nobs >= 8 else ("Media" if nobs >= 4 else "Baja"),
                                  "area": area(n.size * KM2_PIXEL), "mb": f"{mb:.1f} MB", "origen": origen})
                cols = [{"name": "estacion", "label": "Estación", "field": "estacion", "align": "left", "sortable": True},
                        {"name": "anio", "label": "Año", "field": "anio", "align": "left", "sortable": True},
                        {"name": "nobs", "label": "Obs. por píxel (mediana)", "field": "nobs", "sortable": True},
                        {"name": "calidad", "label": "Calidad", "field": "calidad"},
                        {"name": "mb", "label": "Tamaño", "field": "mb"},
                        {"name": "origen", "label": "Origen", "field": "origen"}]
                t = ui.table(rows=filas, columns=cols, row_key="id", selection="single",
                             on_select=lambda e: e.selection and elegir((e.selection[0]["est"], e.selection[0]["anio"]))).classes("w-full").props("flat dense bordered")
                t.selected = [filas[-1]] if filas else []
                ui.label("Selecciona un año para ver la imagen. Puedes sumar los compuestos de tu Drive en Configuración → Carpeta del dataset.").classes("text-xs ti-suave")
            vista = ui.column().classes("ti-panel p-3 gap-2").style("width:290px;flex-shrink:0")

        def elegir(clave):
            e, a = clave
            st["anio"] = clave
            vista.clear()
            with vista:
                ui.label(f"Vista previa · {datos.etiqueta(a, e)}").classes("ti-etiqueta")
                with ui.element("div").classes("w-full flex justify-center").style("height:300px;background:var(--ti-mapa);border-radius:8px"):
                    img(capas.url("rgb", a, est=e), "height:300px;width:auto", f"Compuesto {datos.etiqueta(a, e)}")
                d = cat[clave]
                for k, v in [("Producto", "Sentinel-2 L2A"), ("Ventana", info_estacion(e)["meses"]), ("Bandas", "10 (10 m y 20 m)"), ("Sistema", datos.grilla()["crs"]),
                             ("Grilla", f"{datos.grilla()['ancho']} × {datos.grilla()['alto']} px"), ("Lago", "Excluido (máscara v2)")]:
                    with ui.row().classes("w-full justify-between text-xs"):
                        ui.label(k).classes("ti-tenue")
                        ui.label(v)
                with ui.row().classes("w-full no-wrap gap-2 pt-1"):
                    ui.button("Ver en el mapa", on_click=lambda: ui.navigate.to("/explorador")).props("unelevated color=primary text-color=dark no-caps dense").classes("flex-1")
                    ui.button("Descargar", on_click=lambda: ui.download.file(d["R10"])).props("outline no-caps dense").classes("flex-1")

        if an:
            elegir(an[-1])
