"""Local web app: python app.py  ->  http://localhost:8501"""
import json, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import scrape, baanknet, olx

HERE = Path(__file__).parent
state = {"running": False, "message": "", "fraction": 0, "error": None}
lock = threading.Lock()


DATA = HERE / "data"
LOCS = {  # label, ForeclosureIndia slug, Baanknet state id, Baanknet city id
    "odisha": ("Odisha", "odisha", 26, None),
    "delhi": ("Delhi", "delhi", 9, None),
    "bangalore": ("Bangalore", "bengaluru", 16, 3974),
}


def runner(src, loc, prog):
    _, slug, state, city_id = LOCS[loc]
    out = DATA / f"{src}_{loc}.json"
    if src == "foreclosure":
        scrape.run(slug, progress=prog, out=out)
    else:
        baanknet.run(state, progress=prog, out=out, city_id=city_id)


def job(src, loc):
    def prog(m, f):
        state.update(message=m, fraction=f)
    try:
        runner(src, loc, prog)
        state["error"] = None
    except Exception as e:
        state["error"] = str(e)
    finally:
        state["running"] = False


RECEIVE_HTML = """<!doctype html><meta charset=utf-8><title>Importing OLX…</title>
<body style="font:16px system-ui;padding:30px"><p id=m>Importing OLX listings…</p><script>
(async()=>{try{
 const q=new URLSearchParams(location.search),loc=q.get('loc')||'odisha';
 const b=location.hash.slice(1).replace(/-/g,'+').replace(/_/g,'/');
 const bin=Uint8Array.from(atob(b),c=>c.charCodeAt(0));
 const text=await new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
 const r=await fetch('/api/import?loc='+loc,{method:'POST',body:text});const j=await r.json();
 if(!j.ok)throw new Error(j.error);
 localStorage.setItem('src','olx');localStorage.setItem('loc',loc);
 const U={odisha:'https://www.olx.in/bhubaneshwar_g4059049/cars_c84',delhi:'https://www.olx.in/delhi_g4058659/cars_c84',bangalore:'https://www.olx.in/bengaluru_g4058803/cars_c84'};
 const next=(q.get('next')||'').split(',').filter(x=>U[x]);
 if(next.length){document.getElementById('m').textContent='Imported '+j.rows+' cars for '+loc+'. Next: '+next[0]+'…';setTimeout(()=>location.replace(U[next[0]]+'#ae='+next.join(',')),1500);return}
 document.getElementById('m').textContent='Imported '+j.rows+' OLX listings. Opening Auction Explorer…';
 setTimeout(()=>location.replace('/'),700);
}catch(e){document.getElementById('m').textContent='Import failed: '+e.message}})();
</script>"""


def dis_file(src, loc):
    return DATA / f"dismissed_{src}_{loc}.json"


def load_dismissed(src, loc):
    f = dis_file(src, loc)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() and loc in LOCS and src in ("foreclosure", "baanknet", "olx") else []


class H(BaseHTTPRequestHandler):
    def send(self, body, ctype="application/json", code=200):
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        origin = self.headers.get("Origin", "")
        if origin in ("https://www.olx.in", "https://olx.in"):  # lets the OLX page send its own listings to this local app
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        p = urlparse(self.path).path
        if p == "/":
            tpl = HERE / "template.html"
            self.send(tpl.read_text(encoding="utf-8").replace("{{VER}}", time.strftime("%d %b %H:%M", time.localtime(tpl.stat().st_mtime))), "text/html")
        elif p == "/api/data":
            q = parse_qs(urlparse(self.path).query)
            src, loc = q.get("src", ["foreclosure"])[0], q.get("loc", ["odisha"])[0]
            f = DATA / f"{src}_{loc}.json"
            self.send(f.read_text(encoding="utf-8") if f.exists() and loc in LOCS else '{"columns":[],"rows":[],"empty":true}')
        elif p == "/api/dismissed":
            q = parse_qs(urlparse(self.path).query)
            self.send(json.dumps(load_dismissed(q.get("src", ["foreclosure"])[0], q.get("loc", ["odisha"])[0])))
        elif p == "/receive":  # OLX page hands its listings over in the URL fragment (gzip+base64url)
            self.send(RECEIVE_HTML, "text/html")
        elif p == "/olx.user.js":  # opening this with Tampermonkey installed offers to install it
            self.send((HERE / "olx.user.js").read_text(encoding="utf-8"), "text/javascript")
        elif p == "/api/snippet":
            self.send((HERE / "olx_snippet.js").read_text(encoding="utf-8"), "text/plain")
        elif p == "/api/status":
            self.send(json.dumps(state))
        else:
            self.send("not found", "text/plain", 404)

    def do_OPTIONS(self):
        self.send("", "text/plain", 204)

    def do_POST(self):
        u = urlparse(self.path)
        if u.path == "/api/dismiss":
            q = parse_qs(u.query)
            src, loc = q.get("src", ["foreclosure"])[0], q.get("loc", ["odisha"])[0]
            if src not in ("foreclosure", "baanknet", "olx") or loc not in LOCS:
                return self.send('{"ok":false}', code=400)
            ids = set(load_dismissed(src, loc))
            act, given = q.get("action", ["add"])[0], [i for i in q.get("ids", [""])[0].split(",") if i]
            ids = ids | set(given) if act == "add" else (set() if act == "clear" else ids - set(given))
            DATA.mkdir(exist_ok=True)
            dis_file(src, loc).write_text(json.dumps(sorted(ids)), encoding="utf-8")
            self.send(json.dumps(sorted(ids)))
        elif u.path == "/api/import-form":  # plain form post from the OLX page (no CORS needed)
            loc = parse_qs(u.query).get("loc", ["odisha"])[0]
            body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8")
            try:
                data = olx.import_items(json.loads(parse_qs(body)["data"][0]), DATA / f"olx_{loc}.json")
                self.send(f"<h3>Imported {len(data['rows'])} OLX listings. You can close this tab.</h3>", "text/html")
            except Exception as e:
                self.send(f"<h3>Import failed: {e}</h3>", "text/html", 400)
        elif u.path == "/api/import":
            loc = parse_qs(u.query).get("loc", ["odisha"])[0]
            if loc not in LOCS:
                return self.send('{"ok":false}', code=400)
            try:
                items = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8"))
                data = olx.import_items(items, DATA / f"olx_{loc}.json")
                self.send(json.dumps({"ok": True, "rows": len(data["rows"])}))
            except Exception as e:
                self.send(json.dumps({"ok": False, "error": f"Not a valid OLX export: {e}"}), code=400)
        elif u.path == "/api/refresh":
            q = parse_qs(u.query)
            src = q.get("src", ["foreclosure"])[0]
            loc = q.get("loc", ["odisha"])[0]
            if src not in ("foreclosure", "baanknet") or loc not in LOCS:
                return self.send('{"ok":false}', code=400)
            with lock:
                if not state["running"]:
                    state.update(running=True, message="Starting…", fraction=0, error=None)
                    threading.Thread(target=job, args=(src, loc), daemon=True).start()
            self.send('{"ok":true}')
        else:
            self.send("not found", "text/plain", 404)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", 8501), H)
    print("Open http://localhost:8501  (Ctrl+C to stop)")
    webbrowser.open("http://localhost:8501")
    srv.serve_forever()
