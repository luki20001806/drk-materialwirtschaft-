"""Test-Ersatz für die Supabase-Schnittstelle: reicht regal_sync und regal_login als Rolle anon an ein lokales Postgres weiter."""
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import psycopg2

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        c = psycopg2.connect(sys.argv[1])
        try:
            with c, c.cursor() as q:
                q.execute('set local role anon')
                if self.path.endswith('regal_login'): q.execute('select public.regal_login(%s,%s,%s)', (d['p_token'], d['p_uid'], d['p_pin']))
                else: q.execute('select public.regal_sync(%s,%s,%s,%s)', (d['p_token'], json.dumps(d['p_events']), json.dumps(d['p_status']) if d['p_status'] else None, d['p_rev']))
                code, r = 200, q.fetchone()[0]
        except psycopg2.Error as e: code, r = 400, {'code': e.pgcode, 'message': str(e)}
        finally: c.close()
        b = json.dumps(r).encode(); self.send_response(code); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
if __name__ == '__main__': ThreadingHTTPServer(('127.0.0.1', int(sys.argv[2])), H).serve_forever()
