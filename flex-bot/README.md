# Amazon Flex Account Management CRM Telegram Bot

Este es un bot de Telegram completo y robusto escrito en Python (utilizando `python-telegram-bot` v20+ en modo asíncrono) conectado a una base de datos MySQL. Su propósito es actuar como un CRM interno de gestión para controlar el flujo de creación, verificación y seguimiento de cuentas de Amazon Flex.

**Nota:** Este es un proyecto interno de gestión y seguimiento. No realiza ninguna automatización ni interactúa directamente con los servidores o la aplicación de Amazon Flex.

---

## 🚀 Características principales

1. **Autenticación mediante PIN:** Inicio de sesión seguro con un código de 4 dígitos (con un máximo de 3 intentos fallidos para mitigar ataques).
2. **Cierre de sesión por inactividad:** Sesiones temporales en memoria que expiran tras 10 minutos (600 segundos) de inactividad, notificando al usuario y revocando el acceso.
3. **Control de acceso basado en roles (RBAC):**
   - **Empleado:** Puede crear nuevas cuentas y consultar el estado de las mismas.
   - **Administrador:** Además de lo anterior, puede actualizar el estado de forma manual, gestionar usuarios (crear/desactivar accesos) y ver reportes estadísticos por estado.
4. **Cifrado de datos sensible:** Las contraseñas de las cuentas se almacenan totalmente cifradas con **Fernet (AES de 128 bits)** utilizando una clave secreta (`FERNET_KEY`).
5. **Validación de Archivos Real:** Las imágenes de ID y fotos de perfil de titular se validan mediante la verificación de sus bytes mágicos (`FF D8 FF`) en memoria para asegurar que se traten de archivos `.jpg` o `.jpeg` auténticos antes de ser aceptados.
6. **Alertas automáticas:** Notificaciones push inmediatas a todos los administradores activos cuando una cuenta pasa a estado `RECHAZADA` o `ESPERANDO_DATOS_PAGO`.
7. **Persistencia en disco:** Las fotos se almacenan en el sistema de archivos local (`FOTOS_PATH`), mientras que únicamente las rutas a los archivos se guardan en la base de datos.
8. **Diseño desacoplado:** Las transiciones de estado están totalmente desacopladas, lo que permite en el futuro integrar fácilmente lectores automáticos por IMAP sin alterar el esquema de la base de datos ni los flujos de Telegram.

---

## 🛠️ Requisitos e Instalación Local

### 1. Variables de entorno necesarias
Crea un archivo `.env` en la raíz basándote en `.env.example`:

```env
TELEGRAM_BOT_TOKEN=tu_telegram_bot_token
DATABASE_URL=mysql://usuario:contraseña@localhost:3306/flex_db
FERNET_KEY=tu_clave_fernet_secreta_en_base64
FOTOS_PATH=./data/fotos
SESSION_TIMEOUT_SECONDS=600
```

> **Generar una FERNET_KEY:** Puedes generarla de forma sencilla desde la consola de Python con:
> ```python
> from cryptography.fernet import Fernet
> print(Fernet.generate_key().decode())
> ```

### 2. Estructura del Proyecto
```text
flex-bot/
├── bot.py                  # Archivo principal de ejecución del bot
├── config.py               # Cargador y validador de configuración de entorno
├── db/
│   ├── connection.py       # Pool de conexiones asíncronas con aiomysql
│   └── schema.sql          # Script SQL para la base de datos
├── handlers/
│   ├── auth.py             # Autenticación, control de PIN y expiración
│   ├── menu.py             # Menú en línea dinámico por roles
│   ├── crear_cuenta.py     # ConversationHandler para registrar cuentas con validación real
│   ├── consultar_estado.py # Consulta paginada y reportes para admins
│   ├── actualizar_estado.py# Modificación manual de estados y alertas automáticas
│   └── gestion_usuarios.py # Gestión administrativa de empleados/admins
├── utils/
│   ├── crypto.py           # Funciones de cifrado Fernet para contraseñas
│   └── validators.py       # Validadores de correo y bytes mágicos JPG
└── requirements.txt        # Dependencias de Python
```

---

## ☁️ Pasos de Despliegue en Railway

Sigue estas instrucciones para desplegar la base de datos y el bot de manera persistente y profesional en **Railway**:

### Paso 1: Crear e inicializar la Base de Datos MySQL
1. Ve a tu panel de Railway y haz clic en **New** > **Database** > **Add MySQL**.
2. Una vez aprovisionado el servicio MySQL:
   - Ve a la pestaña **Variables** del servicio de MySQL y copia la `DATABASE_URL` provista por Railway (tiene el formato `mysql://root:xxxx@xxxx.railway.app:xxxx/railway`).
3. Conéctate a tu base de datos MySQL (puedes usar un cliente como DBeaver, TablePlus, o el CLI de MySQL) y ejecuta en su totalidad el contenido del archivo `db/schema.sql` para crear las tablas necesarias (`usuarios`, `cuentas`, `historial_estados`).

> **Inserción de usuario administrador inicial:**
> Para poder iniciar sesión en el bot por primera vez, añade un usuario administrador inicial directamente en la tabla `usuarios` ejecutando el siguiente comando SQL:
> ```sql
> INSERT INTO usuarios (nombre, codigo, rol, activo) VALUES ('Admin Inicial', '1234', 'admin', TRUE);
> ```
> *Ahora podrás iniciar el bot con el código `1234`.*

### Paso 2: Desplegar el Bot de Telegram
1. Haz clic en **New** > **GitHub** y selecciona tu repositorio donde subiste el proyecto `flex-bot`.
2. Dirígete a la pestaña **Variables** en el servicio de tu bot y añade las siguientes variables:
   - `TELEGRAM_BOT_TOKEN`: El token oficial de tu bot proporcionado por `@BotFather`.
   - `DATABASE_URL`: Pega la URL de conexión de la base de datos MySQL creada en el Paso 1 (Railway suele enlazarla automáticamente si usas la variable `${{MySQL.DATABASE_URL}}`).
   - `FERNET_KEY`: Tu clave Fernet generada anteriormente.
   - `FOTOS_PATH`: `/data/fotos` (ruta absoluta dentro de la instancia).
   - `SESSION_TIMEOUT_SECONDS`: `600`.

### Paso 3: Configurar el Volumen Persistente para las Fotos
Dado que las fotos cargadas se almacenan localmente en disco, Railway requiere un volumen persistente para no perder la información al reiniciar el bot o realizar nuevos despliegues:
1. En el panel del servicio del bot en Railway, ve a la pestaña **Settings**.
2. Desplázate hacia abajo hasta la sección **Volumes** y haz clic en **Add Volume**.
3. Configura los siguientes parámetros:
   - **Mount Path:** `/data` (o directamente `/data/fotos` para que coincida con `FOTOS_PATH`).
   - **Size:** Selecciona el tamaño deseado (por ejemplo, `2 GB` o `5 GB` es más que suficiente para miles de fotos JPG de ID).
4. Guarda los cambios. Railway volverá a desplegar el bot automáticamente y los archivos cargados ahora persistirán de manera permanente.

---

## 🧪 Ejecutar Pruebas Automatizadas
El proyecto incluye una completa suite de pruebas unitarias y de integración que cubren la validación, cifrado, base de datos y flujos conversacionales utilizando mocks:

```bash
# Instalar dependencias de desarrollo
pip install -r requirements.txt pytest pytest-asyncio

# Ejecutar todas las pruebas
pytest
```
