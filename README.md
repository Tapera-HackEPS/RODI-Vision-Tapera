# Rodi Vision 

HackEPS 2026, reto de Rodi Motor Services.

Una app web para el móvil del recepcionista (4 flancos, 4 dibujos de neumático con la tarjeta RODI, daños sobre un diagrama del coche, informe para el cliente) y un panel para el jefe de taller en el PC. La misma URL elige la vista: los móviles van a `/m` y los PC a `/d` (`?view=mobile|dashboard` o el botón de la cabecera para cambiar).

## Cómo se usa

Abre la app en un móvil (en la misma Wi-Fi que el portátil que la ejecuta, o con el enlace HTTPS de `infra/tunnel.sh`) y en un PC. El móvil abre el **flujo de recepción** y el PC el **panel del jefe de taller**; el botón de la cabecera cambia de vista y `?view=mobile|dashboard` fuerza una. La guía completa del recepcionista está dentro de la app (el botón **?**, `/m/guia`).

1. **Inicio**: escribe la matrícula y toca *Empezar recepción*. Todo se guarda en el servidor, así que si se cierra la página se retoma desde *Seguir con una recepción abierta*.
2. **Neumáticos** (toca cada uno de los 4 neumáticos del coche):
   - *Flanco*: foto de la medida y el DOT. Si no se puede leer, se escriben en el formulario.
   - *Dibujo*, de dos maneras (se cambia arriba y se recuerda):
     - *Moneda 1 €* (por defecto, sin imprimir nada): una moneda de 1 € metida de canto en la ranura, una foto de frente por zona (interior, centro, exterior).
     - *Tarjeta*: 1–3 fotos de la tarjeta RODI impresa apoyada de canto contra la banda de rodadura (≈40 cm, zoom 2×, con los 4 cuadrados negros visibles).
     Una foto mala muestra el motivo y *Repetir foto*; *Introducir a mano* acepta lecturas del profundímetro.
   - Resultado: profundidad en 3 zonas y el semáforo (Ilegal < 1,6 mm, Sustituir < 3, Planificar < 4 o una zona sin medir, Correcto ≥ 4).
3. **Daños** (nivel 5):
   - *Grabar vuelta 360°* (o *Subir vídeo*): una vuelta lenta alrededor del coche. El servidor guarda el fotograma más nítido de cada medio segundo, hasta 90 (OpenCV, en local), y los muestra en una tira.
   - Toca un fotograma, toca el daño en él y elige la zona: el daño se guarda con ese fotograma, un recorte ampliado y el instante del vídeo («Dónde se ve» en la hoja de taller).
   - Con un proveedor de IA permitido (`PROVIDER=gemini` + `ALLOW_EXTERNAL_AI=true`), los fotogramas también se le envían y sus hallazgos llegan como *pendiente de verificar* con foto e instante: *Confirmar* o *Borrar*. Está desactivado por defecto; sin él, el vídeo sigue dando fotogramas para marcar a mano.
   - Sin vídeo: toca la zona en el diagrama del coche (el frontal arriba) o elígela de la lista; escoge tipo y gravedad; nota y foto opcionales.
4. **Informe**: vista previa, *Compartir* (el cliente abre el enlace sin contraseña), *Hoja de taller* para el mecánico y luego *Terminar recepción*.
5. **Panel** (PC): recepciones de hoy, neumáticos a sustituir o planificar, dónde aparecen los daños en el coche y enlaces a cada informe. Se actualiza cada 10 s.

## Instalación

```sh
uv sync
(cd frontend && npm ci)
git config core.hooksPath .githooks   # activa el filtro de archivos multimedia
uv run pytest -m "not slow"           # core, CLI de puntuación y API
(cd frontend && npm test)             # frontend
```

El hook de pre-commit rechaza imágenes, vídeos, PDF o archivos comprimidos en el *stage* (`jpg jpeg png heic webp gif bmp tif tiff mp4 mov avi mkv m4v 3gp zip pdf`, en mayúsculas o minúsculas) fuera de `assets/` y `frontend/public/`, para que los datos de RODI nunca lleguen a git.

## Ejecutarlo

**Desarrollo** (dos terminales, recarga en caliente):

```sh
uv run uvicorn app.main:create_app --factory --reload --app-dir api   # API en :8000
cd frontend && npm run dev                                             # app en :5173, redirige /api
```

La cámara en directo del móvil (guía de la moneda y del flanco) necesita HTTPS. En la misma Wi-Fi, ejecuta una vez `cd frontend && npm run cert` (un certificado autofirmado para la IP local del portátil, guardado en `frontend/.cert/` e ignorado por git), reinicia `npm run dev` y abre `https://<ip-del-portátil>:5173` en el móvil, aceptando el aviso una vez. «Subir foto» funciona sin HTTPS.

**Todo el stack en local** (Docker), exactamente igual que en el VPS:

```sh
cp infra/.env.example infra/.env
infra/make-password.sh 'una-clave' >> infra/.env    # después borra la línea vacía AUTH_HASH=
docker compose -f infra/docker-compose.yml up -d --build
curl -u rodi:una-clave http://localhost/api/health
infra/tunnel.sh                                      # URL HTTPS para la cámara del móvil
```

**Desplegar en el VPS**: el mismo fichero compose. En el VPS crea `infra/.env` con `SITE_ADDRESS=tu.dominio` (con el DNS apuntando a él y los puertos 80/443 abiertos) y su propia contraseña; luego, desde el portátil, ejecuta `infra/deploy.sh usuario@vps`. Caddy obtiene el certificado de Let's Encrypt por sí solo.

**Datos**: SQLite y las fotos viven en los volúmenes de Docker `rodi_db` y `rodi_media` (en desarrollo: `data/` y `media/`, ignorados por git). Se borra todo con `docker compose -f infra/docker-compose.yml down -v`.

**Fotos del dibujo**: hace falta una moneda de 1 € o la tarjeta impresa `assets/aruco_card/card_a4.pdf` (imprimir al 100 %); los dos protocolos de captura están en [scoring/README.md](scoring/README.md).

## CLI de puntuación

Los niveles 1–3, que se corrigen automáticamente, pasan por `rodi-score` (`uv run rodi-score l1|l2|l3 --in DIR --out DIR`). Las entradas, las salidas, el uso con Docker y el protocolo de captura del nivel 3 están en [scoring/README.md](scoring/README.md).

## Servicios y flujo de datos

Por defecto todo se ejecuta en local. Estos son los servicios externos que el proyecto puede usar:

- **API de Gemini** (Google, plan gratuito). Lee flancos como alternativa y propone daños a partir de los fotogramas del vídeo 360°. **Desactivada por defecto** (`ALLOW_EXTERNAL_AI=false`; el CLI solo la activa con `--allow-external-ai`) y llamada únicamente desde el backend. El plan gratuito puede permitir que Google use los datos para entrenar, así que los datos de RODI nunca se le envían salvo que se permita explícitamente.
- **Servidor de modelos de PaddleOCR** `paddleocr.bj.bcebos.com`. Solo con `--ocr-engine paddle`, en el primer uso, para descargar los modelos. Necesita red y un `HOME` con permiso de escritura.
- **Modelos de RapidOCR**. Vienen dentro del paquete (wheel), así que el motor OCR por defecto funciona sin conexión.
- **Let's Encrypt** (a través de Caddy). Solo en el VPS cuando `SITE_ADDRESS` es un dominio, para emitir el certificado HTTPS.
- **Túnel rápido de Cloudflare** (`cloudflared`, `*.trycloudflare.com`). Solo al ejecutar `infra/tunnel.sh` para llegar al portátil desde un móvil por HTTPS; el tráfico pasa por Cloudflare.
- **Auth0** (Okta, plan gratuito). Inicio de sesión del personal cuando están configurados `AUTH0_*` / `VITE_AUTH0_*` (ver más abajo); desactivado si no. Auth0 guarda las cuentas del personal (nombre, email, inicio de sesión con Google, MFA). El navegador habla con Auth0 para el login y la API descarga las claves públicas de firma de Auth0 (JWKS). Ningún dato, foto ni vídeo de RODI va a Auth0.
- **Registros usados al compilar**: PyPI (paquetes de Python), npm (paquetes del frontend), `ghcr.io/astral-sh/uv` y las imágenes base de Docker Hub `python`, `node` y `caddy`. No se descarga nada en tiempo de ejecución.

## Configuración

Copia `infra/.env.example` a `infra/.env` y edítalo. `infra/.env` está ignorado por git.

### Inicio de sesión del personal con Auth0 (opcional)

Sin estos ajustes no hay login (desarrollo, tests) y el stack desplegado mantiene la contraseña del sitio en Caddy. Con ellos, cada recepcionista entra con su propia cuenta. La API comprueba el token de acceso de Auth0 de cada petición (RS256, `api/app/auth.py`), el panel necesita el permiso `read:dashboard` (RBAC de Auth0) y cada recepción registra quién la hizo («Recepción: …» en la hoja de taller y en el panel). El enlace del informe del cliente y sus fotos siguen siendo públicos mediante un identificador imposible de adivinar.

Configuración única en el panel de Auth0 (plan gratuito):
1. **Applications → Create → Single Page Application.** Allowed Callback URLs, Logout URLs y Web Origins: `http://localhost:5173, https://<ip-del-portátil>:5173, https://<dominio-del-vps>`. Apunta el Domain y el Client ID.
2. **APIs → Create**, con un identificador como `https://api.rodi.vision` (la *audience*). En sus ajustes, activa *Enable RBAC* y *Add Permissions in the Access Token*. Añade el permiso `read:dashboard`.
3. **User Management → Roles:** crea *Jefe de taller* con `read:dashboard` y *Recepción* sin permisos, y asígnalos a las personas.
4. **Métodos de inicio de sesión (todos opcionales; sin cambios en el código):** email + contraseña viene activado por defecto (crea al personal en *User Management → Users*). Puedes añadir **Authentication → Passwordless** (código por email), **Authentication → Social** (Google, Microsoft…; las claves de desarrollo de Auth0 sirven para probar, en producción hace falta un cliente OAuth propio) y **Security → Multi-factor Auth** (un interruptor).
5. **Actions → Triggers → post-login:** añade una Action para que la API sepa el nombre de la persona:
   ```js
   exports.onExecutePostLogin = async (event, api) => {
     api.accessToken.setCustomClaim("https://rodi.vision/name", event.user.name || event.user.email);
   };
   ```
6. Ajustes: `AUTH0_DOMAIN=<tenant>.eu.auth0.com`, `AUTH0_AUDIENCE=https://api.rodi.vision`, `EDGE_AUTH=none` (quita la contraseña de Caddy, porque ahora la API comprueba la identidad) y `VITE_AUTH0_DOMAIN`, `VITE_AUTH0_CLIENT_ID`, `VITE_AUTH0_AUDIENCE` con los mismos valores. Docker los lee todos de `infra/.env`. En desarrollo, los valores `AUTH0_*` van en `infra/.env` y los `VITE_AUTH0_*` en `frontend/.env.local`, ambos ignorados por git. Ninguno es secreto: el login de una SPA usa PKCE, sin *client secret*.
