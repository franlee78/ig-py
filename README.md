# Instagram Integration Service

Servicio backend en Python 3.11 + FastAPI que replica la integración de WhatsApp del repositorio `Seminario-Api-Whatsapp`, apuntando a Instagram como en `unir-ig-api`. Expone webhooks compatibles con Meta, endpoints para envío de mensajes y persistencia en PostgreSQL mediante SQLAlchemy y Alembic.

## Características

- ✅ Webhook `GET /webhooks/instagram` para verificación con `hub.verify_token` de Meta.
- ✅ Webhook `POST /webhooks/instagram` que normaliza mensajes entrantes, aplica idempotencia y guarda mensajes/threads en base de datos.
- ✅ Endpoint `POST /v1/ig/send` para enviar mensajes outbound vía Graph API con reintentos exponenciales.
- ✅ Modelado de entidades `Account`, `Thread` y `Message` equivalente al proyecto Java (`unir-ig-api`).
- ✅ Logging a consola y archivos diarios en `logs/` con niveles INFO/DEBUG.
- ✅ Alembic para gestionar migraciones y creación de esquemas en PostgreSQL.
- ✅ Tests básicos (webhook, normalización, cliente HTTP mockeado).

## Requisitos

- Python 3.11+
- PostgreSQL 15+ (usa tipos JSONB y enums)
- Dependencias (`pip install -r` generado desde `pyproject.toml` o `pip install .`)
- `alembic` y `uvicorn` provistos vía `pyproject.toml`
- `ngrok` u otra herramienta para exponer webhooks durante desarrollo

## Configuración

1. Clona el repositorio y crea un entorno virtual.
2. Instala dependencias:
   ```bash
   pip install -e .[dev]
   ```
3. Copia `.env.example` a `.env` y completa las variables:
   ```env
   # Database
   DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/inbox
   DATABASE_ECHO=false

   # Instagram
   INSTAGRAM_VERIFY_TOKEN=demo_token
   INSTAGRAM_GRAPH_VERSION=v21.0
   INSTAGRAM_PAGE_ACCESS_TOKEN=<access_token>
   INSTAGRAM_IG_USER_ID=<ig_user_id>
   INSTAGRAM_GRAPH_BASE_URL=https://graph.facebook.com

   # API
   API_HOST=0.0.0.0
   API_PORT=8000

   # Logging
   LOG_LEVEL=INFO
   LOG_DIR=logs
   ```
4. Si migras desde el servicio Java, puedes reutilizar las credenciales de la cuenta (`Account.credentials_encrypted` con `{"access_token": "<token>"}`) y los IDs externos.

## Migraciones de Base de Datos

Ejecuta Alembic antes de iniciar el servicio:
```bash
alembic upgrade head
```

Para generar nuevas revisiones (cuando cambies modelos ORM):
```bash
alembic revision --autogenerate -m "descripcion"
```

## Ejecución

Modo desarrollo con recarga automática:
```bash
./scripts/run_dev.sh
```

Distribución/producción (sin `--reload`):
```bash
./scripts/run_worker.sh
```

El servicio quedará disponible en `http://localhost:8000` (ajusta host/puerto según `.env`).

### Webhooks

1. Expón el servicio con `ngrok`:
   ```bash
   ngrok http 8000
   ```
2. Configura en Meta Developer:
   - Callback URL: `https://<ngrok>.ngrok.io/webhooks/instagram`
   - Verify Token: el mismo de `INSTAGRAM_VERIFY_TOKEN`
   - Suscribe eventos `messages`.

### Ejemplos de Endpoints

- **Verificación webhook**
  ```bash
  curl "http://localhost:8000/webhooks/instagram?hub.mode=subscribe&hub.verify_token=demo_token&hub.challenge=123"
  ```

- **Simular webhook entrante**
  ```bash
  curl -X POST http://localhost:8000/webhooks/instagram \
       -H "Content-Type: application/json" \
       -d '{
         "object": "instagram",
         "entry": [{
           "id": "1784",
           "messaging": [{
             "sender": {"id": "user123"},
             "recipient": {"id": "17840000000000000"},
             "timestamp": 1714900000000,
             "message": {"mid": "mid.123", "text": "Hola!"}
           }]
         }]
       }'
  ```

- **Enviar mensaje**
  ```bash
  curl -X POST http://localhost:8000/v1/ig/send \
       -H "Content-Type: application/json" \
       -d '{
         "account_id": "00000000-0000-0000-0000-000000000001",
         "to_id": "user123",
         "text": "Hola desde FastAPI"
       }'
  ```

## Tests

Ejecuta la suite (usa httpx mockeado, no requiere PostgreSQL activo):
```bash
pytest
```

## Notas de Arquitectura

- **Configuración**: `src/config.py` usa `pydantic-settings` para leer `.env`.
- **Logging**: `src/logger.py` replica consola+archivo como en la versión WhatsApp.
- **ORM**: `src/db.py` define modelos `Account`, `Thread`, `Message` con enums y campos JSONB.
- **Repositorios**: `src/repositories.py` encapsula consultas usadas en la versión Java (`find_by_account_id_and_external_thread_id`, idempotencia por `external_message_id`, etc.).
- **Cliente HTTP**: `src/instagram_client.py` usa `httpx` y `tenacity` para reintentos y manejo de errores.
- **FastAPI**: `src/instagram_service.py` implementa endpoints, normalización y persistencia.
- **Scripts**: `scripts/run_dev.sh` y `scripts/run_worker.sh` automatizan migraciones + arranque.

## Seguridad

- No almacenes tokens en texto plano fuera de entornos seguros; `credentials_encrypted` está pensado para datos cifrados (usa AES u otro mecanismo antes de producción).
- Verifica el origen de los webhooks y usa HTTPS público (ngrok, Cloudflare Tunnel, etc.).

## Siguientes Pasos

- Integrar con API Gateway/BFF si planeas mantener arquitectura del monorepo original.
- Añadir autenticación / rate limiting en FastAPI según necesidades.
- Extender tests con base de datos real (fixtures con PostgreSQL o testcontainers) y casos de adjuntos multimedia.
