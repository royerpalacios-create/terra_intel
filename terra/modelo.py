"""Modelo de clasificación de cobertura: U-Net (red convolucional de segmentación semántica).

Por qué U-Net
-------------
- Clasifica cada píxel usando su entorno (forma de manzanas, calles, parcelas), no solo su color. En el dataset de
  Puno superó a la línea base Random Forest por píxel: 85,8 % frente a 63,2 % de exactitud y F1 de construido 0,99
  frente a 0,92, en zonas de la ciudad no usadas para entrenar (consenso Dynamic World ∩ WorldCover).
- Es ligera (≈1,9 millones de parámetros): clasifica un año completo de Puno en segundos en CPU, sin GPU.
- Se entrena con el dataset del Drive (parches de 64 × 64 px con pseudoetiquetas Dynamic World), ver entrenamiento/.

Entrada: 15 canales = 10 bandas Sentinel-2 L2A (B2 B3 B4 B8 B5 B6 B7 B8A B11 B12, reflectancia) + 5 índices
(NDVI NDWI MNDWI NDBI SAVI). Salida: 0 sin dato/lago, 1 construido, 2 vegetación natural, 3 cultivos, 4 suelo desnudo.
"""
from pathlib import Path

import numpy as np

from .config import MODELOS

N_CANALES = 15
N_CLASES = 5  # 0 = IGNORE (nunca se predice)


# ───────────────────────────── índices espectrales ─────────────────────────────
def _nd(a, b):
    with np.errstate(divide="ignore", invalid="ignore"):
        d = a + b
        return np.where(d != 0, (a - b) / d, np.nan)


def indices(r10: np.ndarray, r20: np.ndarray) -> np.ndarray:
    """r10 = [B2, B3, B4, B8, n_obs] (10 m), r20 = [B5, B6, B7, B8A, B11, B12] (20 m) → float32 [5, H, W], NaN sin dato."""
    b3, b4, b8 = (r10[i].astype(np.float32) / 10000 for i in (1, 2, 3))
    b11 = r20[4].repeat(2, axis=0).repeat(2, axis=1).astype(np.float32) / 10000
    valido = (r10[1] > 0) & (r10[2] > 0) & (r10[3] > 0) & (b11 > 0)
    if r10.shape[0] > 4:
        valido &= r10[4] > 0
    with np.errstate(divide="ignore", invalid="ignore"):
        savi = np.where((b8 + b4 + 0.5) != 0, 1.5 * (b8 - b4) / (b8 + b4 + 0.5), np.nan)
    out = np.stack([_nd(b8, b4), _nd(b3, b8), _nd(b3, b11), _nd(b11, b8), savi]).astype(np.float32)
    out[:, ~valido] = np.nan
    return out


def canales(r10: np.ndarray, r20: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Entrada del modelo [15, H, W] float32 (igual que en el entrenamiento) y máscara de píxeles válidos."""
    bandas = np.concatenate([r10[:4], r20.repeat(2, axis=1).repeat(2, axis=2)]).astype(np.float32) / 10000
    idx = indices(r10, r20)
    # en el entrenamiento los índices se guardaron como int16 = round(índice × 10000); se replica ese redondeo
    idx = np.where(np.isfinite(idx), np.clip(np.round(idx * 10000), -32767, 32767), 0).astype(np.float32) / 10000
    valido = (r10[4] > 0) & (r10[0] > 0) if r10.shape[0] > 4 else (r10[0] > 0)
    return np.concatenate([bandas, idx]), valido


# ───────────────────────────── arquitectura ─────────────────────────────
def construir_unet(c_in: int = N_CANALES, n_cls: int = N_CLASES, base: int = 32):
    import torch
    import torch.nn as nn

    def bloque(a, b):
        return nn.Sequential(nn.Conv2d(a, b, 3, padding=1, bias=False), nn.BatchNorm2d(b), nn.ReLU(inplace=True),
                             nn.Conv2d(b, b, 3, padding=1, bias=False), nn.BatchNorm2d(b), nn.ReLU(inplace=True))

    class UNet(nn.Module):
        def __init__(self):
            super().__init__()
            c = [base, base * 2, base * 4, base * 8]
            self.e1, self.e2, self.e3, self.e4 = bloque(c_in, c[0]), bloque(c[0], c[1]), bloque(c[1], c[2]), bloque(c[2], c[3])
            self.pool = nn.MaxPool2d(2)
            self.drop = nn.Dropout2d(0.1)
            self.u3, self.d3 = nn.ConvTranspose2d(c[3], c[2], 2, 2), bloque(c[3], c[2])
            self.u2, self.d2 = nn.ConvTranspose2d(c[2], c[1], 2, 2), bloque(c[2], c[1])
            self.u1, self.d1 = nn.ConvTranspose2d(c[1], c[0], 2, 2), bloque(c[1], c[0])
            self.out = nn.Conv2d(c[0], n_cls, 1)

        def forward(self, x):
            e1 = self.e1(x)
            e2 = self.e2(self.pool(e1))
            e3 = self.e3(self.pool(e2))
            e4 = self.drop(self.e4(self.pool(e3)))
            d3 = self.d3(torch.cat([self.u3(e4), e3], 1))
            d2 = self.d2(torch.cat([self.u2(d3), e2], 1))
            d1 = self.d1(torch.cat([self.u1(d2), e1], 1))
            return self.out(d1)

    return UNet()


# ───────────────────────────── carga e inferencia ─────────────────────────────
class Clasificador:
    """Carga un modelo .pt exportado por el entrenamiento y clasifica compuestos completos."""

    def __init__(self, ruta: Path | None = None):
        import torch

        ruta = Path(ruta) if ruta else archivo_modelo()
        if ruta is None or not ruta.exists():
            raise FileNotFoundError("No hay modelo en datos/modelos/. Entrena uno (carpeta entrenamiento/) o copia el .pt.")
        ck = torch.load(ruta, map_location="cpu", weights_only=False)
        self.modelo = construir_unet(base=int(ck.get("base", 32)))
        self.modelo.load_state_dict(ck["state_dict"])
        self.modelo.eval()
        self.media = np.asarray(ck["media"], np.float32)
        self.desv = np.asarray(ck["desv"], np.float32)
        self.info = {k: v for k, v in ck.items() if k not in ("state_dict", "media", "desv")}
        self.ruta = ruta
        torch.set_num_threads(max(1, torch.get_num_threads()))

    def clasificar(self, r10: np.ndarray, r20: np.ndarray, bloque: int = 512, borde: int = 32, progreso=None) -> np.ndarray:
        """Mapa de clases uint8 [H, W]. Procesa por bloques con margen (memoria acotada, mismo resultado en el centro)."""
        import torch

        x, valido = canales(r10, r20)
        x = (x - self.media[:, None, None]) / self.desv[:, None, None]
        x = np.where(valido[None], x, 0).astype(np.float32)
        H, W = valido.shape
        out = np.zeros((H, W), np.uint8)
        pasos = [(i, j) for i in range(0, H, bloque) for j in range(0, W, bloque)]
        with torch.no_grad():
            for n, (i, j) in enumerate(pasos):
                i0, j0 = max(i - borde, 0), max(j - borde, 0)
                i1, j1 = min(i + bloque + borde, H), min(j + bloque + borde, W)
                # tamaño múltiplo de 8 (3 niveles de submuestreo)
                ph, pw = (-(i1 - i0)) % 8, (-(j1 - j0)) % 8
                t = np.pad(x[:, i0:i1, j0:j1], ((0, 0), (0, ph), (0, pw)))
                lg = self.modelo(torch.from_numpy(t)[None])[0]
                lg[0] = -1e9  # nunca IGNORE
                p = lg.argmax(0).numpy().astype(np.uint8)[: i1 - i0, : j1 - j0]
                out[i:min(i + bloque, H), j:min(j + bloque, W)] = p[i - i0:i - i0 + min(bloque, H - i), j - j0:j - j0 + min(bloque, W - j)]
                if progreso:
                    progreso((n + 1) / len(pasos))
        out[~valido] = 0
        return out


def archivo_modelo() -> Path | None:
    """El modelo más reciente en datos/modelos (terra_intel_unet*.pt o unet_*.pt)."""
    if not MODELOS.exists():
        return None
    cand = sorted(list(MODELOS.glob("terra_intel_unet*.pt")) + list(MODELOS.glob("unet_*.pt")),
                  key=lambda p: p.stat().st_mtime)
    return cand[-1] if cand else None
