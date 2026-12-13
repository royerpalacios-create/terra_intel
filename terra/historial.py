"""Historial de análisis: cada análisis guardado queda en usuario/historial.json con su miniatura."""
import json
import uuid
from datetime import datetime
from pathlib import Path

from .config import USUARIO

ARCHIVO = USUARIO / "historial.json"
MINIATURAS = USUARIO / "miniaturas"


def listar() -> list[dict]:
    if not ARCHIVO.exists():
        return []
    try:
        return json.loads(ARCHIVO.read_text(encoding="utf-8"))
    except ValueError:
        return []


def guardar(tipo: str, nombre: str, parametros: dict, resultado: dict, miniatura_png: bytes | None = None) -> dict:
    USUARIO.mkdir(exist_ok=True)
    item = {"id": uuid.uuid4().hex[:10], "tipo": tipo, "nombre": nombre, "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "parametros": parametros, "resultado": resultado, "miniatura": None}
    if miniatura_png:
        MINIATURAS.mkdir(parents=True, exist_ok=True)
        f = MINIATURAS / f"{item['id']}.png"
        f.write_bytes(miniatura_png)
        item["miniatura"] = f.name
    datos = [item] + listar()
    ARCHIVO.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    return item


def borrar(id_: str) -> None:
    datos = [d for d in listar() if d["id"] != id_]
    ARCHIVO.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    f = MINIATURAS / f"{id_}.png"
    if f.exists():
        f.unlink()


def miniatura(item: dict) -> Path | None:
    if item.get("miniatura"):
        f = MINIATURAS / item["miniatura"]
        return f if f.exists() else None
    return None
