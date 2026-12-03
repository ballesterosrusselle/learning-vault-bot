import json, os, re, shutil, subprocess, sys, tempfile, base64, glob
from http.server import BaseHTTPRequestHandler, HTTPServer

MEDIA = r'(?:[a-z0-9-]+\.)?(?:facebook\.com|fb\.watch|fb\.com|youtube\.com|youtu\.be)'
URL_RE = re.compile(r'^https://' + MEDIA + r'/[A-Za-z0-9_\-./?=&%:+#@]*$', re.I)
YT_RE = re.compile(r'^https://(?:[a-z0-9-]+\.)?(?:youtube\.com|youtu\.be)/', re.I)
FFMPEG = shutil.which('ffmpeg') or '/usr/local/bin/ffmpeg'
FFPROBE = shutil.which('ffprobe') or '/usr/local/bin/ffprobe'
MAX_FRAMES_CAP = 20

def run(cmd, timeout):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)

def download(url, d):
    cmd = [sys.executable, '-m', 'yt_dlp']
    if YT_RE.match(url):
        cmd += ['--js-runtimes', 'node', '--extractor-args', 'youtube:player_client=mweb;fetch_pot=always',
                '--extractor-args', 'youtubepot-bgutilhttp:base_url=http://learning-pot:4416']
    cmd += ['-f', 'bv*[height<=480]/b[height<=480]/wv*/w', '--no-playlist', '--no-warnings',
            '--max-filesize', '300M', '-o', os.path.join(d, 'v.%(ext)s'), '--', url]
    r = run(cmd, 900)
    files = [f for f in glob.glob(os.path.join(d, 'v.*')) if not f.endswith('.part')]
    if r.returncode != 0 or not files:
        raise RuntimeError('download failed: ' + (r.stderr or r.stdout)[-800:])
    return files[0]

def duration(path):
    r = run([FFPROBE, '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1', path], 60)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0

def grab(path, t, out):
    run([FFMPEG, '-nostdin', '-v', 'error', '-ss', '%.2f' % t, '-i', path, '-frames:v', '1',
         '-vf', 'scale=512:-2', '-q:v', '5', '-y', out], 60)
    return os.path.exists(out) and os.path.getsize(out) > 0

def scene_times(path):
    # Decode once at 2 fps (cheap on 1 CPU) and keep frames where the picture changes.
    r = run([FFMPEG, '-nostdin', '-v', 'info', '-i', path, '-vf',
             "fps=2,select='gt(scene,0.25)',showinfo", '-an', '-f', 'null', '-'], 900)
    return [float(m) for m in re.findall(r'pts_time:([0-9.]+)', r.stderr)]

def frames(url, max_frames):
    with tempfile.TemporaryDirectory() as d:
        v = download(url, d)
        dur = duration(v)
        n_base = max(1, min(max_frames // 2, 8))
        base = [dur * (i + 0.5) / n_base for i in range(n_base)] if dur > 0 else [0.0]
        scenes = scene_times(v)
        method = 'scene+uniform' if scenes else 'uniform'
        times = []
        for t in sorted(set([0.5 if dur > 1 else 0.0] + base + scenes)):
            if not times or t - times[-1] >= 2.0:
                times.append(t)
        if len(times) > max_frames:
            step = len(times) / max_frames
            times = [times[int(i * step)] for i in range(max_frames)]
        out = []
        for i, t in enumerate(times):
            f = os.path.join(d, 'f%03d.jpg' % i)
            if grab(v, t, f):
                with open(f, 'rb') as fh:
                    out.append({'t': round(t, 1), 'jpg_b64': base64.b64encode(fh.read()).decode()})
        if not out:
            raise RuntimeError('no frames extracted')
        return {'duration': round(dur, 1), 'method': method, 'count': len(out), 'frames': out}

class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == '/':
            self._send(200, {'ok': True, 'ffmpeg': os.path.exists(FFMPEG)})
        else:
            self._send(404, {'error': 'not found'})

    def do_POST(self):
        if self.path != '/frames':
            return self._send(404, {'error': 'not found'})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0) or 0)) or b'{}')
            url = str(body.get('url', '')).strip()
            if not URL_RE.match(url):
                return self._send(400, {'error': 'url rejected'})
            mf = max(1, min(int(body.get('max_frames', 15)), MAX_FRAMES_CAP))
            self._send(200, frames(url, mf))
        except subprocess.TimeoutExpired:
            self._send(504, {'error': 'timeout'})
        except Exception as e:
            self._send(502, {'error': str(e)[-800:]})

    def log_message(self, fmt, *args):
        sys.stderr.write('%s %s\n' % (self.address_string(), fmt % args))

if __name__ == '__main__':
    print('learning-frames up; ffmpeg=%s ffprobe=%s' % (FFMPEG, FFPROBE), flush=True)
    HTTPServer(('0.0.0.0', 8080), H).serve_forever()
