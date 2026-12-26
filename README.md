# HyperMic

HyperMic es una aplicación de escritorio en Python para explorar una biblioteca musical almacenada localmente, consultar playlists y analizar metadatos con modelos de IA locales.

## Estado actual

- Biblioteca SQLite con canciones y playlists.
- Sincronización de biblioteca y playlists de Spotify.
- Interfaz de escritorio con PySide6.
- Análisis musical con `MusicAnalyzer` y Ollama.
- Integración preparada para LM Studio.
- Arquitectura backend modular basada en servicios y repositorios.

HyperMic no descarga canciones ni modifica el esquema SQLite.

## Requisitos

- Python 3.11 o superior.
- Git.
- PySide6.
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

## Pruebas

```bash
python -m pytest -q
```

## Estructura

```text
main.py                 Composición de aplicación y servicios
desktop/                Interfaz PySide6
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
