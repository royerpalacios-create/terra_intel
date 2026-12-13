"""Identidad visual de Terra Intel: colores, tipografía y estilos comunes (modo oscuro y claro)."""
from nicegui import ui

CSS = """
:root, body.body--dark {
  --ti-bg:#12191C; --ti-panel:#182226; --ti-panel2:#1E2A2F; --ti-borde:#2A3A40; --ti-nav:#0F1518;
  --ti-texto:#E7EEF0; --ti-suave:#9AABB1; --ti-tenue:#B8C6CB; --ti-acento:#2FB3A4; --ti-petroleo:#1D6E77;
  --ti-activo:#1D3B40; --ti-verde:#5CC08A; --ti-ambar:#F2C14E; --ti-rojo:#F28B82; --ti-mapa:#0E1417; --ti-rejilla:#1A2428;
}
body.body--light {
  --ti-bg:#EEF2F3; --ti-panel:#FFFFFF; --ti-panel2:#F3F6F7; --ti-borde:#D5DDE0; --ti-nav:#F8FAFA;
  --ti-texto:#16222A; --ti-suave:#5A6B71; --ti-tenue:#3A4A50; --ti-acento:#1D8F84; --ti-petroleo:#1D6E77;
  --ti-activo:#DCEFED; --ti-verde:#2E8B57; --ti-ambar:#A86F00; --ti-rojo:#B3261E; --ti-mapa:#DDE4E6; --ti-rejilla:#CBD5D8;
}
body { background: var(--ti-bg) !important; color: var(--ti-texto); font-family: Inter, 'Segoe UI', Roboto, sans-serif; }
.q-page-container, .q-page { background: var(--ti-bg); }
.nicegui-content { padding: 0 !important; gap: 0 !important; }
.ti-mono { font-family: 'IBM Plex Mono', Consolas, monospace; }
.ti-suave { color: var(--ti-suave); } .ti-tenue { color: var(--ti-tenue); }
.ti-panel { background: var(--ti-panel); border: 1px solid var(--ti-borde); border-radius: 10px; }
.ti-panel2 { background: var(--ti-panel2); border-radius: 8px; }
.ti-titulo { font-size: 14px; font-weight: 600; }
.ti-etiqueta { font-size: 11px; font-weight: 600; letter-spacing: .6px; color: var(--ti-suave); text-transform: uppercase; }
.ti-kpi-valor { font-size: 24px; font-weight: 700; line-height: 1.2; }
.ti-kpi-nombre { font-size: 12px; color: var(--ti-suave); }
.ti-chip { display:inline-flex; align-items:center; gap:5px; padding:2px 9px; border-radius:10px; font-size:11px; font-weight:600; }
.ti-chip-ok { background:#1F3A2B; color:#5CC08A; } .ti-chip-aviso { background:#3A3320; color:#F2C14E; } .ti-chip-mal { background:#3D2424; color:#F28B82; }
body.body--light .ti-chip-ok { background:#DCF1E3; color:#1E6B3E; } body.body--light .ti-chip-aviso { background:#F7EBCB; color:#7A5200; }
body.body--light .ti-chip-mal { background:#F8DEDC; color:#8C1D18; }
.ti-header { background: var(--ti-panel) !important; border-bottom: 1px solid var(--ti-borde); color: var(--ti-texto) !important; }
.ti-drawer { background: var(--ti-nav) !important; border-right: 1px solid var(--ti-borde); }
.ti-nav a { display:flex; align-items:center; gap:10px; height:40px; padding:0 12px; border-radius:7px; font-size:13px;
            color: var(--ti-tenue); text-decoration:none; font-weight:500; }
.ti-nav a:hover { background: var(--ti-panel2); }
.ti-nav a.activo { background: var(--ti-activo); color: var(--ti-texto); font-weight:600; box-shadow: inset 2px 0 0 var(--ti-acento); }
.ti-mapa { background-color: var(--ti-mapa); background-image: linear-gradient(var(--ti-rejilla) 1px, transparent 1px),
           linear-gradient(90deg, var(--ti-rejilla) 1px, transparent 1px); background-size: 48px 48px; }
.ti-leyenda-item { display:flex; align-items:center; gap:8px; font-size:12px; }
.ti-cuadro { width:12px; height:12px; border-radius:3px; display:inline-block; flex-shrink:0; }
.ti-tabla { width:100%; border-collapse:separate; border-spacing:0; font-size:12px; }
.ti-tabla th, .ti-tabla td { padding:7px 8px; border-bottom:1px solid var(--ti-borde); }
.ti-tabla thead th { color: var(--ti-suave); font-weight:600; background: var(--ti-panel2); text-align:right; }
.ti-tabla thead th:first-child, .ti-tabla tbody th { text-align:left; }
.ti-tabla tbody th { font-weight:500; }
.ti-tabla td { text-align:right; font-family:'IBM Plex Mono', Consolas, monospace; }
.ti-tabla tr:last-child td, .ti-tabla tr:last-child th { border-bottom:0; }
.ti-paso { width:22px; height:22px; border-radius:11px; background: var(--ti-petroleo); color:#fff; display:inline-flex;
           align-items:center; justify-content:center; font-size:11px; font-weight:700; }
.ti-swipe { position:relative; overflow:hidden; border-radius:8px; }
.ti-swipe img { position:absolute; inset:0; width:100%; height:100%; object-fit:contain; }
.leaflet-container { background: var(--ti-mapa) !important; font-family: Inter, sans-serif; }
.q-field--outlined .q-field__control:before { border-color: var(--ti-borde) !important; }
.q-btn { text-transform: none; font-weight: 600; letter-spacing: 0; }
.q-tab { text-transform: none; }
/* botones de selector sin salto de línea */
.ti-nw .q-btn__content, .ti-estacion .q-btn__content { white-space: nowrap; }
.ti-subir { background: transparent !important; box-shadow:none; border:1px dashed var(--ti-borde); width:100%; }
.ti-subir .q-uploader__list { display:none; }
.ti-subir .q-uploader__header { background: var(--ti-panel2) !important; color: var(--ti-texto) !important; }
.nicegui-row.ti-estirar { align-items: stretch; }
"""

HEAD = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap">
"""


def aplicar(claro: bool = False):
    ui.add_head_html(HEAD)
    ui.add_css(CSS)
    ui.colors(primary="#2FB3A4", secondary="#1D6E77", accent="#5CC08A", positive="#5CC08A", negative="#F28B82",
              warning="#F2C14E", info="#4D9DE0", dark="#182226", dark_page="#12191C")
    ui.dark_mode(not claro)
