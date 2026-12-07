# API de vacaciones en la nube — para los nodos HTTP Request de n8n

Preparado el sábado 5 de diciembre de 2026 por la noche. Esto es lo que
faltaba para el cambio que pidió Everardo a las 18:50: los nodos de
Postgres se van y entran nodos **HTTP Request** que le peguen a esta API.

## Qué hace

Es un Flask igual al de soporte técnico (mismo estilo, `app.py` +
`requirements.txt` + `Procfile` + `render.yaml`), pero contra la tabla
`dias_libres` de Neon — la misma base `neondb` del proyecto
solicitudes-soporte-tecnico, donde ya vive tu fila (id 1,
aledron2389@gmail.com, 4 vacaciones, 5 enfermedad tras la prueba del 5/12).

| Nodo de Postgres que reemplaza | Endpoint nuevo |
| --- | --- |
| Obtener días libres (SELECT) | `GET /api/dias-libres?email=...` |
| Restar días de vacaciones (UPDATE) | `PUT /api/dias-libres/<id>/restar` con cuerpo `{"dias": N}` |

Dos decisiones a propósito:

1. **El GET devuelve la fila plana** (`id, email, vacation_days,
   sick_days` directo en el JSON, sin anidar). Así el `$json` del nodo
   HTTP Request tiene `vacation_days` en el mismo lugar que lo tenía el
   nodo de Postgres, y **el IF "¿Tienes suficientes?" no cambia**.
2. **La resta se hace en el servidor** (`vacation_days - dias` en SQL).
   Así n8n ya no depende de la expresión con `.item` / `.first()` que
   el 5 de diciembre dio `NaN` y obligó a ejecutar el nodo a mano. Si
   no hay suficientes días, la API devuelve 400 y **no descuenta nada**.

## Pasos para subirla (Render, plan gratis)

Ojo: la instrucción de "NO subir a Render" del 11 de noviembre era
para el backend de **soporte técnico** (el docente lo quería local).
Para vacaciones el proyecto sí debe quedar en una API en la nube, pero
**confirma con el maestro si Render le parece bien**; si prefiere otro
host, este mismo código corre en cualquiera con `DATABASE_URL` y
gunicorn.

**Ojo con la tarjeta (experiencia real del 11 de noviembre):** cuando
se intentó desplegar el backend de soporte en Render, al darle a
desplegar pidió agregar una tarjeta para verificar la identidad
(autorización temporal de $1 USD que no se cobra, plan seguiría
gratis) y no se agregó ninguna, así que no se creó ningún servicio.
Las guías actuales de Render dicen que el plan gratis no pide
tarjeta, pero en tu cuenta sí te la pidió esa vez, así que no des
por hecho que ahora no la pida: **prueba el despliegue hoy domingo,
no el lunes en la mañana**, para que si te la vuelve a pedir tengas
tiempo de decidir. Si no quieres agregar tarjeta, el plan B es
Railway (abajo) o mostrar el lunes el flujo original de Postgres,
que ya está verificado.

**Plan B — Railway (sin tarjeta para empezar):** el mismo código
sirve sin cambios (`Procfile` con `gunicorn app:app`, `app.py` ya
lee el puerto de la variable `PORT`, `requirements.txt` ya trae
gunicorn). Pasos: en railway.app crea un proyecto nuevo desde el
repo de GitHub con esta carpeta, en Variables agrega `DATABASE_URL`
con el mismo valor de Neon que usa n8n (nunca en el código), genera
el dominio público del servicio y prueba `/health`. Verificado
2026-12-06 en la propia página de precios de Railway
(railway.com/pricing, FAQ): la prueba de 30 días trae un crédito
único de $5 **sin tarjeta**, y el plan Free tampoco pide tarjeta —
eso es lo que importa para la demo del lunes. Ojo: las fuentes no
coinciden en cuánto crédito mensual trae el Free después de la
prueba (la página de Railway dice $5 al mes; guías de nov. 2026
dicen $1), así que tómalo solo como plan B para la demo, no como
host definitivo, y verifica el saldo en el panel antes de usarlo.

1. Sube esta carpeta `api-vacaciones` a un repo en GitHub (nuevo, o el
   mismo repo del proyecto si el maestro lo permite).
2. En Render: New → Web Service → conecta el repo. Render detecta el
   `render.yaml` (plan free, región Oregon, `gunicorn app:app`).
3. En Environment del servicio, agrega `DATABASE_URL` con el valor que
   entrega Neon — **la misma que ya usan los nodos de Postgres de n8n**.
   Nunca se escribe en el código ni se pasa por chat.
4. Deploy. Cuando esté en verde, abre en el navegador:
   `https://TU-SERVICIO.onrender.com/health`
   Debe decir `{"ok": true, "status": "ok", ...}`.
5. Prueba los endpoints (cambia TU-SERVICIO por tu URL real):
   ```
   curl "https://TU-SERVICIO.onrender.com/api/dias-libres?email=aledron2389@gmail.com"
   curl -X PUT "https://TU-SERVICIO.onrender.com/api/dias-libres/1/restar" -H "Content-Type: application/json" -d "{\"dias\": 1}"
   ```
   El PUT de prueba restaría 1 día de verdad (4 → 3). Mejor probarlo
   con el flujo completo y luego resetear Neon a 7 (ver abajo).

Nota: el plan gratis de Render se duerme sin uso y el primer llamado
tarda. Si n8n marca timeout en ese primer llamado, en el nodo HTTP
Request sube el Timeout en Options y vuelve a intentar; no es un error
de la API.

## Configuración de los nodos HTTP Request en n8n

Haz el cambio en una **copia** del flujo (⋯ → Duplicate). El original
con Postgres no se toca hasta que la copia funcione. **Ponles a los
nodos HTTP exactamente los mismos nombres** que tenían los de Postgres,
para no tocar las expresiones del IF ni del Gmail.

### 1. Nodo "Obtener días libres" (HTTP Request, reemplaza al SELECT)

- Method: **GET**
- URL (en modo expresión, con fx):
  ```
  =https://TU-SERVICIO.onrender.com/api/dias-libres?email={{ $('variables').item.json.email }}
  ```
- Response: JSON (default). Sin credencial, sin headers extra.
- El IF "¿Tienes suficientes?" queda igual que hoy, porque el `$json`
  trae `vacation_days` igual que antes.

### 2. Nodo "Restar días de vacaciones" (HTTP Request, reemplaza al UPDATE)

- Method: **PUT**
- URL (modo expresión):
  ```
  =https://TU-SERVICIO.onrender.com/api/dias-libres/{{ $('Obtener días libres').item.json.id }}/restar
  ```
- Send Body: prendido. Content-Type: `application/json`. Body (JSON):
  ```json
  {
    "dias": {{ $('variables').item.json.daysRequested }}
  }
  ```
- La respuesta es la fila actualizada (`vacation_days` ya restado).
  El Gmail de aprobado no cambia: sigue usando `{{ $('variables') }}`.

## Antes de la prueba con la copia (lunes 7)

1. **Respaldo primero:** Ctrl+S en el flujo que sí funciona, duplícalo
   y expórtalo (⋯ → Download, .json). Pendiente desde el 20 de noviembre.
2. Resetea Neon a 7 días: `UPDATE dias_libres SET vacation_days = 7 WHERE id = 1;`
3. Prueba completa de aprobación con fechas distintas a las del 5/12
   para no duplicar el evento: inicio **14/12/2026**, retorno
   **16/12/2026** (3 días). Correo del formulario:
   aledron2389@gmail.com (no hmail.com).
4. Verifica los 3 resultados: evento 14–16 en "Tiempo libre de
   empleados", Neon 7 → 4, correo de aprobado en Gmail.
5. Si la copia con HTTP Request no jala, el lunes muestras el flujo
   original de Postgres, que ya está verificado.

## Lo que esto NO resuelve (pendiente de confirmar)

- **El formulario de RH sigue en localhost:5678.** Cambiar los nodos
  no lo hace público: el link de Discord que abre el maestro solo abre
  en tu PC. Para que el maestro lo abra desde donde esté, el n8n
  también debe estar en la nube. Pregunta al maestro si solo pidió la
  API en la nube o también el n8n.
- **Token de Gmail:** caduca alrededor del 8 de diciembre. Antes del
  lunes: publica la app OAuth en Google Cloud (falta el correo de
  contacto del desarrollador, aledron2389@gmail.com) y reconecta Gmail
  en n8n. Ver `preparacion-lunes-vacaciones-parte-iii.md`, sección 4.
