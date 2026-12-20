"""Open your MLflow Devlab in a browser (used by `mlflow_devlab.sh ui`).

The Devlab's managed address only accepts the token as an `Authorization: Bearer` header, which a
browser cannot send. This proxy listens on 127.0.0.1 only and adds the header to every request.
The token is read from your env file and never printed. Standard library only.

    python3 ui_proxy.py <MLflow address> [port]      then open http://127.0.0.1:<port>
"""

import http.client
import http.server
import os
import sys
import urllib.parse
from pathlib import Path

UP = urllib.parse.urlsplit(sys.argv[1])
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 5056
ENV = Path(os.environ.get("MLFLOW_ENV_FILE", Path.home() / ".config/media-course/mlflow.env"))
TOKEN = next(
    (
        line.split("=", 1)[1].strip()
        for line in (ENV.read_text().splitlines() if ENV.exists() else [])
        if line.startswith("MLFLOW_TRACKING_TOKEN=")
    ),
    None,
)
if not TOKEN:
    sys.exit(f"No MLFLOW_TRACKING_TOKEN in {ENV}: run `mlflow_devlab.sh secret` first.")
SKIP = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade", "host"}
SKIP_IN = SKIP | {"authorization", "origin", "referer"}


class Proxy(http.server.BaseHTTPRequestHandler):
    def _forward(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)) or None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in SKIP_IN}
        headers["Authorization"] = f"Bearer {TOKEN}"
        conn = http.client.HTTPSConnection(UP.hostname, UP.port or 443, timeout=60)
        conn.request(self.command, self.path, body=body, headers=headers)
        resp = conn.getresponse()
        data = resp.read()
        self.send_response(resp.status)
        for k, v in resp.getheaders():
            if k.lower() not in SKIP | {"content-length"}:
                self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _forward

    def log_message(self, *args: object) -> None:
        pass


if __name__ == "__main__":
    print(f"MLflow UI: http://127.0.0.1:{PORT}   (Ctrl+C to stop)", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Proxy).serve_forever()
