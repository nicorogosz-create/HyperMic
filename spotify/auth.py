
import os
import secrets
import hashlib
import base64
import time
import threading
import webbrowser

import requests

from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlencode, urlparse, parse_qs
from dotenv import load_dotenv


load_dotenv()

CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
REDIRECT_URI = os.getenv(
    "SPOTIFY_REDIRECT_URI",
    "http://127.0.0.1:8888/callback"
)

AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"

SCOPES = [
    "user-library-read",
    "playlist-read-private",
    "playlist-read-collaborative"
]


def generate_code_verifier():
    """Genera el secreto aleatorio utilizado por PKCE."""
    return secrets.token_urlsafe(64)


def generate_code_challenge(verifier):
    """Calcula el challenge SHA-256 en formato Base64 URL-safe."""
    digest = hashlib.sha256(verifier.encode("ascii")).digest()

    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def build_authorization_url(verifier, state):
    """Construye la URL que abrirá el navegador."""

    challenge = generate_code_challenge(verifier)

    params = {
        "client_id": CLIENT_ID,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "scope": " ".join(SCOPES),
        "code_challenge_method": "S256",
        "code_challenge": challenge,
        "state": state
    }

    return AUTH_URL + "?" + urlencode(params)


class CallbackHandler(BaseHTTPRequestHandler):

    callback_result = None
    callback_received = False

    def do_GET(self):
        parsed_url = urlparse(self.path)

        if parsed_url.path != "/callback":
            self.send_error(404)
            return

        params = parse_qs(parsed_url.query)

        CallbackHandler.callback_result = {
            "code": params.get("code", [None])[0],
            "state": params.get("state", [None])[0],
            "error": params.get("error", [None])[0]
        }

        CallbackHandler.callback_received = True

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()

        self.wfile.write(
            b"<h1>HyperMic</h1>"
            b"<p>Respuesta recibida. Ya podes cerrar esta ventana.</p>"
        )

    def log_message(self, format, *args):
        pass


def receive_callback():
    """Espera la respuesta de Spotify en el puerto local."""

    CallbackHandler.callback_result = None
    CallbackHandler.callback_received = False

    server = HTTPServer(("127.0.0.1", 8888), CallbackHandler)
    server.timeout = 1

    deadline = time.monotonic() + 180

    try:
        while (
            not CallbackHandler.callback_received
            and time.monotonic() < deadline
        ):
            server.handle_request()

        if not CallbackHandler.callback_received:
            raise TimeoutError("Tiempo de espera de autenticación agotado.")

        return CallbackHandler.callback_result

    finally:
        server.server_close()


def exchange_code_for_token(code, verifier):
    """Intercambia el código de autorización por un access token."""

    data = {
        "client_id": CLIENT_ID,
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": REDIRECT_URI,
        "code_verifier": verifier
    }

    response = requests.post(
        TOKEN_URL,
        data=data,
        timeout=20
    )

    response.raise_for_status()

    return response.json()


def authenticate():
    """Ejecuta el proceso completo de OAuth PKCE."""

    if not CLIENT_ID:
        raise ValueError("Falta SPOTIFY_CLIENT_ID en el archivo .env")

    verifier = generate_code_verifier()
    state = secrets.token_urlsafe(16)

    authorization_url = build_authorization_url(verifier, state)

    print("[AUTH] Esperando autorización de Spotify...")

    # Inicia el servidor local antes de abrir el navegador.
    server_thread = threading.Thread(
        target=receive_callback,
        daemon=True
    )

    server_thread.start()

    time.sleep(0.5)

    print("[AUTH] Abriendo navegador...")

    webbrowser.open(authorization_url)

    # Espera el resultado del servidor local.
    server_thread.join(timeout=185)

    if server_thread.is_alive():
        raise TimeoutError("No se recibió la respuesta de Spotify.")

    result = CallbackHandler.callback_result

    if not result:
        raise RuntimeError("No se recibió el callback de Spotify.")

    if result["error"]:
        raise RuntimeError(
            f"Spotify rechazó la autorización: {result['error']}"
        )

    if result["state"] != state:
        raise RuntimeError("El parámetro state no coincide.")

    if not result["code"]:
        raise RuntimeError("No se recibió el código de autorización.")

    print("[AUTH] Código recibido correctamente.")

    token_data = exchange_code_for_token(
        result["code"],
        verifier
    )

    print("[AUTH] Token obtenido correctamente.")

    return token_data
