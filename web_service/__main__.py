import os
from functools import partial
from http.server import ThreadingHTTPServer

from web_service.bootstrap import build_scenario_factory
from web_service.request_handler import RequestHandler


if __name__ == "__main__":
    handler = partial(RequestHandler, factory=build_scenario_factory())
    port = int(os.getenv("API_PORT", "8000"))
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        print(f"WebService http://127.0.0.1:{port}", flush=True)
        server.serve_forever()
