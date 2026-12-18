"""Sirve el prototipo y reenvía la API local sin exponer el token al navegador."""

from http.client import HTTPConnection
from http.client import HTTPException
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os


HOST = "127.0.0.1"
PORT = 8765
FRONTEND = Path(__file__).resolve().parents[1] / "prototipo"


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FRONTEND), **kwargs)

    def do_GET(self):
        if self.path.startswith("/api/"):
            self.forward()
        else:
            super().do_GET()

    def do_POST(self):
        self.forward()

    def do_PUT(self):
        self.forward()

    def do_DELETE(self):
        self.forward()

    def forward(self):
        path = self.path
        if not (path == "/api/v1" or path.startswith("/api/v1/")):
            self.send_error(404)
            return
        origin = self.headers.get("Origin")
        if origin and origin not in {f"http://{HOST}:{PORT}", f"http://localhost:{PORT}"}:
            self.send_error(403, "Origen no permitido")
            return
        token = os.environ.get("WIFIAUDIT_API_TOKEN", "")
        if len(token) < 32:
            self.send_error(503, "Configura WIFIAUDIT_API_TOKEN en este proceso")
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(400, "Longitud de solicitud inválida")
            return
        if size < 0:
            self.send_error(400, "Longitud de solicitud inválida")
            return
        if size > 65536:
            self.send_error(413)
            return
        content_type = "application/json"
        if self.command == "POST" and path.split("?", 1)[0] == "/api/v1/dictionaries":
            content_type = self.headers.get("Content-Type", "")
            if content_type.split(";", 1)[0].lower() != "text/plain":
                self.send_error(415, "El diccionario debe ser texto UTF-8")
                return
        body = self.rfile.read(size) if size else None
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": content_type,
        }
        chief_credential = self.headers.get("X-WiFiAudit-Chief-Token")
        if chief_credential:
            headers["X-WiFiAudit-Chief-Token"] = chief_credential
        connection = HTTPConnection(HOST, 8000, timeout=10)
        try:
            connection.request(self.command, path, body=body, headers=headers)
            response = connection.getresponse()
            data = response.read()
            self.send_response(response.status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
        except (OSError, HTTPException):
            data = json.dumps({"error": {
                "code": "service_unavailable", "message": "El backend local no está disponible."
            }}).encode("utf-8")
            self.send_response(503)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        finally:
            connection.close()


if __name__ == "__main__":
    print(f"Interfaz local: http://{HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
