import http.client
import json
import os
import re
import socket
import sqlite3
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import yaml

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'traffic.db'
config = ROOT / 'config.yaml'
CFG = yaml.safe_load((config if config.exists() else ROOT / 'config.example.yaml').read_text())
interval, days = (CFG['monitor'][k] for k in ('interval', 'retention_days'))
host, port = (CFG['server'][k] for k in ('host', 'port'))
if host != '127.0.0.1' or not all(type(x) is int and x > 0 for x in (interval, days, port)):
    raise ValueError('Only 127.0.0.1 and positive integer settings are supported')
status = {'error': '等待首次采样', 'time': 0}


def snapshot():
    cfg = CFG['clash']
    url = urlsplit(cfg['api_url'] or 'http://127.0.0.1')
    if url.hostname not in ('127.0.0.1', 'localhost') or url.scheme != 'http':
        raise ValueError('Clash API must be local')
    conn = http.client.HTTPConnection(url.hostname, url.port, timeout=4)
    try:
        if not cfg['api_url']:
            path = cfg['socket']
            if path == 'auto':
                path = f'/var/run/clash-verge-service/users/{os.getuid()}/verge-mihomo.sock'
            conn.sock = socket.socket(socket.AF_UNIX)
            conn.sock.settimeout(4)
            conn.sock.connect(path)
        headers = {'Authorization': 'Bearer ' + cfg['secret']} if cfg['secret'] else {}
        conn.request('GET', '/connections', headers=headers)
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError('Clash HTTP error')
        return json.load(response)
    finally:
        conn.close()


def processes():
    try:
        out = subprocess.run(['/usr/sbin/lsof', '+c', '0', '-nP', '-iTCP', '-sTCP:ESTABLISHED',
                              '-Fcn'], capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return {}
    result = {}
    app = '?'
    for line in out.splitlines():
        if line.startswith('c'):
            app = line[1:].replace(r'\x20', ' ')
        match = re.match(r'n127\.0\.0\.1:(\d+)->127\.0\.0\.1:', line)
        if match:
            result[match[1]] = app
    return result


def delta(old, new, apps):
    rows = []
    gap = [new[k] - old[k] for k in ('uploadTotal', 'downloadTotal')]
    if min(gap) < 0:
        return []
    prev = {c['id']: c for c in old['connections'] or []}
    for c in new['connections'] or []:
        before = prev.get(c['id'], {})
        up, down = [max(0, c[k] - before.get(k, 0)) for k in ('upload', 'download')]
        if not up + down:
            continue
        m = c['metadata']
        app = m.get('process') or apps.get(str(m.get('sourcePort')), '未知应用')
        domain = (m.get('host') or '无域名').lower().rstrip('.')
        chain = c.get('chains') or []
        route = '直连' if 'DIRECT' in chain else '代理' if chain and chain[0] not in ('REJECT','REJECT-DROP') else '未知'
        rows.append((route, app, domain, up, down))
        gap[0] -= up
        gap[1] -= down
    if max(gap) > 0:
        rows.append(('未知', '未归因', '短连接等', *[max(0, v) for v in gap]))
    return rows


def prune(db, now):
    db.execute('DELETE FROM traffic WHERE t < ?', (now-days*86400,))


def collect():
    global status
    old = None
    with sqlite3.connect(DB) as db:
        db.execute('CREATE TABLE IF NOT EXISTS traffic(t INTEGER, route TEXT, app TEXT, domain TEXT, up INTEGER, down INTEGER)')
        db.execute('CREATE INDEX IF NOT EXISTS by_time ON traffic(t)')
        while True:
            start = time.monotonic()
            now = int(time.time())
            try:
                with db:
                    prune(db, now)
                new = snapshot()
                rows = delta(old, new, processes()) if old else []
                with db:
                    db.executemany('INSERT INTO traffic VALUES(?,?,?,?,?,?)',
                                   [(now, *row) for row in rows])
                old = new
                status = {'time': now, 'error': ''}
            except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, http.client.HTTPException) as exc:
                old = None
                status = {'time': status['time'], 'error': '采集失败 · '+type(exc).__name__}
            time.sleep(max(0.5, interval - (time.monotonic()-start)))


def report(period):
    now = int(time.time())
    today = int(time.mktime((*time.localtime(now)[:3],0,0,0,0,0,-1)))
    since, step = {'today': (today,3600), '7d': (now-604800,21600),
                   'all': (now-days*86400,21600)}.get(period,(now-3600,60))
    with sqlite3.connect(DB) as db:
        rows = db.execute('SELECT route,app,domain,sum(up),sum(down) FROM traffic WHERE t>=? GROUP BY 1,2,3 ORDER BY sum(up+down) DESC',(since,)).fetchall()
        trend = db.execute('SELECT (t-?)/?,sum(up),sum(down) FROM traffic WHERE t>=? AND route=? GROUP BY 1',(since,step,since,'代理')).fetchall()
        daily, minute = db.execute("SELECT sum(up+down),sum(CASE WHEN t>=? THEN up END) FROM traffic WHERE route='代理' AND t>=?",(now-60,today)).fetchone()
    return dict(status, rows=rows, trend=trend, since=since, step=step, now=now, interval=interval,
                days=days, rules=CFG['rules'], alerts=CFG['alerts'], daily=daily, minute=minute)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get('Host') not in (f'{host}:{port}', f'localhost:{port}'):
            return self.send_error(403)
        path, _, period = self.path.partition('?')
        if path == '/api':
            data = json.dumps(report(period)).encode()
            mime = 'application/json'
        elif path in ('/', '/app.js', '/style.css'):
            data = (ROOT / 'web' / (path[1:] or 'index.html')).read_bytes()
            mime = {'/':'text/html','/app.js':'text/javascript','/style.css':'text/css'}[path]
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)


if __name__ == '__main__':
    os.umask(0o077)
    server = ThreadingHTTPServer((host,port), Handler)
    threading.Thread(target=collect, daemon=True).start()
    server.serve_forever()
