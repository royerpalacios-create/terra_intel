"""Marco común de todas las pantallas: barra superior, navegación lateral y componentes reutilizables."""
from contextlib import contextmanager

from nicegui import app, ui

from .. import datos
from ..config import AREA_ESTUDIO, CLASES, colores, hexa, info_estacion, preferencias
from . import tema

MODULOS = [
    ("ANÁLISIS", None, None, None),
    ("inicio", "/", "home", "Inicio y resumen"),
    ("explorador", "/explorador", "map", "Explorador geográfico"),
    ("comparacion", "/comparacion", "compare", "Comparación temporal"),
    ("deteccion", "/deteccion", "change_circle", "Detección de cambios"),
    ("clasificacion", "/clasificacion", "layers", "Clasificación de cobertura"),
    ("resultados", "/resultados", "insights", "Resultados y estadísticas"),
    ("DATOS Y SALIDAS", None, None, None),
    ("dataset", "/dataset", "storage", "Explorador del dataset"),
    ("historial", "/historial", "history", "Historial de análisis"),
    ("informes", "/informes", "description", "Informes y exportación"),
]


@contextmanager
def pagina(activo: str, titulo: str, acciones=None, con_estacion: bool = True):
    """Construye la pantalla y deja abierto el área de contenido (debajo de la barra superior)."""
    tema.aplicar(preferencias().get("tema") == "claro")
    with ui.header().classes("ti-header items-center px-5 py-0 gap-4").style("height:56px"):
        with ui.column().classes("gap-0"):
            ui.label(f"Proyecto · {AREA_ESTUDIO}").classes("text-[11px] ti-suave")
            ui.label(titulo).classes("text-[15px] font-semibold")
        ui.space()
        if con_estacion:
            selector_estacion()
        if acciones:
            acciones()
    with ui.left_drawer(value=True, fixed=True).classes("ti-drawer p-0").props("width=236 behavior=desktop"):
        _navegacion(activo)
    with ui.column().classes("w-full gap-0") as contenido:
        yield contenido


def _navegacion(activo: str):
    with ui.column().classes("w-full h-full gap-0"):
        with ui.row().classes("items-center gap-3 px-4 py-3 w-full").style("border-bottom:1px solid var(--ti-borde)"):
            ui.image("/assets/emblema.png").classes("rounded-lg").style("width:38px;height:38px;background:#fff")
            with ui.column().classes("gap-0"):
                ui.label("Terra Intel").classes("text-[15px] font-bold")
                ui.label("Sentinel-2 · Puno").classes("text-[11px] ti-suave")
        with ui.column().classes("ti-nav w-full gap-[2px] px-2 pt-2"):
            for clave, ruta, icono, nombre in MODULOS:
                if ruta is None:
                    ui.label(clave).classes("ti-etiqueta px-2 pt-3 pb-1")
                    continue
                _enlace(ruta, icono, nombre, clave == activo)
        ui.space()
        with ui.column().classes("ti-nav w-full px-2"):
            _enlace("/configuracion", "settings", "Configuración", activo == "configuracion")
        with ui.column().classes("ti-panel2 mx-3 mb-3 p-3 gap-1").style("border:1px solid var(--ti-borde)"):
            with ui.row().classes("items-center gap-2"):
                ui.element("span").style("width:8px;height:8px;border-radius:4px;background:var(--ti-verde)")
                ui.label("Proyecto activo").classes("text-xs font-semibold")
            ui.label("Ciudad de Puno · sin lago").classes("text-xs ti-suave")
            an = datos.anios()
            ui.label(f"{len(an)} años · {an[0]}–{an[-1]}" if an else "sin imágenes").classes("text-xs ti-suave")
            if an:
                ui.label(f"{info_estacion(datos.actual())['nombre']} · {len(datos.estaciones())} estaciones"
                         ).classes("text-xs ti-suave")


def _enlace(ruta, icono, nombre, activo):
    with ui.link(target=ruta).classes("activo" if activo else ""):
        ui.icon(icono).classes("text-[19px]")
        ui.label(nombre)


# ───────────────────────────── componentes ─────────────────────────────
def kpi(nombre: str, valor: str, nota: str = "", color_nota: str = "var(--ti-suave)", color_valor: str | None = None):
    with ui.column().classes("ti-panel p-3 gap-1 min-w-0 w-full"):
        ui.label(nombre).classes("ti-kpi-nombre")
        v = ui.label(valor).classes("ti-kpi-valor")
        if color_valor:
            v.style(f"color:{color_valor}")
        if nota:
            ui.label(nota).classes("text-xs").style(f"color:{color_nota}")
    return v


def leyenda(clases=(1, 2, 3, 4), extra=None, fila=True):
    pal = colores()
    cont = ui.row() if fila else ui.column()
    with cont.classes("gap-x-4 gap-y-1 flex-wrap"):
        for k in clases:
            with ui.element("span").classes("ti-leyenda-item"):
                ui.element("span").classes("ti-cuadro").style(f"background:{hexa(pal[k])}")
                ui.label(CLASES[k])
        for color, texto in extra or []:
            with ui.element("span").classes("ti-leyenda-item"):
                ui.element("span").classes("ti-cuadro").style(f"background:{color};border:1px solid #7a8a90")
                ui.label(texto)


def chip(texto: str, tipo: str = "ok"):
    return ui.html(f'<span class="ti-chip ti-chip-{tipo}">{texto}</span>', sanitize=False)


def tabla_html(cabecera: list[str], filas: list[list[str]], anchos: list[str] | None = None, resaltar=None) -> str:
    """Tabla con estilo propio (filas[i][0] es el nombre de la fila)."""
    th = "".join(f'<th scope="col" style="width:{anchos[i] if anchos else "auto"}">{c}</th>' for i, c in enumerate(cabecera))
    cuerpo = []
    for i, f in enumerate(filas):
        celdas = "".join(f'<td style="{resaltar(i, j) if resaltar else ""}">{v}</td>' for j, v in enumerate(f[1:]))
        cuerpo.append(f'<tr><th scope="row">{f[0]}</th>{celdas}</tr>')
    return f'<table class="ti-tabla"><thead><tr>{th}</tr></thead><tbody>{"".join(cuerpo)}</tbody></table>'


def sin_modelo_o_datos() -> bool:
    """Muestra un aviso si faltan imágenes o modelo. Devuelve True si se puede continuar."""
    if not datos.anios():
        with ui.column().classes("ti-panel m-6 p-6 gap-2"):
            ui.label("No hay imágenes Sentinel-2 cargadas").classes("text-lg font-semibold")
            ui.label("Copia los compuestos en datos/compuestos/ o indica la carpeta del dataset en Configuración.").classes("ti-suave")
            ui.button("Ir a Configuración", on_click=lambda: ui.navigate.to("/configuracion"))
        return False
    from ..modelo import archivo_modelo

    if archivo_modelo() is None:
        with ui.column().classes("ti-panel m-6 p-6 gap-2"):
            ui.label("Falta el modelo de clasificación").classes("text-lg font-semibold")
            ui.label("Importa un modelo .pt entrenado (Configuración → Modelo) o entrena uno con entrenamiento/.").classes("ti-suave")
            ui.button("Ir a Configuración", on_click=lambda: ui.navigate.to("/configuracion"))
        return False
    return True


def zona_guardada() -> dict | None:
    return app.storage.user.get("zona")


def selector_anio(etiqueta: str, valor: int, on_change=None, est: str | None = None):
    an = datos.anios(est)
    return ui.select({a: datos.etiqueta(a, est) for a in an}, value=valor, label=etiqueta, on_change=on_change).props("outlined dense options-dense").classes("w-full")


def selector_estacion():
    """Selector de estación de la barra superior: cambia la estación activa de toda la aplicación."""
    ests = datos.estaciones()
    if len(ests) < 2:
        return
    act = datos.actual()

    def cambiar(e):
        if e.value and e.value != act:
            datos.fijar_estacion(e.value)
            ui.navigate.reload()

    with ui.row().classes("items-center gap-2 no-wrap"):
        ui.label("Estación").classes("text-[11px] ti-suave")
        t = ui.toggle({e: info_estacion(e)["corto"] for e in ests}, value=act, on_change=cambiar
                      ).props("dense no-caps unelevated toggle-color=teal-8 color=blue-grey-10 text-color=grey-4"
                              ).classes("ti-estacion")
        t.tooltip("Época del año de las imágenes: " + "; ".join(f"{info_estacion(x)['corto'].lower()} = {info_estacion(x)['meses']}"
                                                              for x in ests) + ". Se compara siempre la misma estación entre años.")


def _lista_estaciones(ests) -> str:
    nombres = [info_estacion(x)["nombre"].lower() for x in ests]
    return " y ".join([", ".join(nombres[:-1]), nombres[-1]]) if len(nombres) > 1 else (nombres[0] if nombres else "ninguna")


def aviso_estacion(est: str | None = None, compacto: bool = False):
    """Aviso si el modelo activo no se entrenó con esta estación, o si hay años con pocas escenas despejadas."""
    e = est or datos.actual()
    inf = info_estacion(e)
    pocas = [a for a in datos.anios(e) if datos.observaciones(a, e) < 4]
    ok = datos.validada(e)
    if ok and not pocas:
        return None
    if ok:
        texto = (f"{inf['nombre']}: años con pocas escenas despejadas (calidad baja): {', '.join(map(str, pocas))}. "
                 "Sus mapas pueden tener más ruido.")
    elif compacto:
        texto = (f"{inf['nombre']}: el modelo activo no se entrenó con esta estación; resultados orientativos."
                 + (f" Calidad baja: {', '.join(map(str, pocas))}." if pocas else ""))
    else:
        texto = (f"{inf['nombre']} ({inf['meses']}): el modelo activo se entrenó y evaluó con "
                 f"{_lista_estaciones(datos.estaciones_modelo())}, no con esta estación. Los mapas de cobertura y de cambios "
                 "son orientativos. Reentrena con el notebook TERRA_INTEL_ENTRENAMIENTO para incluirla.")
        if pocas:
            texto += f" Años con pocas escenas despejadas (calidad baja): {', '.join(map(str, pocas))}."
    color = "47,179,164" if ok else "240,170,60"
    with ui.row().classes("items-start gap-2 no-wrap w-full").style(
            f"background:rgba({color},.12);border:1px solid rgba({color},.45);border-radius:8px;"
            f"padding:{'6px 10px' if compacto else '8px 12px'}") as fila:
        ui.icon("info" if ok else "warning_amber").classes("text-[18px]").style(f"color:rgb({color})")
        ui.label(texto).classes("text-xs").style("line-height:1.4")
    return fila


def img(src: str, style: str = "", alt: str = ""):
    """<img> simple (sin el componente de imagen de Quasar), con la URL tal cual."""
    e = ui.element("img").style(style)
    e._props["src"] = src
    e._props["alt"] = alt
    return e
