"""01 · Inicio y resumen."""
from nicegui import ui

from ... import cambios, datos
from ...config import CLASES, KM2_PIXEL, area, fmt, info_estacion, preferencias
from ...informes import metricas_modelo
from ...modelo import archivo_modelo
from .. import capas
from ..marco import aviso_estacion, kpi, leyenda, pagina, sin_modelo_o_datos


@ui.page("/")
def inicio():
    def acciones():
        ui.button("Nuevo análisis", icon="add", on_click=lambda: ui.navigate.to("/deteccion")).props("unelevated color=primary text-color=dark")

    with pagina("inicio", "Inicio y resumen", acciones):
        if not sin_modelo_o_datos():
            return
        p = preferencias()
        an = datos.anios()
        s = datos.serie_clases(bool(p["suavizado"]))
        A = cambios.areas(s, an)
        m, _, r2 = cambios.tendencia(A[CLASES[1]])
        tierra = float((s[-1] > 0).sum() * KM2_PIXEL)
        met = metricas_modelo()
        with ui.element("div").classes("w-full p-5 grid gap-5 items-stretch").style("grid-template-columns:minmax(0,1.55fr) minmax(0,1fr)"):
            with ui.column().classes("ti-panel gap-0 overflow-hidden"):
                with ui.row().classes("items-center w-full px-4 py-3 gap-3").style("border-bottom:1px solid var(--ti-borde)"):
                    ui.label("Área de estudio").classes("ti-titulo")
                    ui.label(f"Clasificación {datos.etiqueta(an[-1]).lower()} · lago Titicaca excluido").classes("text-xs ti-suave")
                    ui.space()
                    ui.link("Abrir en el explorador →", "/explorador").classes("text-sm font-semibold").style("color:var(--ti-acento)")
                with ui.element("div").classes("ti-mapa relative w-full flex-1").style("min-height:640px"):
                    ui.html(f"""<div style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);height:calc(100% - 40px);aspect-ratio:896/1280">
                      <img src="{capas.url('rgb', an[-1])}" style="position:absolute;inset:0;width:100%;height:100%">
                      <img src="{capas.url('clases', an[-1], suav=p['suavizado'])}" style="position:absolute;inset:0;width:100%;height:100%;opacity:.7">
                    </div>""", sanitize=False).classes("absolute inset-0")
                    with ui.column().classes("absolute left-4 bottom-4 p-3 gap-1 rounded-lg").style("background:rgba(15,21,24,.92);border:1px solid var(--ti-borde);color:#E7EEF0"):
                        ui.label("Leyenda").classes("ti-etiqueta")
                        leyenda(fila=False)
            with ui.column().classes("gap-4 min-w-0"):
                aviso_estacion()
                with ui.element("div").classes("grid gap-3 w-full").style("grid-template-columns:repeat(2,minmax(0,1fr))"):
                    kpi("Área terrestre analizada", area(tierra), "Lago Titicaca excluido")
                    kpi(f"Área construida {an[-1]}", area(A[CLASES[1]].iloc[-1]),
                        f"+{area(A[CLASES[1]].iloc[-1] - A[CLASES[1]].iloc[0])} desde {an[0]}", "var(--ti-verde)")
                    kpi("Crecimiento urbano", f"{fmt(m)} km²/año", f"Tendencia lineal · R² {fmt(r2)}")
                    if met:
                        kpi("Exactitud del modelo", f"{fmt(met['exactitud'] * 100, 1)} %", "U-Net · zonas de prueba")
                    else:
                        kpi("Modelo", archivo_modelo().name, "sin métricas")
                with ui.column().classes("ti-panel p-4 gap-2 w-full"):
                    ui.label(f"Área construida, {an[0]}–{an[-1]} (km²)").classes("ti-titulo")
                    ui.echart({
                        "grid": {"left": 34, "right": 10, "top": 10, "bottom": 22},
                        "xAxis": {"type": "category", "data": [str(a) for a in an], "axisLabel": {"color": "#9AABB1"},
                                  "axisLine": {"lineStyle": {"color": "#2A3A40"}}},
                        "yAxis": {"type": "value", "scale": True, "splitLine": {"lineStyle": {"color": "#2A3A40"}},
                                  "axisLabel": {"color": "#9AABB1"}},
                        "tooltip": {"trigger": "axis", "valueFormatter": "(v) => v.toFixed(2) + ' km²'"},
                        "series": [{"type": "line", "data": [round(v, 2) for v in A[CLASES[1]]], "smooth": False,
                                    "lineStyle": {"color": "#E4572E", "width": 3}, "itemStyle": {"color": "#E4572E"}, "name": "Construido"}],
                    }).style("height:150px")
                with ui.column().classes("ti-panel p-4 gap-2 w-full"):
                    ui.label("Acciones rápidas").classes("ti-titulo")
                    with ui.element("div").classes("grid gap-2 w-full").style("grid-template-columns:repeat(3,minmax(0,1fr))"):
                        for icono, texto, ruta in [("compare", "Comparar dos fechas", "/comparacion"),
                                                   ("change_circle", "Detectar cambios", "/deteccion"),
                                                   ("description", "Generar informe", "/informes")]:
                            with ui.link(target=ruta).classes("ti-panel2 p-3 no-underline").style("border:1px solid var(--ti-borde);color:var(--ti-texto)"):
                                ui.icon(icono).classes("text-[22px]").style("color:var(--ti-acento)")
                                ui.label(texto).classes("text-sm font-semibold mt-1")
                with ui.column().classes("ti-panel p-4 gap-2 w-full"):
                    ui.label("Estado de los datos y del modelo").classes("ti-titulo")
                    for k, v in [("Años disponibles", f"{len(an)} ({an[0]}–{an[-1]})"),
                                 ("Imágenes", f"Sentinel-2 L2A · {info_estacion(datos.actual())['nombre'].lower()} ({info_estacion(datos.actual())['meses']})"),
                                 ("Estaciones disponibles", ", ".join(info_estacion(e)["corto"] for e in datos.estaciones())),
                                 ("Modelo", archivo_modelo().name),
                                 ("Mejor época de entrenamiento", str(met["entrenamiento"]["mejor_epoca"]) if met and "entrenamiento" in met else "—")]:
                        with ui.row().classes("w-full justify-between text-[13px]"):
                            ui.label(k).classes("ti-suave")
                            ui.label(v).classes("text-right")
