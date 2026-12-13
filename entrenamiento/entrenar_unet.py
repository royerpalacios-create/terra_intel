"""Entrena el modelo de Terra Intel (U-Net multiestación) con el dataset SENTINEL2_PUNO_DATASET de Google Drive.

Algoritmo: U-Net (segmentación semántica). Clasifica cada píxel de 10 m mirando su entorno, por eso distingue
manzanas, calles y parcelas mejor que un clasificador por píxel (en Puno: 85,8 % frente a 63,2 % del Random Forest,
en zonas de prueba). Es ligera: entrena en ~15–25 min con la GPU T4 de Colab y clasifica un año en segundos en CPU.

Versión 1.2 (multiestación):
  · Entrena con los compuestos SR de TODAS las estaciones del dataset (seca, húmeda y, si ya existen tras la etapa
    S5b, abril y octubre–noviembre). La etiqueta es la cobertura del año (la misma para todas las estaciones), así el
    modelo aprende a reconocer la cobertura sea cual sea la época de la imagen.
  · Aumento de datos: rotación, volteo y variación de brillo (simula diferencias de iluminación y atmósfera entre
    estaciones).
  · Pérdida: entropía cruzada con pesos por clase + Dice (ayuda a las clases poco frecuentes: cultivos, suelo).
  · Evaluación en las zonas de prueba POR ESTACIÓN y en conjunto, contra Dynamic World y contra el consenso
    DW ∩ WorldCover 2020–2021; con promedio de 4 orientaciones (TTA).
  · Compara con el modelo anterior (si lo encuentra) en exactamente las mismas zonas de prueba.

Datos (todo sale del Drive, sin descargas nuevas):
  06_METADATA/PATCH_CATALOG.csv     qué parches existen, su estación y su partición (TRAIN/VALIDATION/TEST)
  05_PATCHES/NPZ/ETQ_*_c4/...npz    parches de compuestos: 10 bandas + 5 índices + etiqueta (+ consenso)
Particiones espaciales por bloques de 1,28 km: no hay fuga de información entre entrenamiento y prueba.

Salida (en <dataset>/10_MODELS/TERRA_INTEL/):
  terra_intel_unet_<fecha>.pt     el modelo (impórtalo en Terra Intel: Configuración → Importar modelo)
  metricas.json                   métricas globales y por estación, comparación con el modelo anterior
  curva_entrenamiento.png

Uso en Colab (recomendado, con GPU):   ver TERRA_INTEL_ENTRENAMIENTO.ipynb
Uso local (Drive para escritorio):     python entrenamiento/entrenar_unet.py --dataset "G:/Mi unidad/SENTINEL2_PUNO_DATASET"
"""
import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

VERSION = "1.2"
RUTA_COLAB = "/content/drive/MyDrive/SENTINEL2_PUNO_DATASET"
NOMBRES = ["construido", "vegetacion_natural", "cultivos", "suelo_desnudo"]
K = len(NOMBRES)
ORDEN_ESTACIONES = ["SECA", "HUMEDA", "POSLLUVIAS", "PRELLUVIAS"]


# ───────────────────────────── datos ─────────────────────────────
def _catalogo(raiz: Path) -> pd.DataFrame:
    cat = pd.read_csv(raiz / "06_METADATA" / "PATCH_CATALOG.csv", low_memory=False)
    c = cat[(cat.tipo_muestra == "compuesto") & (cat.incluido.astype(str) == "True") & (cat.serie == "SR")].copy()
    if "supervision" in c:
        c = c[c.supervision != "sin_supervision"]
    c["temporada"] = c.temporada.fillna("SECA") if "temporada" in c else "SECA"
    return c


def estaciones_disponibles(raiz: Path) -> list[str]:
    ests = set(_catalogo(raiz).temporada)
    return sorted(ests, key=lambda e: (ORDEN_ESTACIONES.index(e) if e in ORDEN_ESTACIONES else 99, e))


def cargar_particion(raiz: Path, split: str, cache_dir: Path, estaciones: list[str]) -> dict:
    """Lee los parches SR de una partición (una vez por estación; luego usa la caché local). Arrays compactos
    (uint16/int16/uint8): la conversión a float se hace por lotes, así caben 4 estaciones en la RAM de Colab."""
    c = _catalogo(raiz)
    c = c[c.split == split]
    partes = []
    for est in estaciones:
        sub = c[c.temporada == est]
        if sub.empty:
            continue
        cache = cache_dir / f"terra_v12_{split}_{est}_{len(sub)}.npz"
        if cache.exists():
            z = np.load(cache)
            partes.append({k: z[k] for k in z.files})
            continue
        img, idx, y, v, cons, anio = [], [], [], [], [], []
        t0 = time.time()
        for n, r in enumerate(sub.itertuples()):
            z = np.load(Path(str(r.npz).replace(RUTA_COLAB, str(raiz))))
            img.append(z["image"].astype(np.uint16))
            idx.append(z["indices"].astype(np.int16))
            y.append(z["label"].astype(np.uint8))
            v.append(z["valid_mask"].astype(np.uint8))
            cons.append(z["label_consensus"].astype(np.uint8) if "label_consensus" in z else np.zeros_like(z["label"], np.uint8))
            anio.append(int(r.anio))
            if n % 500 == 0:
                print(f"  {split} · {est}: {n}/{len(sub)} parches · {time.time() - t0:.0f} s", flush=True)
        d = {"img": np.stack(img), "idx": np.stack(idx), "y": np.stack(y), "v": np.stack(v), "c": np.stack(cons),
             "anio": np.array(anio), "est": np.array([est] * len(sub))}
        cache_dir.mkdir(parents=True, exist_ok=True)
        np.savez(cache, **d)
        partes.append(d)
    if not partes:
        raise SystemExit(f"No hay parches SR supervisados en {split} para {estaciones}")
    return {k: np.concatenate([p[k] for p in partes]) for k in partes[0]}


def subconjunto(d: dict, m: np.ndarray) -> dict:
    return {k: v[m] for k, v in d.items()}


def canales(img, idx):
    """(N,10,H,W) uint16 + (N,5,H,W) int16 → (N,15,H,W) float32: reflectancia y índices (sin dato → 0)."""
    a = img.astype(np.float32) / 10000
    b = np.where(idx == -32768, 0, idx).astype(np.float32) / 10000
    return np.concatenate([a, b], axis=1)


def normalizacion(tr, n=300_000, seed=0):
    rng = np.random.default_rng(seed)
    sel = rng.choice(len(tr["y"]), size=min(len(tr["y"]), 1500), replace=False)
    X = canales(tr["img"][sel], tr["idx"][sel]).transpose(0, 2, 3, 1).reshape(-1, 15)
    ok = (tr["v"][sel] > 0).reshape(-1)
    ii = rng.choice(np.flatnonzero(ok), size=min(n, int(ok.sum())), replace=False)
    return X[ii].mean(0).astype(np.float32), (X[ii].std(0) + 1e-6).astype(np.float32)


def lote(d, ii, media, desv, ganancia=None):
    """Tensores (x, y) normalizados de los parches ii. ganancia: (n,) brillo común de las 10 bandas (aumento)."""
    import torch

    img = d["img"][ii].astype(np.float32)
    if ganancia is not None:
        img = img * ganancia[:, None, None, None]
    x = canales(img, d["idx"][ii])
    x = (x - media[None, :, None, None]) / desv[None, :, None, None]
    v = d["v"][ii] > 0
    x = np.where(v[:, None], x, 0).astype(np.float32)
    y = np.where(v, d["y"][ii], 0).astype(np.int64)
    return torch.from_numpy(x), torch.from_numpy(y)


# ───────────────────────────── modelo (idéntico a terra/modelo.py) ─────────────────────────────
def construir_unet(c_in=15, n_cls=K + 1, base=32):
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


# ───────────────────────────── métricas ─────────────────────────────
def matriz(y_true, y_pred):
    m = (y_true > 0) & (y_pred > 0)
    return np.bincount((y_true[m].astype(int) - 1) * K + (y_pred[m].astype(int) - 1), minlength=K * K).reshape(K, K)


def metricas(cm):
    tp = np.diag(cm).astype(float)
    fp, fn = cm.sum(0) - tp, cm.sum(1) - tp
    prec, rec = tp / np.maximum(tp + fp, 1), tp / np.maximum(tp + fn, 1)
    f1 = 2 * prec * rec / np.maximum(prec + rec, 1e-9)
    iou = tp / np.maximum(tp + fp + fn, 1)
    presentes = cm.sum(1) > 0
    return {"exactitud_global": float(tp.sum() / max(cm.sum(), 1)),
            "f1_macro": float(f1[presentes].mean()) if presentes.any() else 0.0,
            "miou": float(iou[presentes].mean()) if presentes.any() else 0.0, "pixeles": int(cm.sum()), "matriz": cm.tolist(),
            "por_clase": {n: {"precision": round(float(prec[i]), 4), "exhaustividad": round(float(rec[i]), 4),
                              "f1": round(float(f1[i]), 4), "iou": round(float(iou[i]), 4), "pixeles_verdad": int(cm.sum(1)[i])}
                          for i, n in enumerate(NOMBRES)}}


def predecir(modelo, d, media, desv, dev, tam_lote=64, tta=False):
    """Clases por parche. tta: promedia las probabilidades de 4 orientaciones (más estable, 4 veces más lento)."""
    import torch

    modelo.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(d["y"]), tam_lote):
            x, _ = lote(d, np.arange(i, min(i + tam_lote, len(d["y"]))), media, desv)
            x = x.to(dev)
            if tta:
                p = 0
                for k in range(4):
                    p = p + torch.rot90(torch.softmax(modelo(torch.rot90(x, k, (2, 3))), 1), -k, (2, 3))
                lg = p
            else:
                lg = modelo(x)
            lg[:, 0] = -1e9
            out.append(lg.argmax(1).cpu().numpy().astype(np.uint8))
    return np.concatenate(out)


def evaluar(d, pred):
    v = d["v"] > 0
    r = {"pseudoetiqueta": metricas(matriz(np.where(v, d["y"], 0), np.where(v, pred, 0)))}
    if (d["c"] > 0).any():
        r["consenso_2020_2021"] = metricas(matriz(np.where(v, d["c"], 0), np.where(v, pred, 0)))
    return r


def evaluar_por_estacion(d, pred) -> dict:
    out = {"TODAS": evaluar(d, pred)}
    for est in sorted(set(d["est"]), key=lambda e: (ORDEN_ESTACIONES.index(e) if e in ORDEN_ESTACIONES else 99, e)):
        m = d["est"] == est
        out[est] = evaluar(subconjunto(d, m), pred[m])
    return out


def resumen(r: dict) -> dict:
    ref = "consenso_2020_2021" if "consenso_2020_2021" in r else "pseudoetiqueta"
    m = r[ref]
    return {"referencia": ref, "exactitud": round(m["exactitud_global"], 4), "f1_macro": round(m["f1_macro"], 4),
            "miou": round(m["miou"], 4), "f1_construido": m["por_clase"]["construido"]["f1"], "pixeles": m["pixeles"]}


# ───────────────────────────── entrenamiento ─────────────────────────────
def _dice(logits, y, n_cls):
    import torch
    import torch.nn.functional as F

    p = torch.softmax(logits.float(), 1)[:, 1:]
    m = (y > 0).unsqueeze(1).float()
    oh = F.one_hot(y.clamp(min=0), n_cls).permute(0, 3, 1, 2)[:, 1:].float()
    inter = (p * oh * m).sum((0, 2, 3))
    den = ((p + oh) * m).sum((0, 2, 3))
    presentes = oh.sum((0, 2, 3)) > 0
    d = 1 - (2 * inter + 1) / (den + 1)
    return d[presentes].mean() if presentes.any() else logits.sum() * 0


def entrenar(tr, va, epocas=40, tam_lote=32, lr=1e-3, base=32, seed=20261202, peso_dice=0.5):
    import torch
    import torch.nn as nn

    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Dispositivo: {dev}" + ("" if dev == "cuda" else "  (sin GPU: tardará mucho más)"), flush=True)
    media, desv = normalizacion(tr)
    frec = np.bincount(np.where(tr["v"] > 0, tr["y"], 0).ravel(), minlength=K + 1)[1:].astype(float)
    w = np.r_[0, 1 / np.sqrt(np.maximum(frec, 1))]
    w = w / w[1:].mean()                                   # pesos por clase: cultivos (poco frecuente) pesa más
    modelo = construir_unet(base=base).to(dev)
    ce = nn.CrossEntropyLoss(weight=torch.tensor(w, dtype=torch.float32, device=dev), ignore_index=0)
    opt = torch.optim.AdamW(modelo.parameters(), lr=lr, weight_decay=1e-4)
    n = len(tr["y"])
    pasos = epocas * int(np.ceil(n / tam_lote))
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=pasos)
    scaler = torch.amp.GradScaler("cuda", enabled=(dev == "cuda"))
    hist, mejor = [], (-1.0, None, 0)
    for ep in range(epocas):
        modelo.train()
        orden = rng.permutation(n)
        tot = 0.0
        for i in range(0, n, tam_lote):
            ii = orden[i:i + tam_lote]
            gan = rng.uniform(0.9, 1.1, len(ii)).astype(np.float32)          # brillo: iluminación/atmósfera
            x, y = lote(tr, ii, media, desv, gan)
            x, y = x.to(dev, non_blocking=True), y.to(dev, non_blocking=True)
            k = int(rng.integers(0, 4))                                      # rotación y volteo
            x, y = torch.rot90(x, k, (2, 3)), torch.rot90(y, k, (1, 2))
            if rng.random() < 0.5:
                x, y = torch.flip(x, (3,)), torch.flip(y, (2,))
            with torch.autocast(device_type=dev, enabled=(dev == "cuda")):
                lg = modelo(x)
                l = ce(lg, y) + peso_dice * _dice(lg, y, K + 1)
            opt.zero_grad(set_to_none=True)
            scaler.scale(l).backward()
            scaler.step(opt)
            scaler.update()
            sched.step()
            tot += float(l.detach()) * len(ii)
        p = predecir(modelo, va, media, desv, dev)
        m = metricas(matriz(np.where(va["v"] > 0, va["y"], 0), np.where(va["v"] > 0, p, 0)))
        hist.append({"epoca": ep + 1, "perdida": round(tot / n, 4), "val_miou": round(m["miou"], 4),
                     "val_f1_macro": round(m["f1_macro"], 4)})
        print(f"época {ep + 1:2d}/{epocas} · pérdida {hist[-1]['perdida']:.4f} · val mIoU {m['miou']:.3f} · "
              f"val F1 macro {m['f1_macro']:.3f}", flush=True)
        if m["miou"] > mejor[0]:
            mejor = (m["miou"], {k: v.detach().cpu().clone() for k, v in modelo.state_dict().items()}, ep + 1)
    modelo.load_state_dict(mejor[1])
    return modelo, media, desv, hist, dev, mejor[2]


def modelo_anterior(raiz: Path, excluir: Path | None = None):
    """El modelo más reciente ya guardado (Terra Intel o el de la etapa S12 del dataset), para comparar."""
    cand = list((raiz / "10_MODELS" / "TERRA_INTEL").glob("terra_intel_unet_*.pt")) + list((raiz / "10_MODELS").glob("unet_SR_c4_*.pt"))
    cand = [c for c in cand if c != excluir]
    return max(cand, key=lambda p: p.stat().st_mtime) if cand else None


def comparar_con(ruta: Path, te, dev, tta) -> dict | None:
    import torch

    try:
        ck = torch.load(ruta, map_location="cpu", weights_only=False)
        m = construir_unet(base=int(ck.get("base", 32))).to(dev)
        m.load_state_dict(ck["state_dict"])
        r = evaluar_por_estacion(te, predecir(m, te, np.asarray(ck["media"], np.float32), np.asarray(ck["desv"], np.float32), dev, tta=tta))
        return {"archivo": ruta.name, "por_estacion": {e: resumen(x) for e, x in r.items()}}
    except Exception as ex:  # noqa: BLE001
        print(f"   (no se pudo evaluar el modelo anterior {ruta.name}: {ex})")
        return None


def curva(hist, destino):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    h = pd.DataFrame(hist)
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.plot(h.epoca, h.val_miou, "o-", label="val_miou")
    ax.plot(h.epoca, h.val_f1_macro, "o-", label="val_f1_macro")
    ax.set_ylim(0, 1)
    ax.set_xlabel("época")
    ax.set_title("U-Net multiestación: validación por época")
    ax.legend()
    fig.tight_layout()
    fig.savefig(destino, dpi=110)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", default=RUTA_COLAB, help="carpeta SENTINEL2_PUNO_DATASET")
    ap.add_argument("--epocas", type=int, default=40)
    ap.add_argument("--lote", type=int, default=32)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--base", type=int, default=32, help="ancho de la U-Net (32 ≈ 1,9 M parámetros; 48 ≈ 4,3 M)")
    ap.add_argument("--estaciones", default="", help="p. ej. SECA,HUMEDA (vacío = todas las disponibles)")
    ap.add_argument("--sin-tta", action="store_true", help="evaluar sin promedio de orientaciones")
    ap.add_argument("--cache", default=None, help="carpeta para la caché de parches (por defecto, local)")
    a = ap.parse_args()
    main_entrenar(a.dataset, a.epocas, a.lote, a.lr, a.cache, a.base,
                  [e.strip().upper() for e in a.estaciones.split(",") if e.strip()] or None, not a.sin_tta)


def main_entrenar(dataset=RUTA_COLAB, epocas=40, lote_=32, lr=1e-3, cache=None, base=32, estaciones=None, tta=True):
    import torch

    raiz = Path(dataset)
    if not (raiz / "06_METADATA" / "PATCH_CATALOG.csv").exists():
        raise SystemExit(f"No encuentro el dataset en {raiz} (falta 06_METADATA/PATCH_CATALOG.csv)")
    disponibles = estaciones_disponibles(raiz)
    estaciones = [e for e in (estaciones or disponibles) if e in disponibles]
    print(f"Estaciones en el dataset: {', '.join(disponibles)} · se usan: {', '.join(estaciones)}", flush=True)
    cache_dir = Path(cache) if cache else (Path("/content/cache_terra") if Path("/content").exists() else raiz / "10_MODELS" / "cache_terra")
    print("1/5 · Cargando parches del Drive (la primera vez tarda; luego usa la caché)", flush=True)
    tr, va, te = (cargar_particion(raiz, s, cache_dir, estaciones) for s in ("TRAIN", "VALIDATION", "TEST"))
    for nom, d in (("entrenamiento", tr), ("validación", va), ("prueba", te)):
        print(f"   {nom}: {len(d['y'])} parches · " + " · ".join(f"{e} {int((d['est'] == e).sum())}" for e in estaciones), flush=True)
    print(f"2/5 · Entrenando U-Net multiestación ({epocas} épocas, base {base})", flush=True)
    t0 = time.time()
    modelo, media, desv, hist, dev, mejor_ep = entrenar(tr, va, epocas, lote_, lr, base)
    minutos = (time.time() - t0) / 60
    print(f"   listo en {minutos:.1f} min · mejor época {mejor_ep}", flush=True)
    print("3/5 · Evaluando en las zonas de prueba, por estación" + (" (TTA)" if tta else ""), flush=True)
    res = {"VALIDATION": evaluar_por_estacion(va, predecir(modelo, va, media, desv, dev, tta=tta)),
           "TEST": evaluar_por_estacion(te, predecir(modelo, te, media, desv, dev, tta=tta))}
    por_est = {e: resumen(r) for e, r in res["TEST"].items()}
    for e, r in por_est.items():
        print(f"   TEST {e:<11} exactitud {r['exactitud']:.3f} · F1 macro {r['f1_macro']:.3f} · mIoU {r['miou']:.3f} "
              f"· F1 construido {r['f1_construido']:.3f}  ({r['referencia']})")
    salida = raiz / "10_MODELS" / "TERRA_INTEL"
    salida.mkdir(parents=True, exist_ok=True)
    sello = datetime.now().strftime("%Y%m%d_%H%M")
    archivo = salida / f"terra_intel_unet_{sello}.pt"
    print("4/5 · Comparando con el modelo anterior (mismas zonas de prueba)", flush=True)
    previo = modelo_anterior(raiz, archivo)
    comp = comparar_con(previo, te, dev, tta) if previo else None
    if comp:
        for e, r in comp["por_estacion"].items():
            nuevo = por_est[e]
            print(f"   {e:<11} anterior {r['exactitud']:.3f} → nuevo {nuevo['exactitud']:.3f} "
                  f"({(nuevo['exactitud'] - r['exactitud']) * 100:+.1f} pp)")
    print("5/5 · Guardando", flush=True)
    torch.save({"state_dict": modelo.state_dict(), "media": media, "desv": desv, "clases": ["IGNORE"] + NOMBRES,
                "canales": "B2 B3 B4 B8 B5 B6 B7 B8A B11 B12 (DN/10000) + NDVI NDWI MNDWI NDBI SAVI",
                "arquitectura": f"UNet base={base}, 3 niveles", "base": base, "particion": "bloques 1280 m",
                "estaciones": estaciones, "version": VERSION, "run_id": sello}, archivo)
    g = por_est["TODAS"]
    met = {"modelo": "U-Net multiestación", "version": VERSION, "archivo": archivo.name, "run_id": sello,
           "fecha": datetime.now().strftime("%d/%m/%Y"), "estaciones": estaciones,
           "referencia": ("consenso Dynamic World ∩ WorldCover 2020–2021, zonas de prueba" if g["referencia"] == "consenso_2020_2021"
                          else "Dynamic World, zonas de prueba") + (" · TTA" if tta else ""),
           "exactitud": g["exactitud"], "f1_macro": g["f1_macro"], "miou": g["miou"], "f1_construido": g["f1_construido"],
           "por_estacion": {e: r for e, r in por_est.items() if e != "TODAS"},
           "resultados": {s: r["TODAS"] for s, r in res.items()},
           "resultados_por_estacion": {s: {e: x for e, x in r.items() if e != "TODAS"} for s, r in res.items()},
           "comparacion_anterior": comp, "historial": hist,
           "entrenamiento": {"epocas": epocas, "mejor_epoca": mejor_ep, "minutos": round(minutos, 1), "dispositivo": dev,
                             "base": base, "tta_evaluacion": tta, "perdida": "entropía cruzada ponderada + 0,5 × Dice",
                             "aumento": "rotación, volteo, brillo ±10 %",
                             "parches_train": int(len(tr["y"])), "parches_val": int(len(va["y"])), "parches_test": int(len(te["y"]))}}
    (salida / "metricas.json").write_text(json.dumps(met, indent=1, ensure_ascii=False), encoding="utf-8")
    curva(hist, salida / "curva_entrenamiento.png")
    print(f"Modelo: {archivo}\nMétricas: {salida / 'metricas.json'}\n"
          "Para usarlo en Terra Intel: Configuración → Importar modelo entrenado (elige el .pt y metricas.json).")
    return archivo


if __name__ == "__main__":
    main()
