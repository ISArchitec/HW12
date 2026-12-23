import os
from http.server import ThreadingHTTPServer

from web_ui.static_handler import StaticHandler


if __name__ == "__main__":
    port = int(os.getenv("UI_PORT", "8080"))
    with ThreadingHTTPServer(("127.0.0.1", port), StaticHandler) as server:
        print(f"WebUI http://127.0.0.1:{port}", flush=True)
        server.serve_forever()
