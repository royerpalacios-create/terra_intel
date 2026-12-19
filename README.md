<p align="center">
  <img src="assets/logo.png" alt="Terra Intel" width="160">
</p>

<h1 align="center">Terra Intel</h1>

<p align="center">
  <b>Detección de cambios territoriales en la ciudad de Puno con imágenes Sentinel-2 y una U-Net</b><br>
  Python · NiceGUI · PyTorch · rasterio · versión 1.2
</p>

<p align="center">
  <img src="docs/capturas/puno_mensual.gif" alt="Puno mes a mes, 2016–2025" width="800"><br>
  <sub>Puno mes a mes, 2016–2025: mosaico Sentinel-2 de cada mes, en rojo el nuevo construido desde 2016 y, a la derecha, cuánto creció cada sector.<br>
  <a href="docs/video/Puno_mensual_2016-2025.mp4"><b>▶ Ver el video completo (MP4, 1:48, 1080p)</b></a></sub>
</p>

Terra Intel clasifica cada píxel de 10 m de la ciudad de Puno (Perú) en **construido, vegetación natural, cultivos o suelo desnudo**, compara años y estaciones, y muestra **cuánto cambió la ciudad y hacia dónde creció**. El lago Titicaca está excluido. Todo se maneja con mapas, selectores y botones: no hace falta programar.

**Resultados principales (estación seca 2016 → 2026, modelo U-Net):**

| Indicador | Valor |
|---|---|
| Área construida | 23,5 km² → 28,1 km² (**+4,7 km²**) |
| Mayor crecimiento | **Sureste** (36 % del nuevo construido), luego noroeste (18 %) y sur (15 %) |
| Qué ocupó la ciudad | Cultivos (43 %), pastizal (29 %) y suelo desnudo (28 %) |
| Dónde | El 80 % del nuevo construido está a más de 3 km de la Plaza de Armas |
| Exactitud del modelo | 85,7 % en zonas de prueba (construido: F1 0,99) |

Son valores del modelo, orientativos: las etiquetas de referencia vienen de Dynamic World y WorldCover, sin validación de campo.

---

## Capturas

### Inicio y resumen
![Inicio](docs/capturas/01_inicio.jpg)

### Detección de cambios
Se elige el área (toda la ciudad, una zona dibujada o un GeoJSON), dos periodos de la misma estación y los filtros de ruido. La app muestra las imágenes inicial y final, las zonas que cambiaron, la superficie y el porcentaje de cambio, la matriz de transición y la ganancia o pérdida por clase.

![Detección de cambios](docs/capturas/04_deteccion.jpg)

### ¿Dónde ocurrieron los cambios?
La ciudad se divide en un **centro** (1 km alrededor de la Plaza de Armas) y **8 sectores de 45°** (N, NE, E, SE, S, SO, O, NO). Para cada sector se calculan los km² de nuevo construido, su porcentaje del total y cuánto del sector cambió. También se mide a qué distancia de la plaza ocurre el crecimiento.

![Sectores](docs/capturas/06_sectores.jpg)

### Comparación temporal
Dos fechas con deslizador, lado a lado o superpuestas, en color real, falso color o clasificación. El modo **Ciclo del año** muestra la ciudad en sus cuatro estaciones.

![Comparación temporal](docs/capturas/03_comparacion.jpg)

### Clasificación de cobertura
![Clasificación](docs/capturas/05_clasificacion.jpg)

### Resultados y estadísticas
![Resultados](docs/capturas/07_resultados.jpg)

### Explorador geográfico
Capas, opacidad, medición de distancias, zonas dibujadas e identificación de la clase de un punto año por año. El mapa base (satélite o calles) necesita Internet.

![Explorador](docs/capturas/02_explorador.jpg)

### Informes, dataset, historial y configuración

| Informes PDF, Word y Excel | Explorador del dataset |
|---|---|
| ![Informes](docs/capturas/09_informes.jpg) | ![Dataset](docs/capturas/08_dataset.jpg) |
| **Historial de análisis** | **Configuración** |
| ![Historial](docs/capturas/10_historial.jpg) | ![Configuración](docs/capturas/11_configuracion.jpg) |

---

## Instalación y uso

### 1. Descargar el proyecto
Las imágenes (`datos/compuestos/*.tif`) y los modelos (`*.pt`) se guardan con **Git LFS**, unos 370 MB en total.

- **Con Git (recomendado):** instala [Git LFS](https://git-lfs.com) una vez y luego ejecuta
  ```
  git lfs install
  git clone https://github.com/royerpalacios-create/terra_intel.git
  ```
  GitHub Desktop ya trae Git LFS.
- **Code → Download ZIP:** si la app dice que no hay compuestos o modelo, el ZIP trajo solo punteros de LFS (archivos de 1 KB en `datos/`). En ese caso usa la opción con Git.

### 2a. En Windows (lo más fácil)
1. Instala **Python 3.11 o 3.12** desde python.org y marca «Add Python to PATH».
2. Doble clic en **`instalar.bat`**, una sola vez. Comprueba Python, instala todo (PyTorch en versión CPU, más liviana) y crea el acceso directo **Terra Intel** en el Escritorio.
3. Abre la app con ese acceso directo o con **`ejecutar.bat`**. Se abre en `http://localhost:8080`.

### 2b. En Visual Studio Code (o cualquier sistema)
Abre la carpeta del proyecto (**File → Open Folder**) y, en una terminal (**Terminal → New Terminal**):
```
python -m venv .venv
.venv\Scripts\activate          # Mac o Linux: source .venv/bin/activate
pip install -r requirements.txt
python main.py
```
Para cerrarla, pulsa **Ctrl+C** en la terminal.

- `python main.py --navegador` la abre siempre en el navegador.
- Con `pip install pywebview` se abre en una ventana propia de escritorio.
- La primera vez la app clasifica todos los años y estaciones con el modelo (la carpeta `datos/cache/` no se sube a GitHub). Tarda unos minutos y luego queda guardado.

---

## Módulos

| Módulo | Qué hace |
|---|---|
| Inicio y resumen | Cifras principales, mapa del área y acceso rápido |
| Explorador geográfico | Mapa interactivo con capas, opacidad y mapa base. Mide distancias, dibuja zonas (polígono o rectángulo) e identifica la clase de un punto año por año |
| Comparación temporal | Dos fechas con deslizador, lado a lado o superpuestas, en color real, falso color o clasificación |
| Detección de cambios | Proceso guiado: área, periodos y filtros. Muestra el resultado, la matriz de transición, la ganancia o pérdida por clase y **dónde ocurrieron los cambios por sector y distancia**. Exporta PNG, CSV, GeoTIFF y GeoJSON |
| Clasificación de cobertura | Mapa de clases de cada año, superficie por clase y confiabilidad del modelo |
| Resultados y estadísticas | Evolución 2016–2026, nueva área construida por año, año de urbanización y desempeño de los modelos por estación |
| Explorador del dataset | Compuestos disponibles, partición y resumen del dataset del Drive |
| Historial de análisis | Cada detección se guarda sola; se puede reabrir o generar su informe |
| Informes y exportación | Informe en PDF, Word o Excel (con la página de sectores) y capas en GeoTIFF, GeoJSON o CSV |
| Configuración | Tema oscuro o claro, unidades, paleta para daltonismo, filtros por defecto, carpeta del Drive e importación de un modelo nuevo |

## Estaciones del año

| Estación | Meses | En la app |
|---|---|---|
| **Húmeda** | diciembre del año anterior–marzo | 2016–2026 |
| **Abril** (fin de lluvias) | abril | 2016–2026 (sin 2017: no hubo imágenes) |
| **Seca** | mayo–septiembre | 2016–2026 |
| **Oct–nov** (inicio de lluvias) | octubre–noviembre | 2016–2025 |

- El selector **Estación** de la barra superior cambia todas las pantallas.
- La detección compara siempre la **misma estación** en dos años, para que las lluvias no se confundan con cambios del territorio.
- Los años con pocas escenas despejadas se marcan como de calidad baja (por ejemplo, húmeda 2016–2018 y abril 2016 y 2018).

**Para sumar oct–nov 2026 u otros compuestos nuevos:**
1. En el notebook del dataset, ejecuta **S5b → S6 → S7 → S8**.
2. Lleva los compuestos a la app de una de estas dos formas:
   - indica la carpeta del dataset en **Configuración → Carpeta del dataset** (con Google Drive para escritorio);
   - copia los archivos `S2PUNO_COMP_SR_*_R10.tif` y `_R20.tif` de `02_PROCESSED_IMAGES/COMPOSITES` a `datos/compuestos/`.

   La app detecta sola las estaciones y los años nuevos.

## Cómo funciona

```
Sentinel-2 (2015–2026)  →  dataset en Google Drive (Earth Engine + Colab)
   escenas L2A/L1C, máscaras de nubes (Cloud Score+), exclusión del lago,
   compuestos por estación, etiquetas Dynamic World, parches 128×128, splits espaciales
        ↓
U-Net (Colab, GPU T4)  →  modelo .pt  →  Terra Intel (esta app)
        ↓
clasificación por año y estación → suavizado temporal → comparación → sectores → informes
```

### Algoritmo: U-Net
- **Qué hace:** asigna a cada píxel de 10 m una de cuatro clases.
- **Entrada:** 15 canales por píxel: 10 bandas Sentinel-2 (B2, B3, B4, B8, B5, B6, B7, B8A, B11, B12) y 5 índices (NDVI, NDWI, MNDWI, NDBI, SAVI).
- **Arquitectura:** 18 capas con pesos (14 convoluciones 3×3, 3 transpuestas, 1 de salida), 1,93 millones de parámetros.
- **Entrenamiento (v1.2):** las cuatro estaciones; aumento de datos (rotación, volteo, brillo ±10 %); pérdida de entropía cruzada ponderada + Dice.
- **Por qué U-Net:** mira el entorno de cada píxel (manzanas, calles, parcelas). Acierta el **85,7 %** de los píxeles en zonas de prueba, frente al 63,2 % de un Random Forest por píxel.
- **Por estación:** seca 89,5 %, húmeda 82,5 %, abril 86,6 %, oct–nov 84,0 %.

### Detección de cambios
Compara los mapas de dos años (post-clasificación) con dos filtros contra el ruido:
- **Suavizado temporal:** cada año toma la clase más frecuente entre el año anterior, el actual y el siguiente.
- **Tamaño mínimo:** descarta grupos de píxeles más pequeños que el valor elegido (0,1 ha por defecto).

### Sectores
Centro de 1 km alrededor de la Plaza de Armas (−15,8406; −70,0280) y ocho sectores de 45° hasta el borde del área. También anillos de distancia: 0–1, 1–2, 2–3, 3–4, 4–5 y más de 5 km. Código en [`terra/sectores.py`](terra/sectores.py).

## Entrenar un modelo nuevo

1. Abre `entrenamiento/TERRA_INTEL_ENTRENAMIENTO.ipynb` en Colab con **GPU T4** y ejecuta todo (unos 30–50 min).
2. En la app: **Configuración → Importar modelo entrenado** (el `.pt` y `metricas.json`). La app reclasifica todo sola.

En local, con Google Drive para escritorio (lento sin GPU):
```
python entrenamiento/entrenar_unet.py --dataset "G:/Mi unidad/SENTINEL2_PUNO_DATASET" --estaciones SECA,HUMEDA
```

## Videos

### Puno mes a mes, 2016–2025
[**▶ Video completo (MP4, 1:48, 1080p)**](docs/video/Puno_mensual_2016-2025.mp4). Cada mes muestra:
- el mosaico Sentinel-2 del mes (mediana de sus escenas sin nubes; lo que falta se completa con meses anteriores);
- en rojo, el nuevo construido desde 2016;
- las líneas de los sectores y una barra por sector con sus km² y porcentaje;
- el sector con mayor crecimiento, cuántas escenas tuvo el mes y si incluye escenas L1C.

Termina con un resumen 2016 → 2025: el área construida pasa de **23,5 a 27,7 km² (+4,2 km²)**. Crece sobre todo hacia el **sureste (37 %)**, el noroeste (17 %) y el sur (14 %), y el **78 %** del nuevo construido está a más de 3 km de la Plaza de Armas.

El rojo sale de la clasificación de la estación seca (mayo–septiembre), la más confiable: de enero a junio se usa la del año anterior y de julio en adelante la del año en curso. Por eso el rojo cambia una vez al año, aunque el fondo cambie cada mes. Si en un mes se ve pasto verde es normal: son meses de lluvia, bofedales o chacras con riego.

### Puno por estaciones, 2016–2026

<p align="center">
  <img src="docs/capturas/puno_estaciones.gif" alt="Puno por estaciones, 2016–2026" width="760"><br>
  <sub>Las cuatro estaciones de cada año. En rojo, lo que pasó a ser construido respecto de la misma estación en 2016.</sub>
</p>

### Cómo se generan

| Video | Cómo se genera |
|---|---|
| Mes a mes 2016–2025 | `videos/TERRA_INTEL_VIDEO_MENSUAL.ipynb` en Colab (Ejecutar todo, unos 20–40 min). Usa el dataset del Drive y `videos/TERRA_INTEL_VIDEO_DATOS.npz`, que debe estar en el Drive junto al notebook |
| Por estaciones 2016–2026 | `python videos/hacer_video_estaciones.py`. Necesita además `pip install cairocffi opencv-python` y ffmpeg |

## Publicarlo en un servidor

- `python main.py --servidor` escucha en `0.0.0.0:$PORT` (8080 por defecto). En ese modo, Configuración queda en solo lectura.
- Con Docker:
  ```
  docker build -t terra-intel .
  docker run -p 8080:8080 terra-intel
  ```
- Requisitos: unos 2 GB de RAM o más. El historial y las preferencias se comparten entre todos los visitantes.
- Define la variable de entorno `TERRA_SECRETO` con una clave propia (firma la sesión de los visitantes).
- En clase basta con abrir la app en tu PC y que los demás entren a `http://<IP-de-tu-PC>:8080` en la misma red.

## Pruebas automáticas

```
python -m pytest pruebas -q
```
Comprueban el catálogo de estaciones, la clasificación, que la matriz de cambios conserve el área, la reproyección, los informes y que las estadísticas por sector sumen el total.

## Estructura

```
main.py                     inicia la aplicación (--navegador, --servidor)
instalar.bat / ejecutar.bat instalación y arranque en Windows
Dockerfile                  imagen para servidor
terra/                      núcleo: datos, modelo U-Net, cambios, sectores, geografía, informes, historial
terra/ui/                   interfaz (NiceGUI): una pantalla por módulo
entrenamiento/              entrenamiento de la U-Net (script y notebook de Colab)
videos/                     video por estaciones (script) y video mensual (notebook de Colab)
pruebas/                    pruebas automáticas (pytest)
datos/compuestos/           compuestos Sentinel-2 SR por estación y año, 2016–2026 (Git LFS)
datos/modelos/              modelo entrenado y métricas, el anterior en anterior/ (Git LFS)
datos/cache/                mapas clasificados; se generan solos y no se suben a GitHub
docs/capturas/              imágenes y GIF de este README
docs/video/                 video mensual 2016–2025 (MP4)
assets/                     logo
usuario/                    historial, preferencias e informes (se crea al usar la app; no se sube a GitHub)
```

## Limitaciones

- Las etiquetas de entrenamiento vienen de mapas globales (Dynamic World y WorldCover); no hay validación de campo.
- Con 10 m de resolución se trabaja a escala de barrio, no de vivienda. Una casa que crece en altura no se detecta.
- La vegetación natural y el suelo desnudo cambian con las lluvias de cada año. El cambio más confiable es el de **construido**.
- Cultivos (F1 0,25) y suelo desnudo (F1 0,43) son las clases menos confiables.
- El último año es provisional: no hay un año posterior que confirme sus cambios.
- El mapa base del explorador necesita Internet. Todo lo demás funciona sin conexión.

---

## Fuentes de datos
- Contiene datos **Copernicus Sentinel-2** modificados (2015–2026), procesados en Google Earth Engine (`COPERNICUS/S2_SR_HARMONIZED`, `COPERNICUS/S2_HARMONIZED`).
- **Cloud Score+** (Google), para la máscara de nubes.
- **Dynamic World V1** (Google y World Resources Institute), CC BY 4.0, como etiquetas de entrenamiento.
- **ESA WorldCover** 10 m 2020 y 2021 (© ESA WorldCover project), CC BY 4.0, para validar las etiquetas.
- **GHSL** P2023A (Comisión Europea, JRC), para definir el área urbana de estudio.
- **JRC Global Surface Water**, para la máscara del lago Titicaca.
- Mapa base del explorador: Esri World Imagery y © colaboradores de OpenStreetMap.

## Licencia

Código bajo licencia **MIT** (ver [LICENSE](LICENSE)). Los datos de terceros conservan sus propias licencias y deben citarse como se indica en «Fuentes de datos».
