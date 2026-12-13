# Terra Intel

Software en Python para detectar cambios territoriales en la **ciudad de Puno** (2016 en adelante) con imágenes satelitales **Sentinel-2**. Versión **1.2**. El lago Titicaca está excluido. Todo se usa con mapas, selectores y botones: no hace falta programar.

## Abrirlo en Visual Studio Code

1. Instala **Python 3.11 o 3.12** desde python.org (marca «Add Python to PATH») y la extensión **Python** de VS Code.
2. Descarga el proyecto y ábrelo en VS Code (**File → Open Folder**). Desde GitHub hay dos formas:
   - **Con Git (recomendado):** instala [Git LFS](https://git-lfs.com) una vez y luego ejecuta
     `git lfs install` y `git clone <URL del repositorio>`. GitHub Desktop ya trae Git LFS.
   - **Code → Download ZIP:** descomprime el ZIP. Si la app dice que no hay compuestos o modelo, el ZIP trajo solo
     punteros de LFS (archivos de 1 KB en `datos/`): usa la opción con Git.

   Las imágenes (`datos/compuestos/*.tif`) y los modelos (`*.pt`) se guardan con Git LFS, unos 370 MB en total.
3. Abre una terminal (**Terminal → New Terminal**) y ejecuta una sola vez (tarda unos minutos, sobre todo por PyTorch):
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
   En Mac o Linux, la segunda línea es `source .venv/bin/activate`.
4. Ejecuta `python main.py`, o pulsa **F5** y elige «Terra Intel».
   Se abre en el navegador en `http://localhost:8080`. Para cerrarlo, pulsa **Ctrl+C** en la terminal.

**Más fácil en Windows:**
1. Doble clic en **`instalar.bat`**, una sola vez. Comprueba Python, instala todo (PyTorch en versión CPU, más liviana) y crea el acceso directo **Terra Intel** en el Escritorio.
2. Después abre la app con ese acceso directo o con **`ejecutar.bat`**.

**Opcional, para abrirlo en una ventana propia de escritorio:** ejecuta `pip install pywebview` y luego `python main.py`. Con `python main.py --navegador` se abre siempre en el navegador.

## Estaciones del año

| Estación | Meses | En la app |
|---|---|---|
| **Húmeda** | diciembre del año anterior–marzo | incluida, 2016–2026 |
| **Abril** (fin de lluvias) | abril | incluida, 2016–2026 (sin 2017: no hubo imágenes) |
| **Seca** | mayo–septiembre | incluida, 2016–2026 |
| **Oct–nov** (inicio de lluvias) | octubre–noviembre | incluida, 2016–2025 (2026 se suma tras volver a ejecutar S5b desde el 11/12/2026) |

Las cuatro ventanas cubren el año sin solaparse.

**Cómo se usan en la app:**
- El selector **Estación** de la barra superior cambia la estación de todas las pantallas.
- La detección de cambios compara siempre la **misma estación** en dos años, para que las lluvias no se confundan con cambios del territorio.
- **Comparación temporal:**
  - cada lado del deslizador puede tener su propia estación (botón «Seca vs. húmeda»);
  - el modo **Ciclo del año** muestra la misma ciudad en las cuatro épocas.
- **Resultados** compara cada clase entre estaciones. El **Explorador** muestra la clase de un punto en todas.

**Avisos que da la app:**
- Si el modelo activo no se entrenó con una estación, sus resultados se marcan como orientativos. El modelo incluido se entrenó con las cuatro estaciones.
- Si un año tiene pocas escenas despejadas, se marca como de calidad baja (por ejemplo, húmeda 2016–2018).

**Para sumar abril, oct–nov y 2026:**
1. En el notebook del dataset, ejecuta **S5b → S6 → S7 → S8**.
2. Lleva los compuestos a la app de una de estas dos formas:
   - indica la carpeta del dataset en **Configuración → Carpeta del dataset** (con Google Drive para escritorio);
   - copia los archivos `S2PUNO_COMP_SR_*_R10.tif` y `_R20.tif` de `02_PROCESSED_IMAGES/COMPOSITES` a `datos/compuestos/`.

   La app detecta sola las estaciones y los años nuevos.

## Módulos

| Módulo | Qué hace |
|---|---|
| Inicio y resumen | Cifras principales, mapa del área y acceso rápido |
| Explorador geográfico | Mapa interactivo con capas, opacidad y mapa base. Permite medir distancias, dibujar zonas (polígono o rectángulo) y ver su cobertura, e identificar la clase de un punto año por año |
| Comparación temporal | Dos fechas con deslizador, lado a lado o superpuestas, en color real, falso color o clasificación |
| Detección de cambios | Proceso guiado: área (ciudad, zona dibujada o GeoJSON), periodos y filtros. Muestra las imágenes inicial y final, el resultado, la superficie y el porcentaje de cambio, la matriz de transición y la ganancia o pérdida por clase. Exporta PNG, CSV, GeoTIFF y GeoJSON |
| Clasificación de cobertura | Mapa de clases de cada año, superficie por clase y confiabilidad del modelo |
| Resultados y estadísticas | Evolución 2016–2025, nueva área construida por año, año de urbanización y desempeño de los modelos |
| Explorador del dataset | Compuestos disponibles, partición y resumen del dataset del Drive |
| Historial de análisis | Cada detección se guarda sola. Desde aquí se puede reabrir o generar su informe |
| Informes y exportación | Informe en PDF, Word o Excel, y capas en GeoTIFF, GeoJSON o CSV |
| Configuración | Tema oscuro o claro, unidades, paleta para daltonismo, filtros por defecto, carpeta del Drive e importación de un modelo nuevo |

## Algoritmo: U-Net

La clasificación usa una **U-Net**, una red neuronal convolucional de segmentación semántica.

- **Qué hace:** asigna a cada píxel de 10 m una de cuatro clases: construido, vegetación natural, cultivos o suelo desnudo.
- **Datos de entrada:** 15 canales por píxel, que son 10 bandas Sentinel-2 y 5 índices (NDVI, NDWI, MNDWI, NDBI y SAVI).
- **Por qué es mejor:** mira el entorno de cada píxel (formas de manzanas, calles, parcelas). En zonas de prueba que no vio al entrenar acierta el **85,8 %** de los píxeles, frente al 63,2 % de un Random Forest por píxel. En la clase construido llega a **F1 0,99**.
- **Rapidez:** clasifica un año completo en unos segundos en una laptop, sin GPU.

**Detección de cambios:** compara los mapas de dos años (post-clasificación). Usa dos filtros para que los errores del modelo no se cuenten como cambios:
- **Suavizado temporal:** cada año toma la clase más frecuente entre el año anterior, el actual y el siguiente.
- **Tamaño mínimo de cambio:** se descartan los grupos de píxeles más pequeños que el valor elegido.

## Entrenamiento con el dataset del Drive (modelo multiestación)

El modelo incluido (`datos/modelos/terra_intel_unet_20261209_1758.pt`) es la U-Net multiestación v1.2, entrenada el 09/12/2026 en Colab (GPU T4) con los parches SR de las cuatro estaciones del **SENTINEL2_PUNO_DATASET**. En las zonas de prueba, frente al consenso DW ∩ WorldCover, acierta el 85,7 % en conjunto: seca 89,5 %, húmeda 82,5 %, abril 86,6 % y oct–nov 84,0 %. El modelo anterior queda en `datos/modelos/anterior/`.

**Qué mejora el entrenamiento v1.2:**
- **Etiqueta:** la cobertura del año, la misma en todas las estaciones. El modelo aprende la cobertura en cualquier época.
- **Aumento de datos:** rotación, volteo y variación de brillo de ±10 %.
- **Pérdida:** entropía cruzada ponderada más Dice, que ayuda a cultivos y suelo desnudo.
- **Evaluación:** métricas por estación, y comparación con el modelo anterior en las mismas zonas de prueba.

**Pasos:**
1. Abre `09_PROJECT_CODE/notebooks/TERRA_INTEL_ENTRENAMIENTO.ipynb` en tu Drive con Colab. Hay una copia en `entrenamiento/`.
2. Elige **Entorno de ejecución → GPU T4** y luego **Ejecutar todas**. Tarda unos 15–25 minutos en leer los parches y otros 15–25 en entrenar.
3. El resultado queda en `10_MODELS/TERRA_INTEL/`: `terra_intel_unet_<fecha>.pt`, `metricas.json` y la curva.
4. Impórtalos en Terra Intel: **Configuración → Importar modelo entrenado** (elige los dos archivos a la vez). La app reclasifica todo sola y muestra en **Resultados** las métricas por estación.

**En local**, con Google Drive para escritorio (sin GPU es lento):

```
python entrenamiento/entrenar_unet.py --dataset "G:/Mi unidad/SENTINEL2_PUNO_DATASET" --estaciones SECA,HUMEDA
```

## Publicarlo en un servidor

- `python main.py --servidor` escucha en `0.0.0.0` y en el puerto `$PORT` (8080 por defecto), sin abrir ventana.
- En ese modo, **Configuración** queda en solo lectura: nadie puede cambiar el modelo ni los datos desde la web.
- Con Docker:

  ```
  docker build -t terra-intel .
  docker run -p 8080:8080 terra-intel
  ```

- **Requisitos del servidor:** unos 2 GB de RAM o más. El historial y las preferencias se comparten entre todos los visitantes.
- **Para la clase:** basta con abrir la app en tu PC y que tus compañeros entren a `http://<IP-de-tu-PC>:8080` en la misma red WiFi.

## Pruebas automáticas

```
python -m pytest pruebas -q
```

Comprueban, con los datos incluidos:
- el catálogo de estaciones y la grilla común;
- la clasificación (también en un recorte, que debe coincidir con la caché);
- la detección de cambios (la matriz conserva el área);
- la reproyección y los informes.

## Estructura

```
main.py                     inicia la aplicación (--navegador, --servidor)
instalar.bat / ejecutar.bat instalación y arranque en Windows (acceso directo en el Escritorio)
Dockerfile                  imagen para publicarlo en un servidor
pruebas/                    pruebas automáticas (pytest)
terra/                      núcleo: datos, modelo U-Net, cambios, geografía, informes, historial
terra/ui/                   interfaz (NiceGUI): tema, marco y una pantalla por módulo
entrenamiento/              entrenamiento de la U-Net con el dataset del Drive (script y notebook de Colab)
datos/compuestos/           compuestos Sentinel-2 SR por estación y año (incluidos: húmeda, abril y seca 2016–2026; oct–nov 2016–2025)
datos/modelos/              modelo entrenado y sus métricas
datos/cache/                mapas clasificados (se rehacen solos si cambia el modelo)
usuario/                    historial, preferencias e informes generados
assets/                     logo
```

## Limitaciones

- Las etiquetas de entrenamiento vienen de mapas globales (Dynamic World y WorldCover); no hay validación de campo.
- Con 10 m de resolución se trabaja a escala de ciudad, no de vivienda.
- La vegetación natural y el suelo desnudo cambian con las lluvias de cada año. El cambio más confiable es el de **construido**.
- El valor del último año es provisional: no hay un año posterior que confirme sus cambios.
- Cultivos (F1 0,25) y suelo desnudo (F1 0,43) siguen siendo las clases menos confiables frente al consenso. Construido es muy confiable (F1 0,99).
- Algunos años tienen pocas escenas despejadas: húmeda 2016–2018 y abril 2016 y 2018. La app los marca como de calidad baja.
- El mapa base del explorador necesita Internet. Todo lo demás funciona sin conexión.

## Licencia y atribución

- **Código:** licencia MIT (ver `LICENSE`).
- **Imágenes:** contienen datos modificados de Copernicus Sentinel-2 (2016–2026), procesados en Google Earth Engine.
- **Etiquetas de referencia:** Dynamic World (Google y World Resources Institute, CC BY 4.0) y ESA WorldCover 2021 (CC BY 4.0).
- **Servidor:** si publicas la app con `--servidor`, define la variable de entorno `TERRA_SECRETO` con una clave propia.
