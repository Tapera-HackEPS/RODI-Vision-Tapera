# rodi-score

CLI de puntuación de Rodi Vision para los niveles 1–3. Recibe las entradas y genera un sobre JSON por elemento, como `<element_id>.json`.

## Instalación

Desde la raíz del repositorio (Python 3.11, [uv](https://docs.astral.sh/uv/)):

```
uv sync
```

## Ejecución

```
uv run rodi-score l1 --in DIR --out DIR [--today YYYY-MM-DD]
uv run rodi-score l2 --in DIR --out DIR [--ocr-engine rapid|paddle] [--today YYYY-MM-DD] [--allow-external-ai]
uv run rodi-score l3 --in DIR --out DIR [--orientation inner_left|inner_right|unknown] [--calib calibration.json]
```

- Una entrada mala nunca hace fallar el CLI. Ese elemento recibe `"status": "failed"` (los campos fallidos son `null`, nunca se omiten) y el código de salida sigue siendo 0.
- El código de salida 1 significa que el entorno está roto: falta el directorio de entrada, no se puede escribir en el de salida, no hay motor OCR para `l2`, o falta el fichero `--calib` de `l3` o no es válido.
- Por stderr sale un resumen de una línea: `N elements: ok=…, partial=…, failed=…`.
- Los identificadores que no son seguros como nombre de fichero se limpian solo para el nombre. Por ejemplo, la carpeta `front left #1` se escribe en `front_left__1.json`. El JSON mantiene `"element_id": "front left #1"` y añade el aviso `element_id sanitised for filename: …`. Funciona igual en l1, l2 y l3.
- Todos los sobres tienen la misma forma: `{schema_version: "1.0", level, element_id, status: ok|partial|failed, result, confidence, warnings, engine, processing_ms}`.

## Docker

Se compila desde la raíz del repositorio. La imagen se ejecuta con un usuario sin privilegios, no necesita red (los modelos de RapidOCR van dentro y Paddle no está instalado) y tiene `rodi-score` como punto de entrada.

```
docker build -f scoring/Dockerfile -t rodi-score .
mkdir -p in out
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -v $PWD/in:/in:ro -v $PWD/out:/out rodi-score l3 --in /in --out /out
```

`--user "$(id -u):$(id -g)"` (la opción preferida) ejecuta el contenedor con tu usuario, así el `out` montado sigue siendo escribible y los JSON son tuyos. La alternativa es mantener el usuario por defecto de la imagen y abrir el directorio con `chmod 777 out`. Un `--out` sin permiso de escritura es un entorno roto: el CLI lo comprueba antes de leer ninguna entrada y sale con 1 y `error: output directory not writable: …`.

`scoring/docker-smoke.sh` compila la imagen y ejecuta `l1` sobre `scoring/tests/fixtures/cli/` con `--network none`. La imagen no se ha compilado en el Mac de desarrollo (no tiene Docker), así que ejecuta antes el script en el VPS o en Docker Desktop. `ALLOW_EXTERNAL_AI` sigue en `false`; pasa `-e GEMINI_API_KEY=...` y `--allow-external-ai` a `l2` solo si lo aceptas.

## Nivel 1: texto del flanco

Entrada: cada `*.txt` es un elemento (el nombre del fichero sin extensión es el id), cada `*.csv` tiene las columnas `id,text` y cada `*.jsonl` tiene un `{"id": …, "text": …}` por línea. `--today` fija la fecha a partir de la que se calcula la edad del neumático.

```
uv run rodi-score l1 --in samples/l1 --out out/l1 --today 2026-11-28
```

`out/l1/t1.json` para `205/55 R16 91V DOT XXXX 3423`:

```json
{
  "schema_version": "1.0", "level": 1, "element_id": "t1", "status": "ok",
  "result": {
    "raw_input": "205/55 R16 91V DOT XXXX 3423",
    "size": {"width_mm": 205, "aspect_ratio_pct": 55, "construction": "R", "rim_diameter_in": 16,
             "load_index": 91, "load_kg": 615, "speed_rating": "V", "speed_kmh": 240,
             "normalized": "205/55 R16 91V"},
    "dot": {"raw": "205/55 R16 91V DOT XXXX 3423", "plant_code": "XX", "date_code": "3423",
            "week": 34, "year": 2023, "manufactured_on": "2023-08-21", "age_years": 3.3},
    "flags": {"xl": false, "run_flat": false, "m_s": false, "3pmsf": false}
  },
  "confidence": 1.0, "warnings": [], "engine": "regex", "processing_ms": 0
}
```

## Nivel 2: foto del flanco (OCR)

Entrada: cada imagen del nivel superior (`.jpg .jpeg .png .webp .heic`) es un elemento, y cada subcarpeta es un elemento formado por todas las imágenes que contiene (por ejemplo, un primer plano de la medida y otro del DOT). El OCR se ejecuta en local con RapidOCR (por defecto) o PaddleOCR (`--ocr-engine paddle`). Una imagen corrupta da `failed`.

```
uv run rodi-score l2 --in samples/l2 --out out/l2
```

El resultado tiene los campos del nivel 1 más `brand`, `model`, `ocr` y `field_confidence`. Este ejemplo es ilustrativo y está acortado: el `raw_text` real repite el texto una vez por cada variante de la imagen leída.

```json
{
  "schema_version": "1.0", "level": 2, "element_id": "tyre2", "status": "ok",
  "result": {
    "raw_input": "205/55 R16 91V DOT 3423",
    "size": {"width_mm": 205, "aspect_ratio_pct": 55, "construction": "R", "rim_diameter_in": 16,
             "load_index": 91, "load_kg": 615, "speed_rating": "V", "speed_kmh": 240,
             "normalized": "205/55 R16 91V"},
    "dot": {"raw": "205/55 R16 91V DOT 3423", "plant_code": null, "date_code": "3423", "week": 34, "year": 2023,
            "manufactured_on": "2023-08-21", "age_years": 3.3},
    "flags": {"xl": false, "run_flat": false, "m_s": false, "3pmsf": false},
    "brand": null, "model": null,
    "ocr": {"raw_text": "205/55 R16 91V DOT 3423",
            "tokens": [{"text": "205/55 R16 91V", "conf": 0.9}, {"text": "DOT 3423", "conf": 0.9}]},
    "field_confidence": {"size": 0.9, "dot": 0.9}
  },
  "confidence": 0.9, "warnings": [], "engine": "rapidocr", "processing_ms": 850
}
```

### `--allow-external-ai`

La IA externa está **desactivada por defecto**, así que ningún dato sale de la máquina. Con `--allow-external-ai`, `l2` puede recurrir a Google Gemini (plan gratuito, cuyos datos Google puede reutilizar) **solo** cuando el OCR local no encuentra una medida o un DOT plausibles. Necesita `GEMINI_API_KEY` en el entorno; `GEMINI_MODEL` es opcional. La clave nunca se registra en los logs. El texto de Gemini pasa después por el mismo parser de expresiones regulares, y `engine` pasa a ser `"gemini"`. Los niveles 1 y 3 nunca llaman a un servicio externo.

## Nivel 3: profundidad del dibujo (perfil lateral + tarjeta ArUco)

Protocolo de captura: sujeta la tarjeta impresa (`assets/aruco_card/`) en el plano de la sección transversal del neumático y fotografía a lo largo de la banda de rodadura desde unos 35–40 cm con zoom 2×. **Haz 3 fotos por neumático.** Con 1 o 2 también funciona, pero la fusión de 2 fotos no puede descartar un valor atípico: con dos lecturas la mediana es su media, así que una lectura mala nunca se descarta y arrastra el resultado a medio camino. Con 3 fotos, se descarta la lectura que se aleje más de 0,5 mm de la mediana.

Estructura de la entrada. Cada caso de abajo es un elemento, es decir, un neumático. **Mejor usar carpetas.**

- `<id>/` (recomendado): una subcarpeta cuyas imágenes son todas fotos del neumático `<id>`, por ejemplo `front_left/a.jpg` y `front_left/b.jpg`.
- `<prefijo>_<N>.<ext>` en el nivel superior, con N un único dígito del 1 al 9, se agrupa bajo `<prefijo>` **solo cuando al menos 2 ficheros comparten ese prefijo**. Así, `t1_1.jpg`, `t1_2.jpg` y `t1_3.jpg` forman el elemento `t1`, ordenados por N.
- Cualquier otra imagen del nivel superior es un elemento de una sola foto, y su id es el nombre completo sin extensión. Así, `IMG_1234.jpg` e `IMG_1235.jpg` son dos elementos, `tyre_01.jpg` es `tyre_01` y un `t2_1.jpg` suelto es `t2_1`.

```
uv run rodi-score l3 --in samples/l3 --out out/l3 --orientation inner_left
```

- `--orientation`: `inner_left` significa que el tercio izquierdo de la tarjeta (el extremo «VEHICLE SIDE ←») es la zona interior, e `inner_right` lo contrario. El valor por defecto es `unknown`, que da el tercio izquierdo como interior y añade el aviso `orientation unknown: inner/outer may be swapped`.
- Cada foto se comprueba por separado. Una foto que falla recibe `used: false` y un `reject_reason`, y las demás siguen contando. Los motivos son:
  - `unreadable`
  - `card_not_found`, `markers_too_small`, `card_tilted`, `reprojection_error`, `blurry` (si hay varios, se unen con `,`)
  - `tread_clipped` (la banda de rodadura se sale del borde de la tarjeta)
  - `no_grooves_found` (ninguna muesca de 0,8 mm o más, así que el neumático está gastado o no hay dibujo a la vista: nunca se da como OK)
  - `implausible_profile` (no hay entre 2 y 6 ranuras)
- Entre fotos: la mediana por zona, ignorando las lecturas que se alejen más de 0,5 mm de ella. Las profundidades se calibran y luego se redondean a 0,1 mm en `depth_mm` y `min_mm`. El `traffic_light` sale del mínimo calibrado **sin redondear** (así, 2,96 mm es REPLACE aunque se muestre como 3,0): por debajo de 1,6 ILLEGAL, por debajo de 3 REPLACE, por debajo de 4 PLAN, y si no OK.
- `borrowed_zones`: un tercio de la banda sin ranura detectada toma la profundidad de la ranura más cercana, con el aviso `no groove in the <zone> third; nearest groove used`. Las ranuras de menos de 0,8 mm no se detectan, así que un tercio vacío puede estar gastado. Si una zona se toma prestada en todas las fotos conservadas, aparece en `borrowed_zones`. Su valor se mantiene en `depth_mm` (se sigue puntuando), pero queda fuera de `min_mm` y del semáforo, su confianza se reduce a la mitad, el semáforo **se limita a PLAN** (nunca OK) y se añade el aviso `<zone> third: no groove detected — check by hand, possible wear below 0.8 mm`.
- El estado es `ok` cuando se miden las 3 zonas y `partial` cuando se miden 1–2. Es `failed` cuando no se mide ninguna; entonces todas las profundidades son `null` y `engine` es `"fallback"`, lo que significa repetir la foto o introducir los datos a mano. Esto incluye un neumático en el que ninguna foto muestra la tarjeta (`card_not_found`): es `failed`, nunca `partial`. Un error interno al medir da el mismo `failed` de respaldo con el aviso `internal_error: <ErrorClass>`.
- `raw_depth_mm` contiene las profundidades fusionadas antes de calibrar (2 decimales) y es lo que ajusta `eval_l3 --fit`.

```json
{
  "schema_version": "1.0", "level": 3, "element_id": "tyreB", "status": "ok",
  "result": {
    "depth_mm": {"inner": 2.4, "centre": 4.6, "outer": 7.1},
    "min_mm": 2.4, "traffic_light": "REPLACE",
    "per_zone_confidence": {"inner": 0.854, "centre": 0.854, "outer": 0.853},
    "per_zone_spread_mm": {"inner": 0.003, "centre": 0.003, "outer": 0.003},
    "images": [
      {"file": "tyreB_1.jpg", "used": true, "mm_per_px": 0.25311, "marker_reproj_px": 0.26,
       "grooves_mm": [2.4, 4.6, 7.1], "reject_reason": null},
      {"file": "tyreB_2.jpg", "used": true, "mm_per_px": 0.26607, "marker_reproj_px": 0.256,
       "grooves_mm": [2.4, 4.6, 7.1], "reject_reason": null},
      {"file": "tyreB_3.jpg", "used": false, "mm_per_px": null, "marker_reproj_px": null,
       "grooves_mm": [], "reject_reason": "unreadable"}
    ],
    "calibration": {"id": "identity", "a": 1.0, "b": 0.0},
    "orientation": "inner_left",
    "raw_depth_mm": {"inner": 2.42, "centre": 4.6, "outer": 7.12},
    "borrowed_zones": []
  },
  "confidence": 0.854, "warnings": ["tyreB_3.jpg: retake (unreadable)"],
  "engine": "aruco-profile", "processing_ms": 129
}
```

La confianza por zona es `clip(0.4·calidad + 0.3·(1 − dispersión/0.5) + 0.3·min(n,3)/3, 0, 1)`. Aquí `n` es el número de fotos conservadas y la calidad sale del error de reproyección de los marcadores en mm. La confianza del sobre es la media de las 3 zonas, y las zonas sin medir cuentan como 0.

### Segundo método: una moneda de 1 € (sin imprimir nada)

Mete una moneda de 1 € de canto en una ranura hasta que toque el fondo, apoyada en la pared de la ranura más cercana a la cámara, y fotografía su cara de frente desde el lado del neumático, a un palmo de distancia, **con el móvil a la altura de la banda de rodadura** (desde arriba, la cámara ve el interior de la ranura por encima de la pared y la profundidad sale baja). **Una foto por zona**, con el nombre de la zona:

```text
in/t1_inner.jpg  in/t1_centre.jpg  in/t1_outer.jpg     # o in/t1/inner.jpg …
```

Nombres de zona aceptados: `inner`/`int`/`interior`, `centre`/`center`/`centro`/`cen`, `outer`/`ext`/`exterior` (en mayúsculas o minúsculas). `--method auto` (por defecto) usa la moneda cuando todas las fotos de un neumático llevan nombre de zona, y si no, la tarjeta. `--method coin` la fuerza; entonces `_1`, `_2`, `_3` sin nombre significan interior, centro y exterior.

Cómo mide (ajustado con fotos reales: anillo pálido, centro a menudo más oscuro que el anillo, tacos de color gris claro, fondos del mismo tono):
1. La moneda se encuentra por su forma (círculos de Hough), se confirma por color solo de forma relativa (el anillo es más amarillo que el centro) y luego su borde exterior se afina a nivel de subpíxel con rayos radiales. El diámetro de 23,25 mm da la escala.
2. La parte oculta es donde desaparece el color de la moneda justo dentro del borde. La línea de la banda de rodadura pasa por los puntos donde se corta, y luego se afina a lo largo del borde de color del anillo. Profundidad = radio − distancia del centro a esa línea. La rotación del móvil y un neumático inclinado no afectan.

Motor `coin-1eur`. Precisión con imágenes sintéticas (colores realistas, desenfoque, ruido, cualquier rotación): error máximo de 0,1 mm. En las primeras fotos reales la moneda y la línea de la banda se encuentran bien; la precisión frente a un profundímetro aún no se ha medido.

Motivos de rechazo: `coin_not_found`, `coin_too_small` (radio menor de 100 px: acércate), `coin_tilted` (no está de frente), `blurry`, `coin_not_in_groove` (ninguna línea de banda cruza la moneda), `implausible_depth` (fuera de 0,3–12 mm), `unreadable`.

Límites: la moneda tiene que llegar al fondo de la ranura (no apoyarse en un testigo de desgaste) y el taco de delante tiene que ser la superficie de la banda. En un neumático montado, la ranura interior se ve por encima de los otros tacos, lo que puede dar más profundidad si la banda es curva; con un neumático suelto, fotografía cada ranura desde su lado. La moneda tiene su propia calibración: `--coin-calib FICHERO` o `COIN_CALIB_PATH`.

### Calibración

Las profundidades se corrigen como `a·bruto + b` (con mínimo 0). La calibración se busca en este orden:

1. `--calib RUTA`
2. el ajuste `CALIB_PATH` (entorno o `infra/.env`)
3. la identidad (`a = 1, b = 0`)

El fichero es `{"id": "…", "a": 1.0, "b": 0.0}`, con `a` en [0,8, 1,25] y `|b| ≤ 1,0` mm. Un fichero ausente o no válido detiene la ejecución con código de salida 1. Los ficheros de calibración ajustados con datos de RODI siguen el patrón `calibration*.json`, que está en `.gitignore`: no los subas.

### `eval_l3`: precisión frente a un profundímetro

```
uv run python -m rodi_score.eval_l3 --pred out/l3 --gauge gauge.csv
uv run python -m rodi_score.eval_l3 --pred out/l3 --gauge gauge.csv --fit --out calibration.json
```

`gauge.csv` tiene las columnas `element_id,zone,gauge_mm`, donde zone es `inner`, `centre` u `outer`. La herramienta muestra el MAE, el sesgo (media de predicción − profundímetro), el |error| máximo, el % dentro de 0,5 mm, el % dentro de 1,0 mm y n, en total y por zona. Una fila del profundímetro cuya predicción es `null` o no existe cuenta en `missing` (cobertura) y queda fuera del MAE. Las zonas de `borrowed_zones` cuentan en el MAE (es lo que se puntúa) pero quedan fuera de `--fit`, porque su valor es el de una ranura vecina.

`--fit` reajusta sobre `raw_depth_mm`. Por defecto ajusta solo el desplazamiento `b` (con `a = 1`). Ajusta `a` y `b` juntos solo cuando se cumple todo esto:
- hay al menos 8 puntos
- las profundidades brutas abarcan al menos 3 mm
- la `a` ajustada está en [0,8, 1,25]
- su MAE con validación dejando uno fuera (*leave-one-out*) mejora el del ajuste solo de desplazamiento

Es una regla de seguridad. Una pendiente ajustada sobre un rango estrecho es ruido y podría convertir un neumático gastado en «OK». El `id` indica el modelo usado (`fit-offset-nN` o `fit-affine-nN`). La herramienta escribe `{id, a, b}` y muestra el MAE *leave-one-out* antes (identidad) y después (el modelo devuelto). Si el desplazamiento ajustado tiene `|b| > 1,0` mm, la herramienta se niega a escribir la calibración y sale con 1 y `calibration offset out of bounds — check gauge data` (nunca recorta el valor). `--calib` rechaza un fichero cuya `a` esté fuera de [0,8, 1,25] o cuyo `|b|` supere 1,0. Después, vuelve a ejecutar `l3` con `--calib calibration.json`.

```
L3 accuracy (pred - gauge, mm)
overall  MAE=0.000 bias=+0.000 max=0.000 <=0.5mm=100.0% <=1.0mm=100.0% n=6 missing=0
inner    MAE=0.000 bias=+0.000 max=0.000 <=0.5mm=100.0% <=1.0mm=100.0% n=2 missing=0
...
calibration fit-offset-n6: a=1.0000 b=-0.0133 (n=6) -> calibration.json
LOO MAE before (identity on raw)=0.013 after=0.008
```

### `eval_l5`: detección de daños en vídeo frente a las hojas anotadas

```
uv run python -m rodi_score.eval_l5 --videos DIR --truth truth.json --allow-external-ai
```

`truth.json` asocia cada fichero de vídeo con sus daños anotados, cada uno con los ids de zona que cuentan como acierto: `{"car.mp4": [{"zones": ["rear_bumper", "tailgate"], "note": "…"}]}`. La herramienta ejecuta el mismo proceso que la app (el fotograma más nítido de cada medio segundo, toda la vuelta en una sola llamada al proveedor) y muestra, por vídeo, encontrados/anotados, detecciones extra y cada detección con instante, zona, tipo y confianza; al final, el *recall* y la precisión totales. Sin `--allow-external-ai` (y `PROVIDER=gemini`, `GEMINI_API_KEY`) nada sale de la máquina y termina con código 2. Un fichero de verdad construido a partir de las hojas de RODI son datos de RODI: no lo subas a git.
