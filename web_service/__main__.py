import os
from http.server import ThreadingHTTPServer

from web_service.bootstrap import build_request_handler


if __name__ == "__main__":
    handler = build_request_handler()
    port = int(os.getenv("API_PORT", "8000"))
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        print(f"WebService http://127.0.0.1:{port}", flush=True)
        server.serve_forever()
