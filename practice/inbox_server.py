"""Tiny local HTTP server the Studio bot talks to (Studio cannot write files).

    python -I practice/inbox_server.py <inbox folder> <queue.json> <studio folder>

GET /file/<name> serves studio/<name>, GET /queue serves the queue, POST /<anything> saves the body
as a JSON file in the inbox. It listens on 127.0.0.1:8765 only.
"""
import http.server, sys, pathlib, time
INBOX = pathlib.Path(sys.argv[1]); QUEUE = pathlib.Path(sys.argv[2])
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = QUEUE.read_bytes() if self.path == "/queue" else (pathlib.Path(sys.argv[3]).joinpath(self.path.split("/file/",1)[1]).read_bytes() if self.path.startswith("/file/") else b"pong")
        self.send_response(200); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); data = self.rfile.read(n)
        name = self.path.strip("/").replace("/", "_") or "post"
        (INBOX / f"{time.time():.3f}_{name}.json").write_bytes(data)
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(("127.0.0.1", 8765), H).serve_forever()
