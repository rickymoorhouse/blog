"""Serve a local preview with enough pending connections for browser tests."""
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


class PreviewServer(ThreadingHTTPServer):
    request_queue_size = 128


if __name__ == '__main__':
    port, directory = sys.argv[1:]
    handler = partial(SimpleHTTPRequestHandler, directory=directory)
    with PreviewServer(('127.0.0.1', int(port)), handler) as server:
        print(f'Preview at http://localhost:{port}/', flush=True)
        server.serve_forever()
