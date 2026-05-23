# App Flutter + API FastAPI con DeepFace y SQL Server

Este proyecto tiene dos partes:

- `face_video_app`: app Flutter para seleccionar fotos de referencia y un video.
- `api`: backend FastAPI que guarda fotos, genera embeddings con DeepFace, usa SQL Server y compara rostros.

Para la demo se usa un usuario fijo:

```text
admin
```

Eso permite que un telefono suba fotos y otro telefono compare videos o frames contra esas fotos.

## Base de Datos

La base local configurada es:

```text
SQL Server: KEVINPC\SQLUMG
Base: FaceVideoDB
```

El script de tablas esta en:

```text
api/schema.sql
```

La autenticacion de la web usa la tabla:

```text
dbo.app_users
```

Usuario demo insertado:

```text
admin / admin123
```

Para agregar la tabla a una base existente sin borrar datos:

```powershell
sqlcmd -S "KEVINPC\SQLUMG" -U sa -P "tu_password" -C -i .\api\migrations\001_app_users.sql
```

Para recrear la base:

```powershell
sqlcmd -S "KEVINPC\SQLUMG" -U sa -P "tu_password" -C -i .\api\schema.sql
```

## Ejecutar el API

```powershell
cd api
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SQLSERVER_PASSWORD='tu_password'
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Usa Python 3.12 para este API. Python 3.14 puede fallar instalando NumPy/TensorFlow porque todavia no siempre hay wheels compatibles.

Prueba rápida:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

## Web de Analisis

Con el API encendido, abre:

```text
http://127.0.0.1:8000/login
```

Credenciales de demo:

```text
usuario: admin
contrasena: admin123
```

La web usa dos pantallas separadas:

- `/login`: inicio de sesion.
- `/register`: registro de usuario.
- `/main`: pagina principal con tabs de dashboard y cargas.
- `/validator`: alias del validador, redirigido internamente a la pagina principal.

Al iniciar sesion correctamente se redirige automaticamente a `/main`.

La pestaña `Cargas` permite:

- Registrar fotos de referencia con nombre completo e ID de persona.
- Subir video para comparar contra las personas registradas.

## Ejecutar Flutter

```powershell
$env:APPDATA='F:\UMG\ia\proyecto final\.flutter_home\AppData\Roaming'
$env:LOCALAPPDATA='F:\UMG\ia\proyecto final\.flutter_home\AppData\Local'
.\app\flutter\bin\flutter.bat pub get .\face_video_app
cd face_video_app
..\app\flutter\bin\flutter.bat run
```

Si pruebas desde Android emulator, cambia la URL del API en la app a:

```text
http://10.0.2.2:8000
```

En Windows desktop o navegador local puedes usar:

```text
http://127.0.0.1:8000
```

## Flujo

1. Telefono A: en la pestaña `Fotos`, escribe el nombre de la persona, elige imagenes y presiona `Subir`.
2. El API guarda las fotos en disco local y guarda los embeddings en SQL Server.
3. Telefono B: en la pestaña `Video`, elige un video y presiona `Comparar`.
4. El API revisa 1 frame de cada 15 por defecto y devuelve las coincidencias con nombres de personas.

Puedes ajustar `frame_interval` en `lib/main.dart` si quieres revisar más o menos frames.

Tambien existe el endpoint `POST /compare-frames` para una segunda etapa donde Flutter extraiga frames en el telefono y envie solo imagenes pequeñas al API.
