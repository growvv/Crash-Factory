from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json, time
class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"[{time.strftime('%H:%M:%S')}] {self.path} " + (fmt % args), flush=True)
    def do_GET(self):
        if self.path.startswith('/inner/version'):
            body={'code':200,'data':{'version':'mock'}}
        elif self.path.startswith('/login/status'):
            body={'data': {'account': {}, 'profile': None}, 'code': 200}
        elif self.path.startswith('/likelist'):
            body={'code':200,'ids':[]}
        else:
            body={'code':200,'data':{},'result':{}}
        data=json.dumps(body).encode()
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)
ThreadingHTTPServer(('0.0.0.0', 18140), Handler).serve_forever()
