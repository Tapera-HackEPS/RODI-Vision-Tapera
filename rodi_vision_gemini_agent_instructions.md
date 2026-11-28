# Rodi Vision — Instrucciones para agente de programación (Gemini API)

## Objetivo
Implementar la integración con Gemini API para Rodi Vision, un prototipo web móvil de inspección de neumáticos y daños de vehículos para HackEPS.

Prioridades:
1. Leer el flanco del neumático desde una foto y devolver datos estructurados (Nivel 2).
2. Analizar fotos de carrocería para proponer daños visibles, ubicarlos de forma aproximada y describirlos (Nivel 5).
3. Usar Gemini para redactar texto de informes, sin permitir que el modelo invente mediciones ni conclusiones deterministas.

## Arquitectura / límites
- Frontend: la aplicación web móvil existente. No reconstruir el frontend si ya existe.
- Backend: Python + FastAPI (o el backend existente).
- Gemini debe invocarse exclusivamente desde el backend.
- Nunca exponer `GEMINI_API_KEY` en el frontend, logs, commits, respuestas visibles ni repositorio.
- Leer la clave de `GEMINI_API_KEY` desde variables de entorno.
- Añadir `.env` al `.gitignore` y crear `.env.example` sin secretos.
- Usar el SDK oficial `google-genai` de Python, salvo que el proyecto ya use un cliente compatible.
- Seleccionar un modelo Gemini con capacidad de entrada de imágenes que esté disponible en la API y sea económico. Mantener el nombre del modelo configurable por variable de entorno `GEMINI_MODEL`; documentar el valor por defecto y evitar fijarlo en múltiples archivos.
- Revisar la documentación oficial y el modelo disponible antes de codificar, ya que los nombres, cuotas y precios cambian.

## Funcionalidad A: extracción de datos de neumático
Crear una función/endpoint que reciba una foto (multipart upload) y devuelva JSON validado.

Campos de salida sugeridos:
```json
{
  "brand": null,
  "model": null,
  "width_mm": null,
  "profile_percent": null,
  "construction": null,
  "rim_diameter_inches": null,
  "load_index": null,
  "speed_index": null,
  "dot_code": null,
  "dot_week": null,
  "dot_year": null,
  "raw_text": "",
  "confidence": {},
  "warnings": []
}
```

Requisitos:
- Los campos desconocidos deben ser `null`; no adivinar ni completar.
- Mantener `raw_text` cuando sea posible.
- Validar valores y tipos en backend mediante Pydantic.
- Validar el formato de medidas (por ejemplo, 205/55 R16 91V) con parsing/regex después de OCR/IA cuando sea posible.
- El DOT de 4 cifras suele codificar semana y año (por ejemplo, 3423 = semana 34 de 2023); validar la semana (01–53) y no inventar datos.
- La IA puede sugerir; la lógica de parsing y validación del backend decide qué campos acepta.
- Incluir indicaciones de incertidumbre en `warnings` cuando el texto sea poco legible.
- Comprimir/limitar la imagen antes de enviarla (dimensiones y tamaño máximo configurable), preservando legibilidad.

## Prompt base para análisis de neumático
Usar instrucciones equivalentes a:
“Lee únicamente la información visible en el flanco del neumático. No infieras ni inventes datos. Si un campo no se distingue con seguridad, devuelve null. Devuelve JSON conforme al esquema. Extrae marca, modelo, anchura, perfil, construcción, diámetro de llanta, índice de carga, índice de velocidad y código DOT. Incluye texto visible relevante y advertencias de legibilidad.”

Implementar respuesta estructurada o JSON mode si está soportado por el SDK/modelo elegido; de lo contrario, extraer el JSON con manejo de errores y validar. No confiar ciegamente en la salida del modelo.

## Funcionalidad B: análisis de daños
Crear un endpoint que acepte una o varias imágenes de inspección y devuelva una lista de daños candidatos:

```json
{
  "detections": [
    {
      "type": "scratch",
      "vehicle_area": "front_bumper",
      "description": "Rayadura visible...",
      "severity": "minor",
      "bbox_normalized": [0.1, 0.2, 0.4, 0.5],
      "confidence": null,
      "image_index": 0,
      "uncertainty": "..."
    }
  ],
  "warnings": []
}
```

Reglas:
- Categorías sugeridas: scratch, dent, paint_damage, broken_part, wheel_damage, other.
- Severidad: minor, moderate, severe, unknown; debe ser una estimación visual, no un diagnóstico técnico.
- Zona del vehículo: usar un vocabulario controlado (front_bumper, rear_bumper, hood, roof, front_left_door, front_right_door, rear_left_door, rear_right_door, left_front_fender, right_front_fender, left_rear_quarter, right_rear_quarter, left_wheel, right_wheel, other, unknown).
- No afirmar que un daño existe si no es claramente visible; devolver `uncertain`/warnings.
- Las coordenadas de bounding box son opcionales. Si el modelo no puede estimarlas de forma fiable, devolver null. Si se usan, normalizarlas a [0,1] y validar que x1 < x2 y y1 < y2.
- Evitar duplicar el mismo daño en imágenes consecutivas; en la demo puede bastar con agrupar manualmente o por zona/descripcion, sin prometer tracking robusto.
- Guardar referencias a la imagen original y al recorte/annotación, no solamente texto.
- Añadir una confirmación del recepcionista para aceptar, editar o eliminar cada daño candidato.

## Prompt base para daños
“Inspecciona la imagen del vehículo y enumera exclusivamente daños que sean visibles. Para cada daño, describe brevemente, asigna una categoría y una severidad visual aproximada, indica la zona del vehículo y, si puedes, una bounding box normalizada [x1,y1,x2,y2] relativa a la imagen. No inventes daños. Si no estás seguro, expresa la incertidumbre. Devuelve JSON estructurado.”

## Funcionalidad C: texto de informe
- El backend construye un objeto con resultados ya validados (mediciones, datos del neumático, daños confirmados por usuario).
- Gemini puede convertirlo en un resumen comprensible y cordial para el cliente.
- No permitir que Gemini altere mediciones, DOT, recomendaciones regladas, ni invente elementos.
- Las recomendaciones y el semáforo de desgaste deben calcularse mediante código determinista y las reglas acordadas con RODI, no por el modelo.
- El resumen debe distinguir claramente entre daños detectados por IA y daños confirmados por el recepcionista.

## API/backend
Implementar endpoints coherentes con el proyecto, por ejemplo:
- `POST /api/tires/analyze-image`
- `POST /api/vehicle/damage-analysis`
- `POST /api/report/summary`

Cada endpoint debe:
- Validar tipo y tamaño de fichero.
- Manejar errores de API, timeout, cuotas y respuestas inválidas.
- Devolver errores claros y sin exponer secretos.
- Añadir límites de timeout y, si procede, reintentos limitados con backoff.
- No guardar imágenes de forma permanente sin necesidad; documentar dónde se almacenan y cómo se borran.
- Evitar logs con imágenes, datos sensibles o claves.

## UI
- Indicador de carga y progreso.
- Mostrar resultados editables.
- Mostrar incertidumbre/advertencias.
- Botón para repetir análisis.
- Para daños: imagen con marcadores/bounding boxes si existen; permitir confirmación del usuario.
- Mostrar claramente “Sugerencia de IA — pendiente de confirmación” antes de que el recepcionista acepte.
- Diseñar para móvil y para una demo rápida.

## Seguridad, privacidad y resiliencia
- Nunca poner la API key en código del cliente.
- Limitar uploads, validar MIME y comprobar que el archivo realmente sea una imagen.
- Considerar redimensionado y eliminación de metadatos EXIF.
- No usar las imágenes/datos de RODI fuera del reto; no publicarlas ni reutilizarlas.
- Implementar fallback manual para que el flujo no se bloquee si Gemini falla.
- La app debe permitir continuar con datos introducidos manualmente.
- Mantener el proveedor/modelo configurable para facilitar cambios.

## Pruebas
Añadir:
- Tests de parsing para formatos habituales de neumáticos.
- Tests DOT (validación de semana/año).
- Tests de validación del JSON del modelo y bounding boxes.
- Tests de errores: API timeout, cuota, imagen inválida, JSON malformado.
- Fixtures sintéticas o imágenes de prueba autorizadas; no incluir fotos reales del reto en repositorios públicos.
- Un modo demo/mock para poder mostrar el flujo sin llamadas a API.

## Entregables
1. Integración backend Gemini funcionando.
2. Endpoints documentados.
3. Frontend integrado.
4. `.env.example` y `.gitignore` correctos.
5. README con instalación, configuración, límites y modelo usado.
6. Tests y modo mock.
7. Una demo de extremo a extremo: foto → análisis → edición/confirmación → informe.

## Orden de implementación
1. Inspeccionar el repositorio y sus tecnologías actuales; conservar la estructura y evitar reescrituras innecesarias.
2. Añadir configuración de Gemini y un endpoint de prueba mínimo.
3. Implementar análisis de foto del flanco y validación estructurada.
4. Implementar análisis de daños.
5. Integrar resultados en UI y confirmación manual.
6. Implementar resumen de informe.
7. Añadir tests, fallback y documentación.
8. Ejecutar tests y corregir errores. No afirmar que está terminado si no se ha probado.
## Despliegue

La aplicación debe estar preparada para desplegarse en un VPS Linux propio.

- Docker y Docker Compose para gestionar los servicios.
- Backend FastAPI.
- Frontend React compilado y servido desde Nginx.
- Nginx como reverse proxy.
- HTTPS mediante Let's Encrypt.
- Variables de entorno para secretos y configuración.
- Persistencia de SQLite y archivos necesarios mediante volúmenes.
- Configuración de despliegue documentada en el README.
- Posibilidad de ejecutar toda la aplicación localmente mediante Docker Compose.