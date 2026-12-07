"""Web API for Korean phonetic conversion. No input persistence."""
import json
import os
from pathlib import Path
import sys
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["NLTK_DATA"] = str(ROOT / "nltk_data")
LOCK = threading.Lock()
ENGINE = None
MAX_BYTES = 24000
MAX_CHARS = 4000

def run_conversion(text, mode, fmt, codas=None, *, include_display=False):
    global ENGINE
    with LOCK:
        cold = ENGINE is None
        start = time.perf_counter()
        if cold:
            from g2pk import G2p
            from converter import convert
            import renderer
            ENGINE = (G2p(), convert, renderer)
        init_ms = (time.perf_counter()-start)*1000 if cold else 0
        g, convert, renderer = ENGINE
        start = time.perf_counter()
        r = convert(text, g, mode=mode)
        display = None
        if include_display:
            display = {name: renderer.display_segments(r, name) for name in renderer.FORMATS}
        if display is not None and codas is not None:
            output = renderer.join_display_segments(display[fmt], codas)
        else:
            output = renderer.render_with_codas(r, fmt, codas)
        payload = {"output": output, "issues_count": len(r["issues"]),
                "syllables": len(r["alignment"]), "cold": cold,
                "init_ms": round(init_ms,2),
                "convert_ms": round((time.perf_counter()-start)*1000,2)}
        if display is not None:
            payload["display"] = display
        return payload

class handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.partition("?")[2] == "smoke=1":
            try:
                return self.send_json(200, run_conversion("오늘은 책을 읽고 친구를 만나요.", "word", "roman"))
            except Exception as exc:
                print("POC smoke failure:", type(exc).__name__, flush=True)
                return self.send_json(500, {"error": "Smoke test failed", "type": type(exc).__name__})
        self.send_json(200, {"status":"ok","stage":"poc","engine_loaded":ENGINE is not None})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length","0"))
            if not 0 < n <= MAX_BYTES:
                return self.send_json(413, {"error":"Request too large or empty"})
            p = json.loads(self.rfile.read(n).decode("utf-8"))
            if not isinstance(p,dict):
                raise ValueError()
            text, mode, fmt = p.get("text"), p.get("mode","word"), p.get("format","roman")
            if not isinstance(text,str) or not text.strip() or len(text)>MAX_CHARS or mode not in ("word","sentence") or fmt not in ("roman","zhuyin"):
                raise ValueError()
            include_display = p.get("include_display", False)
            if not isinstance(include_display, bool):
                raise ValueError()
            codas = p.get("codas")
            allowed = {"n", "ng", "m", "L", "k", "t", "p"}
            if codas is not None and (not isinstance(codas, list) or
                    any(not isinstance(c, str) or c not in allowed for c in codas)):
                raise ValueError()
            text=unicodedata.normalize("NFC",text)
        except (ValueError, UnicodeError, TypeError):
            return self.send_json(400, {"error":"Invalid input"})
        try:
            self.send_json(200, run_conversion(text, mode, fmt, codas, include_display=include_display))
        except Exception as exc:
            print("POC conversion failure:",type(exc).__name__,flush=True)
            self.send_json(500, {"error":"Conversion failed; check deployment logs"})
