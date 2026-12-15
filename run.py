"""Run two real dash.js players, sequentially, on independent local HTTP servers."""
from plot import plot

import argparse
import fcntl
import platform
from urllib.parse import urlencode, urlsplit
import tempfile
import csv
import functools
import json
import os
from pathlib import Path
import re
import threading
import time
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from xml.etree import ElementTree

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
PULSES = [(20, 28), (40, 48), (60, 68)]
HIGH, LOW = 6.0, 0.65  # decimal Mbps of HTTP response body
CHUNK = 4096
MEDIA = re.compile(r'/media/chunk-stream(\d+)-(\d+)\.m4s$')


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def copyfile(self, source, output):
        match = MEDIA.fullmatch(self.path)
        if not match:
            return super().copyfile(source, output)
        server = self.server
        with server.transfer:  # one shared downstream budget for video payloads
            now = time.monotonic()
            if server.epoch is None:
                server.epoch = now
            relative = lambda: time.monotonic() - server.epoch
            rid, segment = match.groups()
            row = dict(time_s=relative(),segment=int(segment),representation=rid,
                       bitrate_mbps=server.rates[rid],bytes=0)
            server.requests.append(row)
            while data := source.read(CHUNK):
                t = relative()
                rate = LOW if any(a <= t < b for a,b in PULSES) else HIGH
                time.sleep(len(data)*8/(1e6*rate))
                output.write(data)
                row['bytes'] += len(data)
            row['end_s'] = relative()


class LiveHandler(Handler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/live':
            base = (ROOT/'index.html').read_text()
            layout = (ROOT/'live-layout.html').read_text()
            page = base.replace('<video muted autoplay width="640"></video>', layout)
            self.send_bytes('text/html; charset=utf-8', (page+'<script src="/live.js"></script>').encode())
        elif path == '/live-state':
            server = self.server
            elapsed = None if server.epoch is None else time.monotonic()-server.epoch
            low = elapsed is not None and any(a <= elapsed < b for a,b in PULSES)
            rows = [{k:r[k] for k in ('time_s','segment','bitrate_mbps')} for r in server.requests.copy()]
            state = dict(time_s=elapsed,cap_mbps=LOW if low else HIGH,pulses=PULSES,requests=rows)
            self.send_bytes('application/json',json.dumps(state).encode())
        else:
            super().do_GET()

    def send_bytes(self, kind, data):
        self.send_response(200)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def save_csv(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(browser, rule, folder, live=False, pair=1, pairs=1):
    folder.mkdir(parents=True,exist_ok=True)
    root = ElementTree.parse(ROOT/'media/video.mpd')
    rates = {r.get('id'):int(r.get('bandwidth'))/1e6 for r in root.findall('.//{*}Representation')}
    handler = functools.partial(LiveHandler if live else Handler, directory=ROOT)
    with ThreadingHTTPServer(('127.0.0.1',0),handler) as server:
        server.transfer = threading.Lock()
        server.rates, server.requests, server.epoch = rates, [], None
        threading.Thread(target=server.serve_forever,daemon=True).start()
        context = browser.new_context(no_viewport=True) if live else browser.new_context()
        try:
            page = context.new_page()
            origin = f'http://127.0.0.1:{server.server_port}'
            route = '/live' if live else '/'
            params = dict(rule=rule,pair=pair,pairs=pairs)
            page.goto(origin+route+'?'+urlencode(params))
            page.wait_for_function("document.querySelector('video').ended || window.snapshot?.().errors.length",timeout=210000)
            result = page.evaluate('snapshot()')
            (folder/'player.json').write_text(json.dumps(result,indent=2))
            if result['errors'] or not result['ended']:
                raise RuntimeError(str(result['errors']))
            rows = server.requests
            assert len(rows)==45 and [r['segment'] for r in rows]==list(range(1,46)), rows
            assert all('end_s' in r and r['bytes']>0 for r in rows)
            active = [k for k,v in result['settings']['abr']['rules'].items() if v.get('active')]
            assert active == [rule], active
            save_csv(folder/'requests.csv', rows)
            metadata = dict(rule=rule, pulses=PULSES, high_mbps=HIGH, low_mbps=LOW,
                            visible=live,system=platform.system(), system_version=platform.release(), architecture=platform.machine(),
                            chromium=browser.version, dashjs='5.0.3', stalls_s=result['stalls'])
            (folder/'run.json').write_text(json.dumps(metadata,indent=2))
            print(rule, 'completed, rebuffering seconds:',result['stalls'], flush=True)
        finally:
            context.close()
            server.shutdown()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output',default='results')
    parser.add_argument('--pairs',type=int,default=10)
    parser.add_argument('--visible',action='store_true')
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error('At least one pair is required.')
    output = Path(args.output).resolve()
    output.mkdir(exist_ok=True,parents=True)
    lock = (output/'.lock').open('a')
    try:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        parser.error('Another run is already using this results directory.')
    with sync_playwright() as playwright:
        binary = os.getenv('CHROMIUM') or None
        with playwright.chromium.launch(executable_path=binary,headless=not args.visible,args=['--autoplay-policy=no-user-gesture-required']+(['--window-size=1280,850'] if args.visible else [])) as browser:
            for pair in range(1,args.pairs+1):
                rules = ['throughputRule','bolaRule']
                parent = output/f'pair-{pair:02d}'
                parent.mkdir(exist_ok=True)
                for rule in (rules if pair%2 else rules[::-1]):
                    dest = parent/rule
                    if dest.exists():
                        meta = json.loads((dest/'run.json').read_text())
                        if (meta['system'] != platform.system() or meta['chromium'] != browser.version
                                or meta.get('visible',False) != args.visible):
                            raise RuntimeError('OS/browser/display mode changed. Use a fresh output directory.')
                        print('Already complete:',pair,rule,flush=True)
                        continue
                    print('Starting pair',pair,'of',args.pairs,rule,flush=True)
                    temporary = Path(tempfile.mkdtemp(prefix='.incomplete-',dir=parent))
                    run(browser,rule,temporary,live=args.visible,pair=pair,pairs=args.pairs)
                    temporary.rename(dest)
                plot(parent)
    from summarize import summarize
    summarize(output,args.pairs)
    # Export exactly the completed trials and their plots, including on a resumed series.
    archive = output/'Results-to-share.zip'
    pending = archive.with_suffix('.tmp')
    with zipfile.ZipFile(pending,'w',zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(output.iterdir()):
            if path.is_file() and path.suffix in ('.csv','.png'):
                bundle.write(path,path.name)
        for n in range(1,args.pairs+1):
            pair_dir = output/f'pair-{n:02d}'
            for path in sorted(pair_dir.rglob('*')):
                rel = path.relative_to(pair_dir)
                if path.is_file() and all(not part.startswith('.') for part in rel.parts):
                    bundle.write(path,path.relative_to(output))
        bundle.writestr('series.json',json.dumps(dict(pairs=args.pairs,total_runs=2*args.pairs,
                        video_seconds=90,pulses=PULSES,high_mbps=HIGH,low_mbps=LOW,
                        visible=args.visible,system=platform.system()),indent=2))
    pending.replace(archive)
    print('Share this file:',archive,flush=True)
