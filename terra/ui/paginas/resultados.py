"""06 · Resultados y estadísticas de la serie 2016–2025."""
import numpy as np
from nicegui import ui

from ... import cambios, datos
from ...config import CLASES, KM2_PIXEL, colores, fmt, hexa, info_estacion, preferencias
from ...informes import metricas_modelo
from .. import capas
from ..marco import aviso_estacion, img, kpi, pagina, sin_modelo_o_datos, tabla_html

EJE = {"axisLabel": {"color": "#9AABB1"}, "axisLine": {"lineStyle": {"color": "#2A3A40"}}}
REJILLA = {"splitLine": {"lineStyle": {"color": "#2A3A40"}}, "axisLabel": {"color": "#9AABB1"}}


@ui.page("/resultados")
def resultados():
    p = preferencias()

    def acciones():
        ui.label(f"Suavizado {'activo' if p['suavizado'] else 'desactivado'} · mínimo {fmt(p['min_pixeles'] / 100, 2)} ha").classes("text-xs ti-suave mr-3")
        ui.button("Exportar estadísticas (CSV)", icon="download", on_click=lambda: ui.download.content(
            tabla.round(4).to_csv().encode("utf-8-sig"), f"areas_por_anio_{datos.actual().lower()}.csv")).props("unelevated color=primary text-color=dark no-caps")

    an = datos.anios()
    tabla = cambios.areas(datos.serie_clases(bool(p["suavizado"])), an) if an else None
    with pagina("resultados", "Resultados y estadísticas", acciones):
        if not sin_modelo_o_datos():
            return
        pal = colores()
        s = datos.serie_clases(bool(p["suavizado"]))
        A = tabla
        m, b, r2 = cambios.tendencia(A[CLASES[1]])
        u = cambios.anio_urbanizacion(s, an, int(p["min_pixeles"]))
        vals, cnt = np.unique(u[u > 0], return_counts=True)
        nuevo = dict(zip(vals.tolist(), (cnt * KM2_PIXEL).tolist()))
        c0, c1 = A[CLASES[1]].iloc[0], A[CLASES[1]].iloc[-1]
        est = datos.actual()
        with ui.element("div").classes("w-full p-5 grid gap-4").style("grid-template-columns:repeat(3,minmax(0,1fr))"):
            if not datos.validada(est):
                with ui.element("div").style("grid-column:span 3"):
                    aviso_estacion(est)
            with ui.column().classes("ti-panel p-4 gap-2 min-w-0").style("grid-column:span 2"):
                ui.label(f"Superficie por cobertura, {info_estacion(est)['nombre'].lower()} {an[0]}–{an[-1]} (km²)").classes("ti-titulo")
                ui.echart({
                    "grid": {"left": 40, "right": 16, "top": 34, "bottom": 26},
                    "legend": {"top": 0, "textStyle": {"color": "#B8C6CB"}},
                    "tooltip": {"trigger": "axis", "valueFormatter": "(v) => v.toFixed(2) + ' km²'"},
                    "xAxis": {"type": "category", "data": [str(a) for a in an], **EJE},
                    "yAxis": {"type": "value", **REJILLA},
                    "series": [{"type": "line", "name": n, "data": [round(v, 2) for v in A[n]], "symbolSize": 6,
                                "lineStyle": {"width": 3 if k == 1 else 2, "color": hexa(pal[k])}, "itemStyle": {"color": hexa(pal[k])}}
                               for k, n in CLASES.items()],
                }).style("height:290px")
                ui.label("Vegetación natural y suelo desnudo se intercambian según las lluvias: en estación seca el pastizal "
                         "de puna puede verse como suelo; en la húmeda reverdece. Compara siempre la misma estación entre años."
                         ).classes("text-xs ti-suave")
            with ui.column().classes("gap-3 min-w-0"):
                kpi("Crecimiento del área construida", f"+{fmt((c1 / c0 - 1) * 100, 1)} %", f"{fmt(c0)} → {fmt(c1)} km² ({an[0]}–{an[-1]})")
                kpi("Ritmo de urbanización", f"{fmt(m)} km²/año", f"Tendencia lineal · R² {fmt(r2)}")
                kpi("Superficie urbanizada en el periodo", f"{fmt(sum(nuevo.values()))} km²", "Pasa a construido y se mantiene")
            with ui.column().classes("ti-panel p-4 gap-2 min-w-0"):
                ui.label("Nueva área construida por año (km²)").classes("ti-titulo")
                ui.echart({
                    "grid": {"left": 36, "right": 10, "top": 14, "bottom": 26},
                    "tooltip": {"trigger": "axis", "valueFormatter": "(v) => v.toFixed(2) + ' km²'"},
                    "xAxis": {"type": "category", "data": [str(a) + ("*" if a == an[-1] else "") for a in an[1:]], **EJE},
                    "yAxis": {"type": "value", **REJILLA},
                    "series": [{"type": "bar", "name": "Nueva área construida",
                                "data": [{"value": round(nuevo.get(a, 0), 3),
                                          "itemStyle": {"color": "rgba(228,87,46,.35)" if a == an[-1] else "#E4572E",
                                                        "borderColor": "#E4572E", "borderType": "dashed" if a == an[-1] else "solid"}}
                                         for a in an[1:]]}],
                }).style("height:210px")
                ui.label(f"*{an[-1]} provisional: falta un año posterior que confirme el cambio.").classes("text-[11px] ti-suave")
            with ui.column().classes("ti-panel p-4 gap-2 min-w-0"):
                ui.label("Año de urbanización").classes("ti-titulo")
                with ui.element("div").classes("relative w-full flex justify-center").style("height:230px;background:var(--ti-mapa);border-radius:8px"):
                    with ui.element("div").classes("relative").style("height:230px;aspect-ratio:896/1280"):
                        img(capas.url("rgb", an[-1]), "position:absolute;inset:0;width:100%;height:100%;opacity:.4")
                        img(capas.url("urbanizacion", "x", suav=p["suavizado"], min=p["min_pixeles"]), "position:absolute;inset:0;width:100%;height:100%", "Año de urbanización")
                ui.html(f'<div style="display:flex;align-items:center;gap:8px;font-size:11px;color:var(--ti-suave)">{an[1]}'
                        '<span style="flex-grow:1;height:8px;border-radius:4px;background:linear-gradient(90deg,#440154,#3B528B,#21918C,#5EC962,#FDE725)"></span>'
                        f'{an[-1]}</div>', sanitize=False).classes("w-full")
            with ui.column().classes("ti-panel p-4 gap-2 min-w-0"):
                ui.label("Desempeño de los modelos (zonas de prueba)").classes("ti-titulo")
                met = metricas_modelo()
                comp = {r["modelo"]: r for r in (met or {}).get("comparacion", []) if r.get("split") == "TEST" and r.get("referencia") == "consenso_2020_2021"}
                if comp:
                    rf, un = comp.get("RandomForest", {}), comp.get("U-Net", {})
                    filas = []
                    for nombre, clave, pct in [("Exactitud", "exactitud_global", True), ("F1 macro", "f1_macro", False), ("mIoU", "miou", False), ("F1 construido", "f1_construido", False)]:
                        f = (lambda v, pct=pct: f"{fmt(v * 100, 1)} %" if pct else fmt(v))
                        filas.append([nombre, f(rf.get(clave, 0)), f(un.get(clave, 0))])
                    ui.html(tabla_html(["Métrica", "Random Forest", "U-Net"], filas, ["40%", "30%", "30%"],
                                       lambda i, j: "color:var(--ti-verde);font-weight:600" if j == 1 else ""), sanitize=False).classes("w-full")
                elif met:
                    ui.html(tabla_html(["Métrica", "U-Net"], [["Exactitud", f"{fmt(met['exactitud'] * 100, 1)} %"], ["F1 macro", fmt(met["f1_macro"])],
                                                             ["mIoU", fmt(met["miou"])], ["F1 construido", fmt(met["f1_construido"])]]), sanitize=False).classes("w-full")
                if met and met.get("por_estacion"):
                    ant = ((met.get("comparacion_anterior") or {}).get("por_estacion")) or {}
                    filas = []
                    for e, r in met["por_estacion"].items():
                        fila = [info_estacion(e)["corto"], f"{fmt(r['exactitud'] * 100, 1)} %", fmt(r["f1_macro"]), fmt(r["f1_construido"])]
                        if ant:
                            d = (r["exactitud"] - ant[e]["exactitud"]) * 100 if e in ant else None
                            fila.append("—" if d is None else f"{'+' if d >= 0 else ''}{fmt(d, 1)} pp")
                        filas.append(fila)
                    ui.label("U-Net por estación").classes("text-xs font-semibold pt-2")
                    ui.html(tabla_html(["Estación", "Exactitud", "F1 macro", "F1 constr."] + (["vs. anterior"] if ant else []), filas),
                            sanitize=False).classes("w-full")
                ui.label("Frente al consenso Dynamic World ∩ WorldCover, en zonas no usadas para entrenar. Modelo entrenado con: "
                         + ", ".join(info_estacion(e)["corto"].lower() for e in datos.estaciones_modelo())
                         + ("" if met and met.get("por_estacion") else " (métricas conjuntas)") + ".").classes("text-[11px] ti-suave")
            if len(datos.estaciones()) > 1:
                _comparar_estaciones(p, pal)
            with ui.column().classes("ti-panel p-4 gap-2 min-w-0").style("grid-column:span 3"):
                ui.label(f"Tabla de áreas por año · {info_estacion(est)['nombre'].lower()} (km²)").classes("ti-titulo")
                filas = [[str(a)] + [fmt(A.loc[a, n]) for n in CLASES.values()] + [fmt(A.loc[a].sum())] for a in an]
                ui.html(tabla_html(["Año"] + list(CLASES.values()) + ["Total"], filas), sanitize=False).classes("w-full")


def _comparar_estaciones(p, pal):
    """Panel: la misma cobertura en cada estación, año por año (efecto estacional frente a tendencia)."""
    ests = datos.estaciones()
    tablas = {e: cambios.areas(datos.serie_clases(bool(p["suavizado"]), e), datos.anios(e)) for e in ests}
    todos = sorted({a for e in ests for a in datos.anios(e)})
    estilos = ["solid", "dashed", "dotted", [10, 4, 2, 4]]
    simbolos = ["circle", "rect", "triangle", "diamond"]
    with ui.column().classes("ti-panel p-4 gap-2 min-w-0").style("grid-column:span 3"):
        with ui.row().classes("items-center w-full gap-3"):
            ui.label("Comparación entre estaciones (km²)").classes("ti-titulo")
            ui.space()
            sel = ui.toggle({k: n for k, n in CLASES.items()}, value=1).props("dense no-caps")
        grafico = ui.echart({}).style("height:260px").classes("w-full")

        def dibujar():
            k = sel.value
            n = CLASES[k]
            grafico.options.clear()
            grafico.options.update({
                "grid": {"left": 40, "right": 16, "top": 34, "bottom": 26},
                "legend": {"top": 0, "textStyle": {"color": "#B8C6CB"}},
                "tooltip": {"trigger": "axis", "valueFormatter": "(v) => v == null ? '—' : v.toFixed(2) + ' km²'"},
                "xAxis": {"type": "category", "data": [str(a) for a in todos], **EJE},
                "yAxis": {"type": "value", "scale": True, **REJILLA},
                "series": [{"type": "line", "name": f"{n} · {info_estacion(e)['corto'].lower()}", "connectNulls": False,
                            "data": [round(float(tablas[e].loc[a, n]), 2) if a in tablas[e].index else None for a in todos],
                            "symbol": simbolos[i % 4], "symbolSize": 7,
                            "lineStyle": {"width": 2.5, "type": estilos[i % 4], "color": hexa(pal[k])},
                            "itemStyle": {"color": hexa(pal[k])}} for i, e in enumerate(ests)],
            })
            grafico.update()

        sel.on_value_change(lambda _: dibujar())
        dibujar()
        ui.label("Misma clase, misma zona y mismo modelo; solo cambia la época del año. La distancia entre las líneas es el "
                 "efecto estacional (lluvias, cultivos, pastos); la pendiente de cada línea es el cambio entre años. "
                 + ("Sin validar con el modelo activo: " + ", ".join(info_estacion(e)["corto"].lower() for e in ests
                                                                      if not datos.validada(e)) + "." if any(
                     not datos.validada(e) for e in ests) else "")).classes("text-[11px] ti-suave")
