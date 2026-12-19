"""Video «Puno por estaciones 2016–2026» a partir de los compuestos y clasificaciones de Terra Intel.

Requiere, además de requirements.txt:  pip install cairocffi opencv-python   y ffmpeg en el PATH.

    python videos/hacer_video_estaciones.py prueba    → cuadros de muestra (PNG) en videos/salida
    python videos/hacer_video_estaciones.py           → videos/salida/Puno_estaciones_2016-2026.mp4
"""
import subprocess
import sys
from pathlib import Path

import cairocffi as cairo
import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terra import datos  # noqa: E402
from terra.config import KM2_PIXEL, info_estacion  # noqa: E402

W, H, FPS = 1920, 1080, 30
FONDO = (15, 21, 24)                      # RGB
EST_COLOR = {"HUMEDA": (74, 144, 217), "POSLLUVIAS": (47, 179, 164), "SECA": (224, 160, 64), "PRELLUVIAS": (123, 198, 123)}
ROJO = np.array([235, 64, 52], np.uint8)
ORDEN = ["HUMEDA", "POSLLUVIAS", "SECA", "PRELLUVIAS"]
MAPA_H = 1000
SAL = Path(__file__).resolve().parent / "salida"
SAL.mkdir(parents=True, exist_ok=True)

# ── periodos en orden cronológico ──
periodos = [(e, a) for a in range(2016, 2027) for e in ORDEN if a in datos.anios(e)]
print(len(periodos), "periodos")


def construido(e, a):
    return float((datos.clases(a, True, e) == 1).sum() * KM2_PIXEL)


serie = [construido(e, a) for e, a in periodos]


def mapa(e, a) -> np.ndarray:
    """RGB del compuesto + nuevo construido respecto de la misma estación en 2016 (rojo)."""
    rgba = datos.rgb_anio(a, False, e)
    rgb = rgba[..., :3].astype(np.float32)
    alfa = rgba[..., 3:4].astype(np.float32) / 255
    base = np.array(FONDO, np.float32) * (1 - alfa) + rgb * alfa
    c = datos.clases(a, True, e)
    c0 = datos.clases(2016, True, e)
    nuevo = (c == 1) & (c0 != 1) & (c0 > 0)
    base[nuevo] = base[nuevo] * 0.25 + ROJO * 0.75
    img = base.astype(np.uint8)
    h, w = img.shape[:2]
    return cv2.resize(img, (round(w * MAPA_H / h), MAPA_H), interpolation=cv2.INTER_AREA)


def _txt(cr, x, y, s, tam, color=(1, 1, 1), peso=cairo.FONT_WEIGHT_NORMAL, alfa=1.0):
    cr.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, peso)
    cr.set_font_size(tam)
    cr.set_source_rgba(*color, alfa)
    cr.move_to(x, y)
    cr.show_text(s)


def panel(i) -> np.ndarray:
    """Panel derecho (texto + gráfico) del periodo i, como RGB uint8 de W-PX x H."""
    e, a = periodos[i]
    inf = info_estacion(e)
    pw = W - X0P
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, pw, H)
    cr = cairo.Context(sup)
    cr.set_source_rgb(*[v / 255 for v in FONDO])
    cr.paint()
    gris = (0.62, 0.69, 0.72)
    col = tuple(v / 255 for v in EST_COLOR[e])
    _txt(cr, 0, 92, "TERRA INTEL · CIUDAD DE PUNO", 22, gris, cairo.FONT_WEIGHT_BOLD)
    _txt(cr, 0, 128, "Sentinel-2 · compuestos por estación · lago Titicaca excluido", 20, gris)
    _txt(cr, 0, 262, str(a), 128, (1, 1, 1), cairo.FONT_WEIGHT_BOLD)
    cr.set_source_rgb(*col)
    cr.rectangle(0, 300, 14, 44)
    cr.fill()
    _txt(cr, 30, 334, f"{inf['nombre']} · {inf['meses']}", 34, col, cairo.FONT_WEIGHT_BOLD)
    km = serie[i]
    km0 = serie[[j for j, p in enumerate(periodos) if p == (e, 2016)][0]]
    _txt(cr, 0, 430, "Área construida", 24, gris)
    _txt(cr, 0, 500, f"{km:.1f} km²".replace(".", ","), 64, (1, 1, 1), cairo.FONT_WEIGHT_BOLD)
    d = km - km0
    if a > 2016:
        _txt(cr, 330, 500, f"{'+' if d >= 0 else ''}{d:.1f} km² desde 2016".replace(".", ","), 28,
             (0.92, 0.25, 0.2) if d > 0 else gris)
    cr.set_source_rgb(0.92, 0.25, 0.2)
    cr.rectangle(0, 536, 22, 22)
    cr.fill()
    _txt(cr, 34, 555, "Nuevo construido respecto de la misma estación en 2016", 22, gris)
    # gráfico
    gx, gy, gw, gh = 70, 640, pw - 130, 330
    ymin, ymax = 22, 30
    cr.set_line_width(1)
    for v in range(ymin, ymax + 1, 2):
        yy = gy + gh - (v - ymin) / (ymax - ymin) * gh
        cr.set_source_rgba(1, 1, 1, 0.10)
        cr.move_to(gx, yy)
        cr.line_to(gx + gw, yy)
        cr.stroke()
        _txt(cr, gx - 50, yy + 7, f"{v}", 18, gris)
    _txt(cr, gx - 50, gy - 22, "km² construidos por periodo", 20, gris)
    n = len(periodos)

    def px(j):
        return gx + j / (n - 1) * gw

    def py(v):
        return gy + gh - (v - ymin) / (ymax - ymin) * gh

    for a2 in range(2016, 2027):
        js = [j for j, p in enumerate(periodos) if p[1] == a2]
        if a2 % 2 == 0:
            _txt(cr, px(js[0]) - 4, gy + gh + 32, str(a2), 18, gris)
    for est in ORDEN:
        js = [j for j, p in enumerate(periodos) if p[0] == est and j <= i]
        if not js:
            continue
        c = tuple(v / 255 for v in EST_COLOR[est])
        cr.set_source_rgba(*c, 0.9)
        cr.set_line_width(2.5)
        for k, j in enumerate(js):
            (cr.move_to if k == 0 else cr.line_to)(px(j), py(serie[j]))
        cr.stroke()
        for j in js:
            cr.arc(px(j), py(serie[j]), 9 if j == i else 5, 0, 6.2832)
            cr.fill()
    # leyenda de estaciones
    lx = 0
    for est in ORDEN:
        c = tuple(v / 255 for v in EST_COLOR[est])
        cr.set_source_rgb(*c)
        cr.arc(lx + 8, 1038, 7, 0, 6.2832)
        cr.fill()
        t = info_estacion(est)["corto"]
        _txt(cr, lx + 22, 1045, t, 20, gris)
        lx += 50 + cr.text_extents(t)[4]
    arr = np.frombuffer(sup.get_data(), np.uint8).reshape(H, pw, 4)
    return arr[..., [2, 1, 0]].copy()


X0M = 90
mapas = None
X0P = None


def cuadro(i) -> np.ndarray:
    m = MAPAS[i]
    f = np.empty((H, W, 3), np.uint8)
    f[:] = FONDO
    y0 = (H - m.shape[0]) // 2
    f[y0:y0 + m.shape[0], X0M:X0M + m.shape[1]] = m
    f[:, X0P:] = PANELES[i]
    return f


def titulo() -> np.ndarray:
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(sup)
    cr.set_source_rgb(*[v / 255 for v in FONDO])
    cr.paint()
    _txt(cr, 160, 430, "Puno, 2016–2026", 110, (1, 1, 1), cairo.FONT_WEIGHT_BOLD)
    _txt(cr, 164, 510, "La ciudad en cuatro estaciones por año, vista por Sentinel-2", 40, (0.62, 0.69, 0.72))
    _txt(cr, 164, 600, "En rojo: área que pasó a construida respecto de la misma estación en 2016 (modelo U-Net de Terra Intel).", 26,
         (0.92, 0.25, 0.2))
    x = 164
    for est in ORDEN:
        inf = info_estacion(est)
        c = tuple(v / 255 for v in EST_COLOR[est])
        cr.set_source_rgb(*c)
        cr.rectangle(x, 668, 12, 34)
        cr.fill()
        _txt(cr, x + 24, 694, inf['corto'], 26, (0.95, 0.96, 0.97), cairo.FONT_WEIGHT_BOLD)
        _txt(cr, x + 24, 728, inf['meses'], 20, (0.62, 0.69, 0.72))
        x += 400
    _txt(cr, 164, 980, "Terra Intel · proyecto de detección de cambios territoriales · ciudad de Puno", 22, (0.5, 0.56, 0.6))
    arr = np.frombuffer(sup.get_data(), np.uint8).reshape(H, W, 4)
    return arr[..., [2, 1, 0]].copy()


MAPAS = [mapa(e, a) for e, a in periodos]
X0P = X0M + MAPAS[0].shape[1] + 90
PANELES = [panel(i) for i in range(len(periodos))]


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "prueba":
        for i in (0, 21, len(periodos) - 1):
            cv2.imwrite(str(SAL / f"prueba_{i}.png"), cv2.cvtColor(cuadro(i), cv2.COLOR_RGB2BGR))
        cv2.imwrite(str(SAL / "prueba_titulo.png"), cv2.cvtColor(titulo(), cv2.COLOR_RGB2BGR))
        return
    tmp = SAL / "puno_estaciones_tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                          "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp)], stdin=subprocess.PIPE)
    esc = p.stdin.write
    t = titulo()
    c0 = cuadro(0)
    for _ in range(int(3.0 * FPS)):
        esc(t.tobytes())
    for k in range(int(0.6 * FPS)):
        esc(cv2.addWeighted(t, 1 - k / (0.6 * FPS), c0, k / (0.6 * FPS), 0).tobytes())
    actual = c0
    for i in range(len(periodos)):
        for _ in range(int(1.1 * FPS)):
            esc(actual.tobytes())
        if i + 1 < len(periodos):
            sig = cuadro(i + 1)
            n = int(0.45 * FPS)
            for k in range(1, n + 1):
                f = cv2.addWeighted(actual, 1 - k / n, sig, k / n, 0)
                f[:, X0P:] = (actual if k < n / 2 else sig)[:, X0P:]
                esc(f.tobytes())
            actual = sig
    for _ in range(int(2.5 * FPS)):
        esc(actual.tobytes())
    p.stdin.close()
    if p.wait() == 0:
        tmp.rename(SAL / "Puno_estaciones_2016-2026.mp4")
        print("ok")


if __name__ == "__main__":
    main()
