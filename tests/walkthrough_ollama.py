"""Loopback stand-in for the lab's all-minilm requests. No model download or chat."""

import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread


def _vector(text):
    # Related words share a coordinate. This exercises the real ranking and
    # persisted index without making a claim about a trained model's accuracy.
    topics = (("freezing", "blankets"), ("xr-7",), ("fuel", "rfmg"))
    words = text.casefold()
    row = [0] * 384
    for index, terms in enumerate(topics):
        if any(term in words for term in terms):
            row[index] = 1
            return row
    row[len(topics)] = 1
    return row


class _Ollama(BaseHTTPRequestHandler):
    def _reply(self, data):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def do_GET(self):
        if self.path != "/api/tags":
            return self.send_error(404)
        self._reply({"models": [{"name": "all-minilm:latest", "digest": "walkthrough"}]})

    def do_POST(self):
        if self.path != "/api/embed":
            return self.send_error(404)
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if payload.get("model") != "all-minilm" or payload.get("truncate") is not False:
            return self.send_error(400)
        self._reply({"embeddings": [_vector(text) for text in payload["input"]]})


@contextmanager
def embedding_server():
    with ThreadingHTTPServer(("127.0.0.1", 0), _Ollama) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()
