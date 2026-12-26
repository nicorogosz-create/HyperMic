# HyperMic

HyperMic es una aplicación de escritorio en Python para explorar una biblioteca musical almacenada localmente, consultar playlists y analizar metadatos con modelos de IA locales.

## Estado actual

- Biblioteca SQLite con canciones y playlists.
- Sincronización de biblioteca y playlists de Spotify.
- Interfaz de escritorio con PySide6.
- Análisis musical con `MusicAnalyzer` y Ollama.
- Integración preparada para LM Studio.
- Arquitectura backend modular basada en servicios y repositorios.
- Explorador de biblioteca local y reproductor PySide6 multimedia.
- Vinculación manual entre canciones de playlists y archivos locales autorizados.

HyperMic no descarga canciones ni modifica el esquema SQLite.

## Requisitos

- Python 3.11 o superior.
- Git.
- PySide6.
- Mutagen para lectura y escritura de metadatos locales.
- yt-dlp para descargar únicamente contenido autorizado expresamente por el usuario.
- Cuenta de Spotify y una aplicación registrada para OAuth PKCE.
- Ollama local opcional para análisis con IA.

## Instalación

```bash
cd ~/Escritorio/arduino/shool/HyperMic
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configuración de Spotify

Crea el archivo `.env` a partir del ejemplo:

```bash
cp .env.example .env
```

Define `SPOTIFY_CLIENT_ID` con el identificador de la aplicación creada en el panel de Spotify. Configura `SPOTIFY_REDIRECT_URI` como `http://127.0.0.1:8888/callback` y registra exactamente esa URI como redirect permitido en la aplicación de Spotify.

El archivo `.env` nunca debe subirse al repositorio.

## Ollama

Instala y inicia Ollama localmente. El proveedor predeterminado utiliza:

- Servidor: `http://127.0.0.1:11434`
- Modelo: `qwen2.5:3b-instruct-q4_K_M`

El modelo puede cambiar desde la pantalla de Configuración de HyperMic.

## Ejecutar la aplicación

```bash
source .venv/bin/activate
python main.py
```

La aplicación carga primero los datos locales. La sincronización con Spotify se inicia desde el botón de la Biblioteca y requiere autenticación en el navegador.

## Biblioteca local y reproducción

Desde Biblioteca se pueden importar carpetas o archivos musicales locales. Los metadatos y rutas se conservan en `~/.config/HyperMic/local_library.json`; no se crean pistas locales duplicadas en SQLite.

Dentro de una carpeta de playlist:

- `Vincular música` permite seleccionar manualmente un archivo local para una canción Spotify.
- `Reproducir` pone en cola los archivos vinculados o disponibles.
- La barra inferior permite reproducir, pausar, avanzar, retroceder, buscar en la pista y cambiar volumen.

Si un archivo se mueve o elimina, deja de estar disponible y su vínculo se limpia al refrescar la biblioteca. HyperMic conserva la ubicación original del archivo y no copia ni descarga contenido.

La reproducción de archivos locales no utiliza metadatos de Spotify con Ollama o LM Studio.

## Descarga autorizada de audio

El flujo `Spotify → búsqueda → yt-dlp → etiquetado → vínculo local` está disponible desde una playlist mediante **Descargar audio**. Antes de iniciar, la aplicación pide confirmación y muestra el directorio, cantidad y progreso.

La descarga usa únicamente una fuente seleccionada por el usuario desde el resultado de búsqueda, no se ejecuta automáticamente y no sobrescribe archivos existentes. La configuración permite cambiar directorio, formato y cantidad de resultados.

YouTube no se usa para descargar contenido protegido sin autorización. El usuario debe descargar solo archivos que tenga permiso de reproducir o distribuir según sus licencias.

## Pruebas

```bash
python -m pytest -q
```

## Estructura

```text
main.py                 Composición de aplicación y servicios
desktop/                Interfaz PySide6 y reproductor multimedia
core/local_library.py   Biblioteca local, metadatos, rutas y vínculos
core/models/            Modelos de canciones y playlists
core/services/          Servicios de biblioteca y playlists
core/orchestrator.py    Coordinación de sincronización
database/               Repositorios y conexión SQLite
spotify/                OAuth, cliente y adaptador de Spotify
ai/                     Contratos, proveedores y agentes de IA
tests/                  Pruebas del backend y la integración
data/                   SQLite local; excluido de Git
backups/                Copias locales; excluidas de Git
```

## Datos locales

Las bases SQLite, archivos de respaldo, entornos virtuales, credenciales y cachés quedan excluidos por `.gitignore`. No se deben publicar manualmente mediante `git add -f`.
