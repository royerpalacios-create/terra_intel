"""Detección de cambios post-clasificación: áreas, matriz de transición, año de urbanización y tendencia."""
import numpy as np
import pandas as pd
from scipy import ndimage

from .config import CLASES, KM2_PIXEL


def suavizar_temporal(clases: np.ndarray) -> np.ndarray:
    """Moda de cada píxel en la ventana año−1, año, año+1 (en los extremos, los dos años disponibles).

    Un error del clasificador en un solo año no aparece como cambio. En empate gana la clase del año central.
    Los píxeles sin dato (0) no votan y se respetan.
    """
    n = clases.shape[0]
    out = clases.copy()
    for i in range(n):
        idx = [j for j in (i - 1, i, i + 1) if 0 <= j < n]
        votos = np.stack([(clases[idx] == k).sum(0) for k in range(1, 5)])
        mejor = votos.max(0)
        central = clases[i]
        voto_central = np.take_along_axis(votos, np.clip(central.astype(int) - 1, 0, 3)[None], 0)[0]
        elegido = np.where((central > 0) & (voto_central == mejor), central, votos.argmax(0) + 1)
        out[i] = np.where(mejor > 0, elegido, 0).astype(np.uint8)
        out[i][clases[i] == 0] = 0
    return out


def areas(pila: np.ndarray, anios, mascara: np.ndarray | None = None) -> pd.DataFrame:
    filas = []
    for a, c in zip(anios, pila):
        v = c if mascara is None else c[mascara]
        cuenta = np.bincount(v.ravel(), minlength=5)
        filas.append({"Año": int(a), **{CLASES[k]: cuenta[k] * KM2_PIXEL for k in CLASES}})
    return pd.DataFrame(filas).set_index("Año")


def tendencia(serie: pd.Series) -> tuple[float, float, float]:
    x = serie.index.values.astype(float)
    y = serie.values.astype(float)
    m, b = np.polyfit(x, y, 1)
    r2 = 1 - ((y - (m * x + b)) ** 2).sum() / max(((y - y.mean()) ** 2).sum(), 1e-12)
    return float(m), float(b), float(r2)


def quitar_manchas(mascara: np.ndarray, min_pix: int) -> np.ndarray:
    if min_pix <= 1 or not mascara.any():
        return mascara
    etiquetas, n = ndimage.label(mascara, structure=np.ones((3, 3)))
    tam = np.bincount(etiquetas.ravel())
    grande = tam >= min_pix
    grande[0] = False
    return grande[etiquetas]


class Resultado:
    """Resultado de comparar dos mapas de clases (opcionalmente dentro de una zona)."""

    def __init__(self, a: np.ndarray, b: np.ndarray, min_pix: int = 10, zona: np.ndarray | None = None):
        valido = (a > 0) & (b > 0)
        if zona is not None:
            valido &= zona
        self.valido = valido
        self.cambiado = quitar_manchas(valido & (a != b), min_pix)
        self.a, self.b = a, b
        b_ef = np.where(self.cambiado, b, a)
        idx = (a[valido].astype(int) - 1) * 4 + (b_ef[valido].astype(int) - 1)
        m = np.bincount(idx, minlength=16).reshape(4, 4) * KM2_PIXEL
        nombres = list(CLASES.values())
        self.matriz = pd.DataFrame(m, index=nombres, columns=nombres)
        diag = np.diag(m)
        self.resumen = pd.DataFrame({
            "Inicial": m.sum(1), "Final": m.sum(0), "Ganancia": m.sum(0) - diag, "Pérdida": m.sum(1) - diag,
            "Neto": (m.sum(0) - diag) - (m.sum(1) - diag)}, index=nombres)
        self.area_total = float(valido.sum() * KM2_PIXEL)
        self.area_cambio = float(self.cambiado.sum() * KM2_PIXEL)
        self.pct_cambio = 100 * self.area_cambio / max(self.area_total, 1e-9)
        self.nuevo_construido = float(self.resumen.loc[CLASES[1], "Ganancia"])
        self.neto_construido = float(self.resumen.loc[CLASES[1], "Neto"])

    def codigo(self) -> np.ndarray:
        """Raster de transiciones: decenas = clase inicial, unidades = clase final, 0 = sin cambio."""
        return np.where(self.cambiado, self.a.astype(np.uint8) * 10 + self.b, 0).astype(np.uint8)


def anio_urbanizacion(pila: np.ndarray, anios, min_pix: int = 10) -> np.ndarray:
    """Primer año desde el que el píxel es construido y lo sigue siendo hasta el final (0 = no urbanizado)."""
    construido = pila == 1
    hasta_final = np.flip(np.logical_and.accumulate(np.flip(construido, 0), axis=0), 0)
    nuevo = quitar_manchas(hasta_final[-1] & ~construido[0], min_pix)
    primero = np.argmax(hasta_final, axis=0)
    return np.where(nuevo, np.asarray(anios)[primero], 0).astype(np.int16)
