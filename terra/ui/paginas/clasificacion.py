"""05 · Clasificación de cobertura terrestre."""
import numpy as np
from nicegui import run, ui

from ... import datos
from ...config import CLASES, KM2_PIXEL, area, colores, fmt, hexa, preferencias
from ...informes import metricas_modelo
from .. import capas
from ..marco import aviso_estacion, img, pagina, sin_modelo_o_datos, tabla_html

CONFIANZA = [(0.8, "Alta", "ok"), (0.4, "Media", "aviso"), (0.0, "Baja", "mal")]
CLAVES = {1: "construido", 2: "vegetacion_natural", 3: "cultivos", 4: "suelo_desnudo"}


@ui.page("/clasificacion")
def clasificacion():
    with pagina("clasificacion", "Clasificación de cobertura terrestre"):
        if not sin_modelo_o_datos():
            return
        p = preferencias()
        an = datos.anios()
        st = {"anio": an[-1], "op": 0.8, "visibles": set(CLASES)}
        met = metricas_modelo()
        clf = datos.clasificador()
        with ui.row().classes("w-full no-wrap gap-0").style("height:calc(100vh - 56px)"):
            with ui.column().classes("gap-4 p-4 h-full overflow-auto").style("width:290px;flex-shrink:0;background:var(--ti-panel);border-right:1px solid var(--ti-borde)"):
                ui.select({a: f"Sentinel-2 · {datos.etiqueta(a).lower()}" for a in an}, value=st["anio"], label="Imagen a clasificar",
                          on_change=lambda e: (st.update(anio=e.value), dibujar())).props("outlined dense").classes("w-full")
                aviso_estacion(compacto=True)
                with ui.column().classes("ti-panel2 p-3 gap-1 w-full").style("border:1px solid var(--ti-acento)"):
                    ui.label("Modelo: U-Net").classes("text-sm font-semibold")
                    ui.label("Red convolucional que usa el contexto espacial (64 × 64 px) de cada píxel.").classes("text-xs ti-tenue")
                    ui.label(clf.ruta.name).classes("text-[11px] ti-suave ti-mono")
                    if met:
                        ui.label(f"Exactitud en prueba: {fmt(met['exactitud'] * 100, 1)} % · entrenado el {met.get('fecha', '—')}").classes("text-xs ti-suave")
                ui.label("Clases visibles").classes("text-xs ti-suave")
                pal = colores()
                for k, n in CLASES.items():
                    with ui.row().classes("items-center gap-2 no-wrap"):
                        ui.checkbox(value=True, on_change=lambda e, k=k: (st["visibles"].add(k) if e.value else st["visibles"].discard(k), dibujar())).props("dense")
                        ui.element("span").classes("ti-cuadro").style(f"background:{hexa(pal[k])}")
                        ui.label(n).classes("text-[13px]")
                ui.label("Opacidad de la clasificación").classes("text-xs ti-suave")
                ui.slider(min=0, max=1, step=0.05, value=st["op"], on_change=lambda e: opacidad(e.value)).props("label")
                boton = ui.button("Volver a clasificar este año", icon="refresh", on_click=lambda: reclasificar()).props("outline no-caps").classes("w-full")
                ui.label("La clasificación se guarda; solo se rehace si cambias de modelo o lo pides aquí. "
                         "El lago Titicaca y el totoral se excluyen siempre.").classes("text-xs ti-suave")
            mapa = ui.element("div").classes("ti-mapa relative flex-1 h-full overflow-hidden")
            panel = ui.column().classes("gap-3 p-4 h-full overflow-auto").style("width:330px;flex-shrink:0;background:var(--ti-panel);border-left:1px solid var(--ti-borde)")
        refs = {}

        def dibujar():
            ocultas = ",".join(str(k) for k in CLASES if k not in st["visibles"])
            mapa.clear()
            with mapa:
                with ui.element("div").classes("absolute").style("left:50%;top:20px;transform:translateX(-50%);height:calc(100% - 40px);aspect-ratio:896/1280"):
                    img(capas.url("rgb", st["anio"]), "position:absolute;inset:0;width:100%;height:100%")
                    refs["capa"] = img(capas.url("clases", st["anio"], suav=0, ocultas=ocultas),
                                       f"position:absolute;inset:0;width:100%;height:100%;opacity:{st['op']}", f"Clasificación {st['anio']}")
                ui.label(f"Clasificación U-Net · {datos.etiqueta(st['anio']).lower()} (sin suavizado temporal)").classes("absolute left-4 top-4 text-xs font-semibold px-2 py-1 rounded").style("background:rgba(15,21,24,.92);color:#E7EEF0")
            resumen()

        def opacidad(v):
            st["op"] = v
            if "capa" in refs:
                refs["capa"].style(f"opacity:{v}")

        def resumen():
            c = datos.clases(st["anio"], False)
            cuenta = np.bincount(c.ravel(), minlength=5)
            tot = cuenta[1:].sum()
            pal = colores()
            panel.clear()
            with panel:
                ui.label(f"Superficie por clase · {datos.etiqueta(st['anio'])}").classes("ti-etiqueta")
                barra = "".join(f'<span style="width:{100 * cuenta[k] / tot:.2f}%;background:{hexa(pal[k])}"></span>' for k in CLASES)
                ui.html(f'<div style="display:flex;height:14px;border-radius:7px;overflow:hidden">{barra}</div>', sanitize=False).classes("w-full")
                filas = [[f'<span class="ti-cuadro" style="background:{hexa(pal[k])};margin-right:6px;vertical-align:-1px"></span>{n}',
                          area(cuenta[k] * KM2_PIXEL), fmt(100 * cuenta[k] / tot, 1)] for k, n in CLASES.items()]
                filas.append(["<b>Total terrestre</b>", f"<b>{area(tot * KM2_PIXEL)}</b>", "<b>100</b>"])
                ui.html(tabla_html(["Clase", "Área", "%"], filas, ["50%", "30%", "20%"]), sanitize=False).classes("w-full")
                if met:
                    ref = met["resultados"]["TEST"].get("consenso_2020_2021") or met["resultados"]["TEST"]["pseudoetiqueta"]
                    ui.label("Confiabilidad por clase").classes("ti-etiqueta pt-2")
                    filas = []
                    for k, n in CLASES.items():
                        f1 = ref["por_clase"][CLAVES[k]]["f1"]
                        nivel, tipo = next((t, c) for u, t, c in CONFIANZA if f1 >= u)
                        filas.append([n, f"F1 {fmt(f1)}", f'<span class="ti-chip ti-chip-{tipo}">{nivel}</span>'])
                    ui.html(tabla_html(["Clase", "F1", "Nivel"], filas, ["50%", "25%", "25%"]), sanitize=False).classes("w-full")
                    ui.label(f"F1 frente a: {met.get('referencia', 'referencia de prueba')}. "
                             "Cultivos y suelo desnudo tienen pocos píxeles de referencia, así que su F1 es menos estable.").classes("text-[11px] ti-suave")
                ui.button("Ver estadísticas completas", on_click=lambda: ui.navigate.to("/resultados")).props("outline no-caps").classes("w-full")

        async def reclasificar():
            boton.disable()
            n = ui.notification(f"Clasificando {st['anio']}…", spinner=True, timeout=None)
            for f in datos._archivos_cache(st["anio"], datos.actual()):
                if f.exists():
                    f.unlink()
            datos.clases_anio.cache_clear()
            datos.serie_clases.cache_clear()
            capas.limpiar()
            await run.io_bound(datos.clases_anio, st["anio"], datos.actual())
            n.dismiss()
            ui.notify(f"{st['anio']} clasificado", type="positive")
            boton.enable()
            dibujar()

        dibujar()
