# Bot Telegram ANHSA (Render 24/7 — todos los archivos en raíz)

Consulta de stock, órdenes de compra y turnos de descarga para vendedores. Corre 24/7 en **Render** (Background Worker) sin depender de ninguna computadora local ni de subcarpetas.

## Deploy en Render (24/7)

1. Subí todos los archivos de esta carpeta a tu repositorio de GitHub (todos en raíz, sin subcarpetas).
2. En Render: **New + → Background Worker** y conectá el repo:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python main.py`
   - **Instance Type:** Starter (corre 24/7)
3. En **Environment → Add from .env**, pegá las variables (usando `VARIABLES_PARA_RENDER.env` con `GOOGLE_CREDENTIALS_JSON` en una sola línea, `SMTP_*` y `COMMENTS_EMAIL_TO`).
4. **Una sola instancia:** no corras el bot localmente al mismo tiempo que en Render.

## Comandos admin en Telegram

| Comando | Uso |
|---|---|
| `/estado` | Ver estado de DBI, FTP, Google Calendar y SMTP |
| `/test_mail [mail]` | Enviar correo de prueba para verificar SMTP |
| `/alertas` | Alertas de OC faltante |
| `/oc_emitida <id>` | Cerrar alerta |
| `/comentarios` | Comentarios pendientes |
| `/atendido <id>` | Marcar comentario atendido |
| `/actualizar` | Bajar DBI del FTP ahora |
