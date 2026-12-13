"""03 · Comparación temporal: deslizador, lado a lado o superposición de dos periodos.

Cada lado es un periodo (estación, año). Misma estación y años distintos = cambio del territorio;
estaciones distintas = comparación estacional (lluvias, cultivos, pastos), que la app rotula como tal.
"""
from nicegui import app, ui

from ... import datos
from ...config import KM2_PIXEL, area, info_estacion, preferencias
from .. import capas
from ..marco import aviso_estacion, img, pagina, sin_modelo_o_datos

ALTO = 680
ANCHO = round(ALTO * 896 / 1280)
COLOR = {"p0": "#2FB3A4", "p1": "#5CC08A"}


@ui.page("/comparacion")
def comparacion():
    est = datos.actual()
    an = datos.anios(est)
    st = {"p0": (est, an[0]) if an else None, "p1": (est, an[-1]) if an else None,
          "modo": "deslizador", "vis": "rgb", "pos": 50}

    def acciones():
        modos = {"deslizador": "Deslizador", "lado": "Lado a lado", "superposicion": "Superposición"}
        if len(datos.estaciones()) > 2:
            modos["ciclo"] = "Ciclo del año"
        ui.toggle(modos, value=st["modo"],
                  on_change=lambda e: (st.update(modo=e.value), dibujar())).props("dense no-caps")
        ui.select({"rgb": "Color real (B4·B3·B2)", "falso": "Falso color (B8·B4·B3)", "clases": "Clasificación"}, value=st["vis"],
                  on_change=lambda e: (st.update(vis=e.value), dibujar())).props("outlined dense").classes("w-60")

    with pagina("comparacion", "Comparación temporal", acciones):
        if not sin_modelo_o_datos():
            return
        p = preferencias()
        ests = datos.estaciones()
        with ui.row().classes("w-full no-wrap gap-0").style("height:calc(100vh - 56px)"):
            with ui.column().classes("flex-1 min-w-0 h-full gap-0"):
                vista = ui.element("div").classes("ti-mapa relative w-full flex-1 overflow-hidden")
                with ui.column().classes("w-full gap-2 px-5 py-3").style("background:var(--ti-panel);border-top:1px solid var(--ti-borde)"):
                    with ui.row().classes("w-full items-center no-wrap gap-3"):
                        etiqueta_ctrl = ui.label("Posición del deslizador").classes("text-xs ti-suave w-40")
                        control = ui.slider(min=0, max=100, value=50, on_change=lambda e: mover(e.value)).classes("flex-1")
                    filas = {}
                    for cual, rot in (("p0", "Periodo inicial"), ("p1", "Periodo final")):
                        with ui.row().classes("w-full items-center gap-2 no-wrap"):
                            ui.label(rot).classes("text-xs ti-suave w-40")
                            filas[cual] = ui.row().classes("gap-1 items-center no-wrap")
            panel = ui.column().classes("gap-3 p-4 h-full overflow-auto").style("width:310px;flex-shrink:0;background:var(--ti-panel);border-left:1px solid var(--ti-borde)")

        def url(per):
            e, a = per
            if st["vis"] == "clases":
                return capas.url("clases", a, suav=p["suavizado"], est=e)
            return capas.url("rgb", a, falso=int(st["vis"] == "falso"), est=e)

        def nombre(per):
            return datos.etiqueta(per[1], per[0])

        def estacional() -> bool:
            return st["p0"][0] != st["p1"][0]

        refs = {}

        def dibujar():
            vista.clear()
            with vista:
                if st["modo"] == "ciclo":
                    a = anio_ciclo()
                    del_anio = [e for e in ests if a in datos.anios(e)]
                    alto = int(min(ALTO - 60, ((800 - 12 * (len(del_anio) - 1)) / len(del_anio)) * 1280 / 896))
                    with ui.column().classes("absolute inset-0 items-center gap-2 pt-3"):
                        ui.label(f"Ciclo del año {a}: la misma ciudad en cada estación (mismo estiramiento de color)"
                                 ).classes("text-xs font-semibold")
                        with ui.row().classes("justify-center items-start gap-3 no-wrap"):
                            for e in del_anio:
                                inf = info_estacion(e)
                                with ui.column().classes("items-center gap-1"):
                                    img(url((e, a)), alt=f"{inf['nombre']} {a}", style=
                                        f"height:{alto}px;width:auto;border:1px solid var(--ti-borde);border-radius:6px")
                                    ui.label(inf["corto"]).classes("text-xs font-semibold")
                                    ui.label(inf["meses"]).classes("text-[11px] ti-suave")
                    etiqueta_ctrl.set_text("—")
                    control.disable()
                elif st["modo"] == "lado":
                    with ui.row().classes("absolute inset-0 justify-center items-start gap-6 pt-4 no-wrap"):
                        for cual, rot in (("p0", "Inicial"), ("p1", "Final")):
                            with ui.column().classes("items-center gap-1"):
                                ui.label(f"{rot} · {nombre(st[cual])}").classes("text-xs font-semibold")
                                img(url(st[cual]), alt=f"Sentinel-2 {nombre(st[cual])}", style=
                                    f"height:{ALTO - 30}px;width:auto;border:2px solid {COLOR[cual]};border-radius:6px")
                    etiqueta_ctrl.set_text("—")
                    control.disable()
                else:
                    control.enable()
                    with ui.element("div").classes("absolute").style(f"left:50%;top:16px;transform:translateX(-50%);width:{ANCHO}px;height:{ALTO}px"):
                        img(url(st["p1"]), alt="Periodo final", style=f"position:absolute;inset:0;width:{ANCHO}px;height:{ALTO}px")
                        if st["modo"] == "deslizador":
                            etiqueta_ctrl.set_text("Posición del deslizador")
                            refs["tapa"] = ui.element("div").style(f"position:absolute;left:0;top:0;height:{ALTO}px;width:{st['pos']}%;overflow:hidden")
                            with refs["tapa"]:
                                img(url(st["p0"]), alt="Periodo inicial", style=f"width:{ANCHO}px;height:{ALTO}px;max-width:none")
                            refs["linea"] = ui.element("div").style(f"position:absolute;top:0;left:{st['pos']}%;width:2px;height:{ALTO}px;margin-left:-1px;background:#E7EEF0")
                            refs["mango"] = ui.element("div").style(
                                f"position:absolute;top:{ALTO // 2 - 20}px;left:{st['pos']}%;width:40px;height:40px;margin-left:-20px;border-radius:20px;"
                                "background:#E7EEF0;color:#12191C;display:flex;align-items:center;justify-content:center")
                            with refs["mango"]:
                                ui.icon("unfold_more").classes("rotate-90 text-[22px]")
                        else:
                            etiqueta_ctrl.set_text("Opacidad del periodo inicial")
                            refs["tapa"] = img(url(st["p0"]), alt="", style=
                                f"position:absolute;inset:0;width:{ANCHO}px;height:{ALTO}px;opacity:{st['pos'] / 100}")
                    ui.label(f"◀ Inicial · {nombre(st['p0'])}").classes("absolute left-5 top-4 text-xs font-semibold px-2 py-1 rounded").style("background:rgba(15,21,24,.92);border:1px solid var(--ti-borde);color:#E7EEF0")
                    ui.label(f"Final · {nombre(st['p1'])} ▶").classes("absolute right-5 top-4 text-xs font-semibold px-2 py-1 rounded").style("background:rgba(15,21,24,.92);border:1px solid var(--ti-borde);color:#E7EEF0")
                if estacional() and st["modo"] != "ciclo":
                    ui.label("Comparación estacional · las diferencias muestran el efecto de las lluvias, no cambios del territorio"
                             ).classes("absolute left-1/2 bottom-4 -translate-x-1/2 text-xs font-semibold px-3 py-1 rounded whitespace-nowrap").style(
                        "background:rgba(240,170,60,.92);color:#12191C")
            controles()
            detalle()

        def mover(v):
            st["pos"] = v
            if st["modo"] == "deslizador" and "tapa" in refs:
                refs["tapa"].style(f"width:{v}%")
                refs["linea"].style(f"left:{v}%")
                refs["mango"].style(f"left:{v}%")
            elif st["modo"] == "superposicion" and "tapa" in refs:
                refs["tapa"].style(f"opacity:{v / 100}")

        def elegir(cual, per):
            otro = st["p1" if cual == "p0" else "p0"]
            if per == otro:
                ui.notify("Elige dos periodos distintos", type="warning")
                return
            if per[0] == otro[0]:   # misma estación: el inicial debe ser anterior
                a0, a1 = (per[1], otro[1]) if cual == "p0" else (otro[1], per[1])
                if a0 >= a1:
                    ui.notify("En la misma estación, el año inicial debe ser anterior al final", type="warning")
                    return
            st[cual] = per
            dibujar()

        def cambiar_estacion(cual, e):
            a = st[cual][1]
            otro = st["p1" if cual == "p0" else "p0"]
            validos = datos.anios(e)
            if otro[0] == e:   # misma estación que el otro lado: respetar el orden inicial < final
                validos = [x for x in validos if (x < otro[1] if cual == "p0" else x > otro[1])]
            if not validos:
                ui.notify("No hay un año válido para esa combinación", type="warning")
                dibujar()
                return
            st[cual] = (e, min(validos, key=lambda x: (abs(x - a), -x)))
            dibujar()

        def controles():
            for cual in ("p0", "p1"):
                cont = filas[cual]
                cont.clear()
                e_sel, a_sel = st[cual]
                with cont:
                    if len(ests) > 1:
                        ui.toggle({e: info_estacion(e)["corto"] for e in ests}, value=e_sel,
                                  on_change=lambda ev, cual=cual: cambiar_estacion(cual, ev.value) if ev.value != st[cual][0] else None
                                  ).props("dense no-caps unelevated toggle-color=teal-8").classes("mr-2 ti-nw")
                    for a in datos.anios(e_sel):
                        b = ui.button(str(a), on_click=lambda _, a=a, cual=cual: elegir(cual, (st[cual][0], a))).props("dense unelevated no-caps").classes("ti-mono px-2")
                        if a == a_sel:
                            b.props("color=dark text-color=white").style(f"border:1px solid {COLOR[cual]}")
                        else:
                            b.props("flat color=grey-5")

        def preset_estacional():
            e0, e1 = ("SECA", "HUMEDA") if {"SECA", "HUMEDA"} <= set(ests) else (ests[0], ests[1])
            comunes = sorted(set(datos.anios(e0)) & set(datos.anios(e1)))
            a = comunes[-1]
            st["p0"], st["p1"] = (e0, a), (e1, a)
            dibujar()

        def anio_ciclo() -> int:
            """Año del periodo final si tiene al menos dos estaciones; si no, el más reciente con más estaciones."""
            cuenta = {}
            for e in ests:
                for x in datos.anios(e):
                    cuenta[x] = cuenta.get(x, 0) + 1
            a = st["p1"][1]
            return a if cuenta.get(a, 0) >= 2 else max(cuenta, key=lambda x: (cuenta[x], x))

        def preset_temporal():
            e = datos.actual()
            st["p0"], st["p1"] = (e, datos.anios(e)[0]), (e, datos.anios(e)[-1])
            dibujar()

        def detalle():
            panel.clear()
            with panel:
                ui.label("Periodos comparados").classes("ti-etiqueta")
                with ui.row().classes("w-full no-wrap gap-2"):
                    for cual, rot in (("p0", "Inicial"), ("p1", "Final")):
                        e, a = st[cual]
                        with ui.column().classes("flex-1 gap-1"):
                            img(capas.url("rgb", a, est=e), alt="", style=f"width:100%;aspect-ratio:7/10;border:2px solid {COLOR[cual]};border-radius:6px;background:var(--ti-mapa)")
                            ui.label(f"{rot} · {nombre(st[cual])}").classes("text-xs font-semibold")
                if estacional():
                    with ui.column().classes("w-full gap-1 p-2").style("background:rgba(240,170,60,.12);border:1px solid rgba(240,170,60,.45);border-radius:8px"):
                        ui.label("Comparación estacional").classes("text-sm font-semibold")
                        ui.label("Compara dos épocas del año. Lo que cambia es sobre todo el verdor (pastos, cultivos) y el agua; "
                                 "no es un cambio del territorio. Para detectar cambios usa la misma estación en dos años."
                                 ).classes("text-xs")
                else:
                    aviso_estacion(st["p0"][0], compacto=True)
                if len(ests) > 1:
                    with ui.row().classes("w-full gap-2 no-wrap"):
                        ui.button("Seca vs. húmeda", icon="wb_twilight", on_click=preset_estacional).props("outline dense no-caps").classes("flex-1").tooltip(
                            "Mismo año, dos estaciones (efecto de las lluvias)")
                        ui.button("Primer vs. último año", icon="history", on_click=preset_temporal).props("outline dense no-caps").classes("flex-1").tooltip(
                            "Misma estación, años extremos (cambio del territorio)")
                for cual in ("p0", "p1"):
                    e, a = st[cual]
                    inf = info_estacion(e)
                    r10, _ = datos.leer(a, e)
                    n = r10[4][r10[4] > 0]
                    obs = datos.observaciones(a, e)
                    with ui.column().classes("w-full gap-1 pt-2").style("border-top:1px solid var(--ti-borde)"):
                        ui.label(f"Compuesto {nombre(st[cual]).lower()}").classes("text-sm font-semibold")
                        for k, v in [("Sensor", "Sentinel-2 MSI · L2A"), ("Composición", f"Mediana {inf['meses']}"),
                                     ("Observaciones por píxel", f"mediana {int(obs)}" + (" · calidad baja" if obs < 4 else "")),
                                     ("Área con dato", area(n.size * KM2_PIXEL)), ("Resolución", "10 m")]:
                            with ui.row().classes("w-full justify-between text-[12px] no-wrap"):
                                ui.label(k).classes("ti-tenue")
                                ui.label(v).classes("text-right")

                def ir():
                    e = st["p0"][0]
                    if e != datos.actual():
                        datos.fijar_estacion(e)
                    app.storage.user["deteccion"] = {"a0": st["p0"][1], "a1": st["p1"][1], "autorun": True}
                    ui.navigate.to("/deteccion")

                b = ui.button("Detectar cambios entre estos periodos", on_click=ir).props("unelevated color=primary text-color=dark").classes("w-full mt-2")
                if estacional():
                    b.disable()
                    ui.label("La detección de cambios necesita la misma estación en los dos periodos.").classes("text-[11px] ti-suave")

        dibujar()
