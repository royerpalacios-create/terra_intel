"""Informes de detección de cambios en PDF, Word y Excel."""
import io
import json
from datetime import datetime

import numpy as np
import pandas as pd

from . import datos, geo, sectores
from .config import ASSETS, CLASES, MODELOS, colores, fmt, hexa, info_estacion

SECCIONES = {
    "resumen": "Resumen ejecutivo",
    "mapas": "Mapas: inicial, final y cambios",
    "matriz": "Matriz de transición",
    "sectores": "¿Dónde ocurrieron los cambios? (sectores)",
    "evolucion": "Gráficos de evolución",
    "metodo": "Metodología y fuentes",
    "limites": "Limitaciones y confiabilidad",
}

METODO = ("Imágenes Sentinel-2 nivel 2A (reflectancia de superficie), compuestos de mediana de la {estacion} "
          "({meses}) de cada año, con nubes filtradas por Cloud Score+ (> 0,65). El lago Titicaca y el totoral "
          "se excluyen con una máscara de agua de tres fuentes. Cada año se clasifica con una red U-Net entrenada con el "
          "dataset SENTINEL2_PUNO (etiquetas Dynamic World) en cuatro clases: construido, vegetación natural, cultivos y "
          "suelo desnudo. Los cambios se obtienen comparando los mapas de los dos años (post-clasificación), con un "
          "suavizado temporal de tres años y un tamaño mínimo de cambio para filtrar errores aislados.")
LIMITES = ("Las etiquetas de entrenamiento provienen de mapas globales (Dynamic World, WorldCover); no hay validación de "
           "campo. La resolución de 10 m sirve para la escala de ciudad, no para viviendas individuales. Los intercambios "
           "entre vegetación natural y suelo desnudo dependen de las lluvias de cada año y no siempre son cambios de uso "
           "del suelo. La clase construido es la más confiable (F1 = 0,99 frente al consenso de referencia). Compare siempre la "
           "misma estación entre años: entre estaciones cambian el verdor y el agua aunque la cobertura sea la misma.")


def metodo(est: str = "SECA") -> str:
    inf = info_estacion(est)
    return METODO.format(estacion=inf["nombre"].lower(), meses=inf["meses"])


def limites(est: str = "SECA") -> str:
    if datos.validada(est):
        return LIMITES
    ests = ", ".join(info_estacion(x)["nombre"].lower() for x in datos.estaciones_modelo())
    return (LIMITES + f" Este análisis usa la estación «{info_estacion(est)['nombre'].lower()}», con la que el modelo activo no "
            f"se entrenó (se entrenó con: {ests}): los resultados son orientativos y no tienen métricas de validación propias.")


def metricas_modelo() -> dict | None:
    f = MODELOS / "metricas.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def _texto_resumen(a0, a1, res, area_zona) -> str:
    return (f"Entre {a0} y {a1} cambió de cobertura {fmt(res.area_cambio)} km² ({fmt(res.pct_cambio, 1)} % de "
            f"{fmt(area_zona)} km² analizados). Aparecieron {fmt(res.nuevo_construido)} km² nuevos de área construida "
            f"y el cambio neto de construido fue {'+' if res.neto_construido >= 0 else ''}{fmt(res.neto_construido)} km². "
            "El resto del cambio es sobre todo intercambio entre vegetación natural y suelo desnudo.")


def _imagen_mapa(ax, rgb, titulo):
    ax.imshow(rgb)
    ax.set_title(titulo, fontsize=8, color="#3A4A50", loc="left")
    ax.axis("off")


def pdf(a0: int, a1: int, res, serie_areas: pd.DataFrame, secciones: list[str], autor: str = "", zona: str = "Ciudad completa",
        est: str = "SECA") -> bytes:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    pal = colores()
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8})
    buf = io.BytesIO()
    with PdfPages(buf) as pdfp:
        fig = plt.figure(figsize=(8.27, 11.69))  # A4
        y = 0.95
        logo = ASSETS / "logo.png"
        if logo.exists():
            from PIL import Image

            ax = fig.add_axes([0.07, 0.905, 0.09, 0.065])
            ax.imshow(Image.open(logo))
            ax.axis("off")
        fig.text(0.18, 0.955, "TERRA INTEL · INFORME DE DETECCIÓN DE CAMBIOS", fontsize=8, color="#1D6E77", weight="bold")
        fig.text(0.18, 0.93, f"{zona}, Puno · {_et(a0, est)} → {_et(a1, est)}", fontsize=15, weight="bold", color="#1F2A2E")
        fig.text(0.18, 0.912, f"Sentinel-2 L2A · {info_estacion(est)['nombre'].lower()} · modelo U-Net · lago Titicaca excluido · {datetime.now():%d/%m/%Y}"
                 + (f" · {autor}" if autor else ""), fontsize=7.5, color="#5A6B71")
        fig.add_artist(plt.Line2D([0.07, 0.93], [0.9, 0.9], color="#1D6E77", lw=1.5))
        y = 0.86
        kpis = [("Área analizada", f"{fmt(res.area_total)} km²"), ("Superficie modificada", f"{fmt(res.area_cambio)} km²"),
                ("Porcentaje de cambio", f"{fmt(res.pct_cambio, 1)} %"), ("Nueva área construida", f"{fmt(res.nuevo_construido)} km²")]
        for i, (t, v) in enumerate(kpis):
            x = 0.07 + i * 0.218
            fig.patches.append(matplotlib.patches.FancyBboxPatch((x, y - 0.012), 0.2, 0.05, boxstyle="round,pad=0.004",
                                                                 transform=fig.transFigure, fc="#EEF4F5", ec="none"))
            fig.text(x + 0.01, y + 0.022, t, fontsize=6.5, color="#5A6B71")
            fig.text(x + 0.01, y - 0.002, v, fontsize=11, weight="bold", color="#1F2A2E")
        y -= 0.04
        if "resumen" in secciones:
            fig.text(0.07, y - 0.005, _texto_resumen(_et(a0, est), _et(a1, est), res, res.area_total), fontsize=8, color="#3A4A50",
                     wrap=True, va="top")
            y -= 0.07
        if "mapas" in secciones:
            h = 0.3
            for i, (img, t) in enumerate([(_rgb_blanco(a0, est), f"Imagen inicial · {_et(a0, est)}"), (_rgb_blanco(a1, est), f"Imagen final · {_et(a1, est)}"),
                                          (_cambio_claro(res), "Cambios (color = clase final)")]):
                ax = fig.add_axes([0.07 + i * 0.295, y - h, 0.27, h])
                _imagen_mapa(ax, img, t)
            y -= h + 0.035
            for k in range(1, 5):
                fig.patches.append(matplotlib.patches.Rectangle((0.07 + (k - 1) * 0.2, y), 0.012, 0.008, transform=fig.transFigure,
                                                                fc=hexa(pal[k]), ec="none"))
                fig.text(0.087 + (k - 1) * 0.2, y + 0.001, CLASES[k], fontsize=7)
            y -= 0.03
        if "matriz" in secciones:
            fig.text(0.07, y, "Matriz de transición (km²) · filas: clase inicial · columnas: clase final", fontsize=8.5, weight="bold")
            ax = fig.add_axes([0.24, y - 0.13, 0.69, 0.12])
            ax.axis("off")
            m = res.matriz
            tab = ax.table(cellText=[[fmt(v) for v in fila] for fila in m.values], rowLabels=list(m.index),
                           colLabels=list(m.columns), loc="upper center", cellLoc="right")
            tab.auto_set_font_size(False)
            tab.set_fontsize(7.5)
            tab.scale(1, 1.25)
            for (r, c), cel in tab.get_celld().items():
                cel.set_edgecolor("#D5DDE0")
                if r == 0 or c == -1:
                    cel.set_text_props(weight="bold", color="#3A4A50")
            y -= 0.16
        fig.text(0.07, 0.03, "Terra Intel · página 1", fontsize=7, color="#8A9A9F")
        pdfp.savefig(fig)
        plt.close(fig)

        if any(s in secciones for s in ("evolucion", "metodo", "limites")):
            fig = plt.figure(figsize=(8.27, 11.69))
            y = 0.93
            if "evolucion" in secciones:
                fig.text(0.07, y, "Evolución de la cobertura", fontsize=11, weight="bold")
                ax = fig.add_axes([0.1, y - 0.3, 0.82, 0.26])
                for k in range(1, 5):
                    ax.plot(serie_areas.index, serie_areas[CLASES[k]], marker="o", ms=3, color=hexa(pal[k]), label=CLASES[k],
                            lw=2.2 if k == 1 else 1.4)
                ax.set_ylabel("km²")
                ax.grid(alpha=0.25)
                ax.legend(ncol=4, fontsize=7, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.1))
                for s in ("top", "right"):
                    ax.spines[s].set_visible(False)
                y -= 0.38
                ax = fig.add_axes([0.25, y - 0.17, 0.67, 0.16])
                r = res.resumen
                ax.barh(r.index, -r["Pérdida"], color="#9AABB1", label="Pérdida")
                ax.barh(r.index, r["Ganancia"], color=[hexa(pal[k]) for k in range(1, 5)], label="Ganancia")
                ax.axvline(0, color="#3A4A50", lw=0.8)
                ax.invert_yaxis()
                ax.set_xlabel(f"km² · {_et(a0, est)} → {_et(a1, est)} (izquierda pérdida, derecha ganancia)")
                for s in ("top", "right"):
                    ax.spines[s].set_visible(False)
                y -= 0.22
            if "metodo" in secciones:
                fig.text(0.07, y, "Metodología y fuentes", fontsize=11, weight="bold")
                fig.text(0.07, y - 0.015, metodo(est), fontsize=8, wrap=True, va="top", color="#3A4A50")
                y -= 0.13
            if "limites" in secciones:
                fig.text(0.07, y, "Limitaciones y confiabilidad", fontsize=11, weight="bold")
                fig.text(0.07, y - 0.015, limites(est), fontsize=8, wrap=True, va="top", color="#3A4A50")
                mt = metricas_modelo()
                if mt:
                    y -= 0.11
                    fig.text(0.07, y, "Desempeño del modelo en zonas de prueba (frente al consenso Dynamic World ∩ WorldCover): "
                             f"exactitud {fmt(mt['exactitud'] * 100, 1)} %, F1 macro {fmt(mt['f1_macro'])}, "
                             f"F1 construido {fmt(mt['f1_construido'])}.", fontsize=8, wrap=True, va="top", color="#3A4A50")
            fig.text(0.07, 0.03, "Terra Intel · página 2", fontsize=7, color="#8A9A9F")
            pdfp.savefig(fig)
            plt.close(fig)

        if "sectores" in secciones:
            tab, dist = sectores.por_sector(res), sectores.por_distancia(res)
            fig = plt.figure(figsize=(8.27, 11.69))
            fig.text(0.07, 0.94, "¿Dónde ocurrieron los cambios?", fontsize=13, weight="bold", color="#1F2A2E")
            fig.text(0.07, 0.92, f"Sectores cardinales y distancia desde la Plaza de Armas de Puno · {_et(a0, est)} → {_et(a1, est)}",
                     fontsize=8, color="#5A6B71")
            fig.text(0.07, 0.905, sectores.texto(tab, dist), fontsize=8.5, color="#3A4A50", wrap=True, va="top")
            ax = fig.add_axes([0.05, 0.42, 0.4, 0.4])
            _imagen_mapa(ax, sectores.dibujar(sectores.imagen_nuevo(res), color=(29, 110, 119)),
                         "Rojo: nuevo construido · gris: construido que ya existía")
            ax = fig.add_axes([0.55, 0.52, 0.36, 0.3], projection="polar")
            v = tab["Nuevo construido (km²)"].values[1:]
            ang = np.radians(np.arange(8) * 45)
            ax.bar(ang, v, width=np.radians(40), color="#E5534B", alpha=0.85)
            ax.set_theta_zero_location("N")
            ax.set_theta_direction(-1)
            ax.set_xticks(ang)
            ax.set_xticklabels(sectores.CORTOS[1:], fontsize=8, weight="bold")
            ax.tick_params(axis="y", labelsize=6, colors="#5A6B71")
            ax.set_title("Nuevo construido por dirección (km²)", fontsize=8, color="#3A4A50", pad=14)
            ax = fig.add_axes([0.6, 0.39, 0.32, 0.09])
            ax.bar(range(len(dist)), dist["Nuevo construido (km²)"], color="#E5534B")
            ax.set_xticks(range(len(dist)))
            ax.set_xticklabels(dist.index, fontsize=6.5, rotation=20)
            ax.tick_params(axis="y", labelsize=6.5)
            ax.set_title("Nuevo construido según distancia a la plaza (km²)", fontsize=7.5, color="#3A4A50", loc="left")
            for s_ in ("top", "right"):
                ax.spines[s_].set_visible(False)
            t = tab[tab["Área analizada (km²)"] > 0.01]
            ax = fig.add_axes([0.07, 0.08, 0.86, 0.25])
            ax.axis("off")
            cols = ["Nuevo construido (km²)", "% del nuevo construido", "Construido perdido (km²)", "Superficie con cambio (km²)",
                    "% del sector que cambió", "Área analizada (km²)"]
            celdas = [[fmt(r[c], 0 if c.startswith("% del nuevo") else (1 if c.startswith("%") else 2)) for c in cols] for _, r in t.iterrows()]
            tb = ax.table(cellText=celdas, rowLabels=list(t.index),
                          colLabels=["Nuevo\nconstruido km²", "% del nuevo\nconstruido", "Construido\nperdido km²", "Cambio\ntotal km²",
                                     "% del sector\nque cambió", "Área\nanalizada km²"], loc="upper center", cellLoc="right")
            tb.auto_set_font_size(False)
            tb.set_fontsize(7.5)
            tb.scale(1, 1.35)
            for (r, c), cel in tb.get_celld().items():
                cel.set_edgecolor("#D5DDE0")
                if r == 0:
                    cel.set_height(cel.get_height() * 1.6)
                if r == 0 or c == -1:
                    cel.set_text_props(weight="bold", color="#3A4A50")
            fig.text(0.07, 0.05, "Centro: radio de 1 km alrededor de la Plaza de Armas. Cada sector abarca 45° desde la plaza hasta el borde del "
                     "área de estudio; el este es casi todo lago (excluido).", fontsize=7, color="#5A6B71", wrap=True)
            fig.text(0.07, 0.03, "Terra Intel · página 3", fontsize=7, color="#8A9A9F")
            pdfp.savefig(fig)
            plt.close(fig)
    return buf.getvalue()


def _et(anio, est) -> str:
    return datos.etiqueta(anio, est)


def _rgb_blanco(anio, est="SECA") -> np.ndarray:
    rgba = datos.rgb_anio(anio, est=est)
    out = rgba[..., :3].copy()
    out[rgba[..., 3] == 0] = 255
    return out


def _cambio_claro(res) -> np.ndarray:
    """Mapa de cambios sobre fondo gris claro (para impresión)."""
    rgba = geo.colorear_cambio(res, fondo=(225, 229, 231))
    out = np.full(rgba.shape[:2] + (3,), 255, np.uint8)
    sel = rgba[..., 3] > 0
    out[sel] = rgba[sel, :3]
    return out


def excel(a0, a1, res, serie_areas: pd.DataFrame, est: str = "SECA") -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame({"Indicador": ["Periodo", "Área analizada (km²)", "Superficie modificada (km²)", "Porcentaje de cambio (%)",
                                    "Nueva área construida (km²)", "Cambio neto construido (km²)"],
                      "Valor": [f"{_et(a0, est)} → {_et(a1, est)}", round(res.area_total, 4), round(res.area_cambio, 4), round(res.pct_cambio, 2),
                                round(res.nuevo_construido, 4), round(res.neto_construido, 4)]}).to_excel(w, "Resumen", index=False)
        res.matriz.round(4).to_excel(w, "Matriz de transición")
        res.resumen.round(4).to_excel(w, "Ganancia y pérdida")
        serie_areas.round(4).to_excel(w, "Áreas por año")
        sectores.por_sector(res).round(4).to_excel(w, "Por sector")
        sectores.por_distancia(res).round(4).to_excel(w, "Por distancia a la plaza")
    return buf.getvalue()


def word(a0, a1, res, secciones: list[str], autor: str = "", zona: str = "Ciudad completa", est: str = "SECA") -> bytes | None:
    try:
        from docx import Document
        from docx.shared import Cm
    except ImportError:
        return None
    from PIL import Image

    doc = Document()
    doc.add_heading(f"Terra Intel · Detección de cambios: {zona}, Puno ({_et(a0, est)} → {_et(a1, est)})", 1)
    doc.add_paragraph(f"Sentinel-2 L2A · {info_estacion(est)['nombre'].lower()} · modelo U-Net · lago Titicaca excluido · {datetime.now():%d/%m/%Y}" + (f" · {autor}" if autor else ""))
    if "resumen" in secciones:
        doc.add_paragraph(_texto_resumen(_et(a0, est), _et(a1, est), res, res.area_total))
    if "mapas" in secciones:
        for img, t in [(_rgb_blanco(a0, est), f"Imagen {_et(a0, est)}"), (_rgb_blanco(a1, est), f"Imagen {_et(a1, est)}"), (_cambio_claro(res), "Cambios detectados")]:
            b = io.BytesIO()
            Image.fromarray(img).save(b, "PNG")
            b.seek(0)
            doc.add_paragraph(t)
            doc.add_picture(b, width=Cm(7))
    if "matriz" in secciones:
        doc.add_heading("Matriz de transición (km²)", 2)
        m = res.matriz
        t = doc.add_table(rows=len(m) + 1, cols=len(m.columns) + 1)
        t.style = "Light Grid Accent 1"
        t.cell(0, 0).text = "Desde \\ Hacia"
        for j, c in enumerate(m.columns):
            t.cell(0, j + 1).text = c
        for i, (idx, fila) in enumerate(m.iterrows()):
            t.cell(i + 1, 0).text = idx
            for j, v in enumerate(fila):
                t.cell(i + 1, j + 1).text = fmt(v)
    if "sectores" in secciones:
        tab, dist = sectores.por_sector(res), sectores.por_distancia(res)
        doc.add_heading("¿Dónde ocurrieron los cambios?", 2)
        doc.add_paragraph(sectores.texto(tab, dist))
        b = io.BytesIO()
        Image.fromarray(sectores.dibujar(sectores.imagen_nuevo(res), color=(29, 110, 119))).save(b, "PNG")
        b.seek(0)
        doc.add_picture(b, width=Cm(9))
        t = tab[tab["Área analizada (km²)"] > 0.01]
        cab = ["Sector", "Nuevo construido (km²)", "% del nuevo construido", "Construido perdido (km²)", "Cambio total (km²)", "% del sector que cambió"]
        tw = doc.add_table(rows=len(t) + 1, cols=len(cab))
        tw.style = "Light Grid Accent 1"
        for j, c in enumerate(cab):
            tw.cell(0, j).text = c
        for i, (nom, r) in enumerate(t.iterrows()):
            vals = [nom, fmt(r["Nuevo construido (km²)"]), f"{fmt(r['% del nuevo construido'], 0)} %", fmt(r["Construido perdido (km²)"]),
                    fmt(r["Superficie con cambio (km²)"]), f"{fmt(r['% del sector que cambió'], 1)} %"]
            for j, v in enumerate(vals):
                tw.cell(i + 1, j).text = v
        doc.add_paragraph("Centro: radio de 1 km alrededor de la Plaza de Armas. Cada sector abarca 45° desde la plaza hasta el borde del área de estudio.")
    if "metodo" in secciones:
        doc.add_heading("Metodología y fuentes", 2)
        doc.add_paragraph(metodo(est))
    if "limites" in secciones:
        doc.add_heading("Limitaciones y confiabilidad", 2)
        doc.add_paragraph(limites(est))
    b = io.BytesIO()
    doc.save(b)
    return b.getvalue()
