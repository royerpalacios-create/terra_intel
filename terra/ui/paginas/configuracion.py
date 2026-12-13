"""10 · Configuración."""
import json

from nicegui import run, ui

from ... import __version__, datos
from ...config import CACHE, MODELOS, fmt, guardar_preferencias, info_estacion, preferencias, solo_lectura
from ...informes import metricas_modelo
from .. import capas
from ..marco import pagina


@ui.page("/configuracion")
def configuracion():
    p = preferencias()

    def guardar():
        guardar_preferencias(p)
        datos.serie_clases.cache_clear()
        capas.limpiar()
        ui.notify("Cambios guardados", type="positive")

    def acciones():
        ui.button("Guardar cambios", icon="save", on_click=lambda: (guardar(), ui.navigate.reload())).props("unelevated color=primary text-color=dark no-caps")

    with pagina("configuracion", "Configuración", acciones, con_estacion=False):
        with ui.column().classes("w-full p-6 gap-0").style("max-width:900px"):
            _seccion("General")
            _fila("Tema de la interfaz", "El modo oscuro reduce el brillo alrededor del mapa.",
                  lambda: ui.toggle({"oscuro": "Oscuro", "claro": "Claro"}, value=p.get("tema", "oscuro"),
                                    on_change=lambda e: p.update(tema=e.value)).props("no-caps"))
            _fila("Unidades de superficie", "Se aplica a tablas, indicadores e informes.",
                  lambda: ui.toggle({"km²": "km²", "ha": "ha"}, value=p["unidad"], on_change=lambda e: p.update(unidad=e.value)).props("no-caps"))

            _seccion("Mapa y simbología")
            _fila("Mapa base del explorador", "Necesita Internet para cargar las teselas.",
                  lambda: ui.select({"satelite": "Satélite (Esri)", "calles": "Calles (OpenStreetMap)", "ninguno": "Sin mapa base"},
                                    value=p["mapa_base"], on_change=lambda e: p.update(mapa_base=e.value)).props("outlined dense").classes("w-60"))
            _fila("Paleta segura para daltonismo", "Cambia rojo/verde por colores que se distinguen también por luminosidad.",
                  lambda: ui.switch(value=p["daltonismo"], on_change=lambda e: p.update(daltonismo=e.value)))

            _seccion("Parámetros de análisis por defecto")
            if len(datos.estaciones()) > 1:
                _fila("Estación activa", "Época del año de las imágenes que usan todas las pantallas: "
                      + "; ".join(f"{info_estacion(e)['corto'].lower()} = {info_estacion(e)['meses']}" for e in datos.estaciones()) + ".",
                      lambda: ui.toggle({e: info_estacion(e)["corto"] for e in datos.estaciones()}, value=datos.actual(),
                                        on_change=lambda e: p.update(estacion=e.value)).props("no-caps").classes("ti-nw"))
            _fila("Suavizado temporal (3 años)", "Un error del modelo en un solo año no cuenta como cambio.",
                  lambda: ui.switch(value=p["suavizado"], on_change=lambda e: p.update(suavizado=e.value)))

            def min_px():
                with ui.row().classes("items-center gap-3 no-wrap"):
                    lab = ui.label(f"{fmt(p['min_pixeles'] / 100, 2)} ha").classes("ti-mono text-sm w-16")
                    ui.slider(min=1, max=50, value=p["min_pixeles"],
                              on_change=lambda e: (p.update(min_pixeles=int(e.value)), lab.set_text(f"{fmt(e.value / 100, 2)} ha"))).classes("w-48")

            _fila("Tamaño mínimo de un cambio", "Los grupos más pequeños se consideran ruido (1 píxel = 0,01 ha).", min_px)

            _seccion("Datos")

            def carpeta():
                with ui.row().classes("items-center gap-2 no-wrap"):
                    entrada = ui.input(value=p["carpeta_dataset"], placeholder="G:/Mi unidad/SENTINEL2_PUNO_DATASET").props("outlined dense").classes("w-80")

                    def aplicar():
                        p["carpeta_dataset"] = entrada.value.strip()
                        guardar_preferencias(p)
                        datos.recargar_catalogo()
                        capas.limpiar()
                        ui.notify("Disponibles: " + (" · ".join(f"{info_estacion(e)['corto']} {len(datos.anios(e))} años" for e in datos.estaciones()) or "ninguno"))

                    ui.button("Aplicar", on_click=aplicar).props("outline no-caps dense")

            if not solo_lectura():
                _fila("Carpeta del dataset (opcional)", "Con Google Drive para escritorio, la app también lee los compuestos del "
                      "Drive (02_PROCESSED_IMAGES/COMPOSITES), incluidas las estaciones nuevas y 2026 de la etapa S5b.", carpeta)
            _fila("Compuestos disponibles", "Estaciones y años que encontró la app.",
                  lambda: ui.label(" · ".join(f"{info_estacion(e)['corto']} {datos.anios(e)[0]}–{datos.anios(e)[-1]}"
                                              for e in datos.estaciones()) or "—").classes("ti-mono text-xs"))
            _fila("Sistema de coordenadas", "Grilla nativa de Sentinel-2 (tile 19LCC).",
                  lambda: ui.label(datos.grilla()["crs"] + " · UTM 19S" if datos.anios() else "—").classes("ti-mono text-sm"))

            _seccion("Modelo de clasificación")
            met = metricas_modelo()
            try:
                actual = datos.clasificador().ruta.name
            except FileNotFoundError:
                actual = "ninguno"
            _fila("Modelo activo", f"U-Net · {met['referencia']}" if met else "U-Net",
                  lambda: ui.label(actual + (f" · exactitud {fmt(met['exactitud'] * 100, 1)} %" if met else "")).classes("ti-mono text-xs"))
            _fila("Estaciones del entrenamiento", "Con estas estaciones se entrenó y evaluó el modelo; en las demás los resultados son orientativos.",
                  lambda: ui.label(", ".join(info_estacion(e)["nombre"] for e in datos.estaciones_modelo()) or "—").classes("text-sm"))
            if solo_lectura():
                _fila("Modo servidor", "Esta copia está publicada en un servidor: el modelo y los datos solo se cambian en la computadora del administrador.",
                      lambda: ui.label("Solo lectura").classes("ti-mono text-xs"))

            def importar():
                async def subir(e):
                    nombre = e.file.name if hasattr(e, "file") else e.name
                    contenido = await e.file.read() if hasattr(e, "file") else e.content.read()
                    MODELOS.mkdir(parents=True, exist_ok=True)
                    if nombre.endswith(".pt"):
                        destino = MODELOS / (nombre if nombre.startswith("terra_intel_unet") else f"terra_intel_unet_{nombre}")
                        destino.write_bytes(contenido)
                        try:
                            datos.reiniciar_modelo()
                            datos.clasificador()
                        except Exception as ex:  # noqa: BLE001
                            destino.unlink()
                            ui.notify(f"El archivo no es un modelo válido: {ex}", type="negative")
                            return
                        capas.limpiar()
                        ui.notify(f"Modelo importado: {destino.name}. Se vuelven a clasificar todos los años.", type="positive")
                        await reclasificar_todo()
                    elif nombre.endswith(".json"):
                        json.loads(contenido.decode("utf-8"))
                        (MODELOS / "metricas.json").write_bytes(contenido)
                        ui.notify("Métricas importadas", type="positive")
                    elif nombre.endswith(".png"):
                        (MODELOS / "curva_entrenamiento.png").write_bytes(contenido)

                ui.upload(on_upload=subir, auto_upload=True, multiple=True).props('accept=".pt,.json,.png" flat dense label="Elegir .pt y metricas.json"').classes("ti-subir").style("width:320px")

            if not solo_lectura():
                _fila("Importar modelo entrenado", "Elige a la vez el .pt y metricas.json que genera el entrenamiento en Colab "
                      "(10_MODELS/TERRA_INTEL). Luego se reclasifica todo solo.", importar)

            def reclasificar():
                ui.button("Volver a clasificar todo", icon="refresh", on_click=reclasificar_todo).props("outline no-caps dense")

            if not solo_lectura():
                _fila("Reclasificar", "Usa el modelo activo en todos los años y estaciones (unos segundos por año).", reclasificar)

            _seccion("Acerca de")
            ui.label(f"Terra Intel {__version__} · detección de cambios territoriales en la ciudad de Puno con Sentinel-2. "
                     "Datos: Copernicus Sentinel-2 (ESA), Cloud Score+, Dynamic World y ESA WorldCover vía Google Earth Engine.").classes("text-sm ti-tenue py-3")


def _seccion(titulo):
    ui.label(titulo).classes("text-base font-semibold pt-6 pb-1")


def _fila(titulo, ayuda, control):
    with ui.row().classes("w-full items-center justify-between no-wrap gap-6 py-3").style("border-bottom:1px solid var(--ti-borde)"):
        with ui.column().classes("gap-0"):
            ui.label(titulo).classes("text-sm font-medium")
            ui.label(ayuda).classes("text-xs ti-suave")
        control()


async def reclasificar_todo():
    pend = [(e, a) for e in datos.estaciones() for a in datos.anios(e)]
    n = ui.notification(f"Clasificando {len(pend)} compuestos…", spinner=True, timeout=None)
    for f in CACHE.glob("clases_*"):
        f.unlink()
    datos.clases_anio.cache_clear()
    datos.serie_clases.cache_clear()
    capas.limpiar()
    for i, (e, a) in enumerate(pend):
        n.message = f"Clasificando {datos.etiqueta(a, e).lower()} ({i + 1}/{len(pend)})…"
        await run.io_bound(datos.clases_anio, a, e)
    n.dismiss()
    ui.notify("Todos los años y estaciones clasificados", type="positive")
