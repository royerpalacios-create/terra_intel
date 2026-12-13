"""02 · Explorador geográfico: mapa interactivo, capas, medición, selección de zonas e identificación."""
import numpy as np
from nicegui import app, ui

from ... import cambios, datos, geo
from ...config import CLASES, CLASES_CORTAS, KM2_PIXEL, area, colores, fmt, hexa, info_estacion, preferencias
from .. import capas
from ..marco import aviso_estacion, leyenda, pagina, sin_modelo_o_datos

TESELAS = {
    "satelite": ("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                 "Esri, Maxar, Earthstar Geographics"),
    "calles": ("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", "© OpenStreetMap"),
}


@ui.page("/explorador")
def explorador():
    with pagina("explorador", "Explorador geográfico"):
        if not sin_modelo_o_datos():
            return
        p = preferencias()
        an = datos.anios()
        st = {"base": p.get("mapa_base", "satelite"), "anio": an[-1], "a0": an[0], "a1": an[-1], "op": 0.75,
              "capas": {"imagen": False, "clases": True, "cambio": False, "urb": False}, "ids": {}, "tile": None}

        with ui.row().classes("w-full no-wrap gap-0").style("height:calc(100vh - 56px)"):
            # ── panel de capas ──
            with ui.column().classes("gap-2 p-4 h-full overflow-auto").style("width:280px;flex-shrink:0;background:var(--ti-panel);border-right:1px solid var(--ti-borde)"):
                ui.label("Capas").classes("ti-titulo")
                aviso_estacion(compacto=True)
                ui.label("Resultados").classes("ti-etiqueta pt-1")
                ui.select({a: datos.etiqueta(a) for a in an}, value=st["anio"], label="Año de clasificación",
                          on_change=lambda e: (st.update(anio=e.value), refrescar())).props("outlined dense").classes("w-full")
                ui.checkbox("Clasificación de cobertura", value=True, on_change=lambda e: alternar("clases", e.value))
                ui.checkbox("Cambios entre dos años", on_change=lambda e: alternar("cambio", e.value))
                with ui.row().classes("w-full no-wrap gap-2 pl-8"):
                    ui.select(an, value=st["a0"], label="Desde", on_change=lambda e: (st.update(a0=e.value), refrescar())).props("outlined dense").classes("flex-1")
                    ui.select(an, value=st["a1"], label="Hasta", on_change=lambda e: (st.update(a1=e.value), refrescar())).props("outlined dense").classes("flex-1")
                ui.checkbox("Año de urbanización", on_change=lambda e: alternar("urb", e.value))
                ui.checkbox("Imagen Sentinel-2 del año", on_change=lambda e: alternar("imagen", e.value))
                ui.label("Opacidad de las capas").classes("text-xs ti-suave pt-2")
                ui.slider(min=0.1, max=1, step=0.05, value=st["op"], on_change=lambda e: opacidad(e.value)).props("label")
                ui.label("Mapa base").classes("ti-etiqueta pt-2")
                ui.toggle({"satelite": "Satélite", "calles": "Calles", "ninguno": "Ninguno"}, value=st["base"],
                          on_change=lambda e: base(e.value)).props("dense no-caps")
                ui.space()
                with ui.column().classes("ti-panel2 p-3 gap-1 w-full").style("border:1px solid var(--ti-borde)"):
                    ui.label("Leyenda · cobertura").classes("ti-etiqueta")
                    leyenda(fila=False)
                    ui.label("Cambios: color de la clase final. Urbanización: oscuro = antiguo, amarillo = reciente.").classes("text-[11px] ti-suave pt-1")

            # ── mapa ──
            with ui.column().classes("h-full gap-0 flex-1 min-w-0"):
                m = ui.leaflet(center=geo.centro(), zoom=13, draw_control={
                    "draw": {"polygon": True, "rectangle": True, "polyline": True, "marker": False, "circle": False, "circlemarker": False},
                    "edit": {"edit": False, "remove": True}}).classes("w-full flex-1")
                with ui.row().classes("w-full items-center gap-6 px-4 ti-mono text-[11px] ti-tenue no-wrap overflow-hidden").style("height:30px;background:var(--ti-nav);border-top:1px solid var(--ti-borde)"):
                    coord = ui.label("Mueve el cursor sobre el mapa").classes("whitespace-nowrap")
                    ui.space()
                    ui.label("UTM 19S · EPSG:32719 · píxel 10 m").classes("whitespace-nowrap")

            # ── panel de información ──
            with ui.column().classes("gap-3 p-4 h-full overflow-auto").style("width:310px;flex-shrink:0;background:var(--ti-panel);border-left:1px solid var(--ti-borde)"):
                info = ui.column().classes("w-full gap-3")
        with info:
            _ayuda()

        def _limpiar_base():
            m.clear_layers()
            st["ids"] = {}
            if st["base"] in TESELAS:
                u, atrib = TESELAS[st["base"]]
                m.tile_layer(url_template=u, options={"attribution": atrib, "maxZoom": 19})

        def _url(nombre):
            q = {"wgs": 1, "suav": p["suavizado"]}
            if nombre == "imagen":
                return capas.url("rgb", st["anio"], wgs=1)
            if nombre == "clases":
                return capas.url("clases", st["anio"], **q)
            if nombre == "cambio":
                return capas.url("cambio", st["a0"], st["a1"], min=p["min_pixeles"], **q)
            return capas.url("urbanizacion", "x", min=p["min_pixeles"], **q)

        def refrescar():
            _limpiar_base()
            for nombre in ("imagen", "clases", "urb", "cambio"):
                if st["capas"][nombre]:
                    op = 1.0 if nombre == "imagen" else st["op"]
                    st["ids"][nombre] = m.image_overlay(url=_url(nombre), bounds=geo.limites(), options={"opacity": op})
            sur, oe = geo.limites()[0]
            no, es = geo.limites()[1]
            m.generic_layer(name="rectangle", args=[[[sur, oe], [no, es]], {"color": "#E7EEF0", "weight": 1, "fill": False, "dashArray": "4 4"}])

        def alternar(nombre, valor):
            st["capas"][nombre] = valor
            refrescar()

        def opacidad(v):
            st["op"] = v
            for nombre, capa in st["ids"].items():
                if nombre != "imagen":
                    m.run_layer_method(capa.id, "setOpacity", v)

        def base(v):
            st["base"] = v
            refrescar()

        async def al_iniciar():
            await m.initialized()
            refrescar()
            m.run_map_method("fitBounds", geo.limites())

        ui.timer(0.1, al_iniciar, once=True)

        def mover(e):
            ll = e.args.get("latlng") or {}
            if "lat" in ll:
                px = geo.pixel_de(ll["lat"], ll["lng"])
                txt = f"{abs(ll['lat']):.5f}° S · {abs(ll['lng']):.5f}° O"
                if px:
                    txt = f"E {px[2]:,.0f} · N {px[3]:,.0f}  ·  ".replace(",", " ") + txt
                coord.set_text(txt)

        m.on("map-mousemove", mover, throttle=0.2)

        def clic(e):
            ll = e.args.get("latlng")
            if not ll:
                return
            px = geo.pixel_de(ll["lat"], ll["lng"])
            info.clear()
            with info:
                _identificar(ll, px, p)

        m.on("map-click", clic)

        def dibujado(e):
            tipo = e.args.get("layerType")
            capa = e.args.get("layer", {})
            pts = capa.get("_latlngs", [])
            if tipo == "polyline":
                puntos = [(q["lat"], q["lng"]) for q in pts]
                info.clear()
                with info:
                    ui.label("Medición de distancia").classes("ti-etiqueta")
                    ui.label(f"{fmt(geo.distancia_km(puntos))} km").classes("ti-kpi-valor")
                    ui.label(f"{len(puntos)} vértices · medida en UTM 19S").classes("text-xs ti-suave")
                return
            anillo = pts[0] if pts and isinstance(pts[0], list) else pts
            puntos = [(q["lat"], q["lng"]) for q in anillo]
            if len(puntos) < 3:
                return
            info.clear()
            with info:
                _zona(puntos, st, p)

        m.on("draw:created", dibujado)


def _ayuda():
    ui.label("Herramientas").classes("ti-etiqueta")
    for icono, texto in [("pentagon", "Dibuja un polígono o rectángulo (barra del mapa) para ver la cobertura y los cambios de esa zona."),
                         ("timeline", "Dibuja una línea para medir distancias."),
                         ("ads_click", "Haz clic en un punto para identificar su clase en cada año."),
                         ("layers", "Activa capas a la izquierda y ajusta su opacidad.")]:
        with ui.row().classes("no-wrap gap-2 items-start"):
            ui.icon(icono).classes("text-[18px]").style("color:var(--ti-acento)")
            ui.label(texto).classes("text-[13px] ti-tenue")


ABREV = {1: "Con", 2: "Veg", 3: "Cul", 4: "Sue"}


def _identificar(ll, px, p):
    ui.label("Punto identificado").classes("ti-etiqueta")
    ui.label(f"{abs(ll['lat']):.5f}° S · {abs(ll['lng']):.5f}° O").classes("ti-mono text-[13px]")
    if not px:
        ui.label("Fuera del área de estudio.").classes("ti-suave text-sm")
        return
    f, c, x, y = px
    ui.label(f"E {x:,.0f} · N {y:,.0f} (UTM 19S)".replace(",", " ")).classes("ti-mono text-xs ti-suave")
    pal = colores()
    ests = datos.estaciones()

    def celda(a, e):
        if a not in datos.anios(e):
            return '<td>—</td>'
        k = int(datos.clases(a, bool(p["suavizado"]), e)[f, c])
        color = hexa(pal[k]) if k else "#555"
        nombre = (ABREV if len(ests) > 2 else CLASES_CORTAS).get(k, "—")
        return (f'<td style="text-align:left;font-family:Inter;white-space:nowrap;padding-left:4px;padding-right:4px" title="{CLASES.get(k, "Sin dato")}">'
                f'<span class="ti-cuadro" style="background:{color};margin-right:4px;vertical-align:-1px"></span>{nombre}</td>')

    todos = sorted({a for e in ests for a in datos.anios(e)})
    filas = "".join(f'<tr><th>{a}</th>{"".join(celda(a, e) for e in ests)}</tr>' for a in todos)
    cab = "".join(f'<th style="text-align:left;padding-left:4px;padding-right:4px">{info_estacion(e)["corto"]}</th>' for e in ests)
    ui.html(f'<table class="ti-tabla" style="font-size:12px"><thead><tr><th style="padding-left:4px;padding-right:4px">Año</th>{cab}</tr></thead><tbody>{filas}</tbody></table>', sanitize=False).classes("w-full")
    if len(ests) > 2:
        ui.label("Con = construido · Veg = vegetación natural · Cul = cultivos · Sue = suelo desnudo").classes("text-[11px] ti-suave")
    if len(ests) > 1:
        ui.label("Clase del píxel en cada estación. Diferencias entre estaciones del mismo año suelen ser estacionales "
                 "(lluvias, cultivos), no cambios del territorio.").classes("text-[11px] ti-suave")


def _zona(puntos, st, p):
    mascara = geo.mascara_poligono(puntos)
    sup, per = geo.medidas_poligono(puntos)
    an = datos.anios()
    s = datos.serie_clases(bool(p["suavizado"]))
    c = s[an.index(st["anio"])]
    valido = mascara & (c > 0)
    ui.label("Zona seleccionada").classes("ti-etiqueta")
    with ui.element("div").classes("grid gap-2 w-full").style("grid-template-columns:1fr 1fr"):
        for t, v in [("Superficie", area(sup)), ("Perímetro", f"{fmt(per)} km")]:
            with ui.column().classes("ti-panel2 p-2 gap-0"):
                ui.label(t).classes("text-[11px] ti-suave")
                ui.label(v).classes("text-lg font-bold")
    if valido.sum() == 0:
        ui.label("La zona no tiene tierra analizada (¿está sobre el lago o fuera del área?).").classes("ti-suave text-sm")
        return
    pal = colores()
    cuenta = np.bincount(c[valido], minlength=5)
    tot = cuenta[1:].sum()
    ui.label(f"Cobertura {datos.etiqueta(st['anio'])}").classes("ti-titulo pt-1")
    barra = "".join(f'<span style="width:{100 * cuenta[k] / tot:.2f}%;background:{hexa(pal[k])}"></span>' for k in range(1, 5))
    ui.html(f'<div style="display:flex;height:10px;border-radius:5px;overflow:hidden">{barra}</div>', sanitize=False).classes("w-full")
    filas = [[CLASES[k], area(cuenta[k] * KM2_PIXEL), f"{fmt(100 * cuenta[k] / tot, 1)} %"] for k in range(1, 5)]
    from ..marco import tabla_html

    ui.html(tabla_html(["Clase", "Área", "%"], filas), sanitize=False).classes("w-full")
    res = cambios.Resultado(s[an.index(st["a0"])], s[an.index(st["a1"])], p["min_pixeles"], zona=mascara)
    ui.label(f"Cambio {datos.etiqueta(st['a0'])} → {datos.etiqueta(st['a1'])}").classes("ti-titulo pt-1")
    for t, v in [("Superficie con cambio", f"{area(res.area_cambio)} · {fmt(res.pct_cambio, 1)} %"),
                 ("Nueva área construida", area(res.nuevo_construido)),
                 ("Cambio neto de construido", ("+" if res.neto_construido >= 0 else "") + area(res.neto_construido))]:
        with ui.row().classes("w-full justify-between text-[12px]"):
            ui.label(t).classes("ti-tenue")
            ui.label(v).classes("ti-mono")

    def usar():
        app.storage.user["zona"] = {"puntos": puntos, "superficie": sup, "nombre": f"Zona dibujada ({area(sup)})"}
        ui.navigate.to("/deteccion")

    ui.button("Detectar cambios en esta zona", on_click=usar).props("unelevated color=primary text-color=dark").classes("w-full mt-2")
