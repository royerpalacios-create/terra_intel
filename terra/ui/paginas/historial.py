"""08 · Historial de análisis."""
import base64

from nicegui import app, ui

from ... import datos, historial
from ...config import area, fmt
from ..marco import img, pagina


@ui.page("/historial")
def pantalla_historial():
    def acciones():
        ui.button("Nuevo análisis", icon="add", on_click=lambda: ui.navigate.to("/deteccion")).props("unelevated color=primary text-color=dark no-caps")

    with pagina("historial", "Historial de análisis", acciones):
        items = historial.listar()
        with ui.row().classes("w-full no-wrap gap-4 p-5 items-start"):
            with ui.column().classes("flex-1 min-w-0 gap-3"):
                if not items:
                    with ui.column().classes("ti-panel p-8 items-center w-full gap-2"):
                        ui.icon("history").classes("text-[44px]").style("color:var(--ti-acento)")
                        ui.label("Todavía no hay análisis guardados.").classes("text-base")
                        ui.label("Cada detección de cambios que ejecutes se guarda aquí automáticamente.").classes("ti-suave text-sm")
                    return
                filas = [{"id": d["id"], "nombre": d["nombre"], "tipo": d["tipo"],
                          "periodo": f"{_per(d['parametros'], 'a0')} → {_per(d['parametros'], 'a1')}",
                          "resultado": area(d["resultado"]["area_cambio"]) + f" · {fmt(d['resultado']['pct'], 1)} %",
                          "fecha": d["fecha"]} for d in items]
                cols = [{"name": "nombre", "label": "Análisis", "field": "nombre", "align": "left"},
                        {"name": "tipo", "label": "Tipo", "field": "tipo", "align": "left"},
                        {"name": "periodo", "label": "Periodo", "field": "periodo"},
                        {"name": "resultado", "label": "Superficie con cambio", "field": "resultado"},
                        {"name": "fecha", "label": "Fecha", "field": "fecha", "sortable": True}]
                t = ui.table(rows=filas, columns=cols, row_key="id", selection="single", pagination=12,
                             on_select=lambda e: e.selection and detalle(e.selection[0]["id"])).classes("w-full").props("flat bordered")
                t.selected = [filas[0]]
            panel = ui.column().classes("ti-panel p-4 gap-3").style("width:330px;flex-shrink:0")

        def detalle(id_):
            d = next(x for x in historial.listar() if x["id"] == id_)
            r, prm = d["resultado"], d["parametros"]
            panel.clear()
            with panel:
                ui.label("Detalle").classes("ti-etiqueta")
                ui.label(d["nombre"]).classes("text-base font-semibold")
                mini = historial.miniatura(d)
                if mini:
                    with ui.element("div").classes("w-full flex justify-center").style("height:240px;background:var(--ti-mapa);border-radius:8px"):
                        img("data:image/png;base64," + base64.b64encode(mini.read_bytes()).decode(), "height:240px;width:auto", "Miniatura")
                for k, v in [("Periodo", f"{_per(prm, 'a0')} → {_per(prm, 'a1')}"), ("Área analizada", area(r["area_total"])),
                             ("Superficie modificada", f"{area(r['area_cambio'])} · {fmt(r['pct'], 1)} %"),
                             ("Nueva área construida", area(r["nuevo_construido"])),
                             ("Filtros", f"{'suavizado 3 años · ' if prm['suav'] else ''}mín. {fmt(prm['min'] / 100, 2)} ha"),
                             ("Fecha", d["fecha"])]:
                    with ui.row().classes("w-full justify-between text-xs no-wrap"):
                        ui.label(k).classes("ti-tenue")
                        ui.label(v).classes("text-right")

                def reabrir():
                    app.storage.user["deteccion"] = {**{k: prm[k] for k in ("a0", "a1", "suav", "min")}, "area": prm.get("area", "ciudad"),
                                                     "zona": prm.get("zona"), "est": prm.get("est", "SECA"), "autorun": True}
                    ui.navigate.to("/deteccion")

                def informe():
                    app.storage.user["informe"] = d["id"]
                    ui.navigate.to("/informes")

                def borrar():
                    historial.borrar(d["id"])
                    ui.navigate.reload()

                with ui.element("div").classes("grid gap-2 w-full").style("grid-template-columns:1fr 1fr"):
                    ui.button("Reabrir", on_click=reabrir).props("unelevated color=primary text-color=dark no-caps")
                    ui.button("Generar informe", on_click=informe).props("outline no-caps")
                ui.button("Eliminar del historial", icon="delete", on_click=borrar).props("flat color=negative no-caps dense")

        detalle(items[0]["id"])


def _per(prm: dict, k: str) -> str:
    return datos.etiqueta(prm[k], prm.get("est", "SECA"))
