"""Run by GitHub Actions: re-scrape every source and location, then rebuild public/."""
import shutil, sys
from pathlib import Path
import app, build_site

app.DATA.mkdir(exist_ok=True)
for f in (build_site.PUB / "data").glob("*.json"):  # previous results keep "First Seen" and new-row flags
    shutil.copy(f, app.DATA / f.name)

failed = []
for src in ("foreclosure", "baanknet"):
    for loc in app.LOCS:
        try:
            app.runner(src, loc, lambda m, f: None)
            print("ok", src, loc, flush=True)
        except Exception as e:
            failed.append(f"{src}/{loc}")
            print("FAILED", src, loc, e, flush=True)
build_site.build()
sys.exit(1 if len(failed) == 6 else 0)
