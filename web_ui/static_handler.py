import os
from http.server import BaseHTTPRequestHandler
from pathlib import Path


root = Path(__file__).parent
api_port = int(os.getenv("API_PORT", "8000"))
assets = {
    "/": ("index.html", "text/html"),
    "/profile": ("index.html", "text/html"),
    "/index.html": ("index.html", "text/html"),
    "/styles.css": ("styles.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}


class StaticHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.partition("?")[0]
        if path not in assets:
            return self.send_error(404)
        filename, media_type = assets[path]
        try:
            body = (root / filename).read_bytes()
        except FileNotFoundError:
            return self.send_error(404)
        if filename == "index.html":
            body = body.replace(b"http://127.0.0.1:8000", f"http://127.0.0.1:{api_port}".encode())
        self.send_response(200)
        self.send_header("Content-Type", media_type + "; charset=utf-8")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
