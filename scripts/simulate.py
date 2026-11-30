#!/usr/bin/env python3
"""Build and serve a local LVGL view and Settings navigation harness."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cmsis_dsp  # noqa: E402
import test_ui_screens as host  # noqa: E402
import ui_sources  # noqa: E402

BINARIES = {board: ROOT / f"build/tests/simulator-{board}/render" for board in (703, 706)}


def build(board):
    host.BUILD = BINARIES[board].parent
    cc = [flag.replace("-DOPENOSC_BOARD=703", f"-DOPENOSC_BOARD={board}") for flag in host.CC]
    cxx = [flag.replace("-DOPENOSC_BOARD=703", f"-DOPENOSC_BOARD={board}") for flag in host.CXX]
    c_sources = ui_sources.lvgl(ROOT) + list(cmsis_dsp.SOURCES)
    cpp_sources = [ROOT / "test/simulator/render.cpp", "src/input/gestures.cpp"] + ui_sources.ui(ROOT) + ui_sources.COMMON + ui_sources.RESULTS
    if board == 706:
        cpp_sources += ["src/generator/module_wave.cpp", "src/generator/frame_codec.cpp"]
    with ThreadPoolExecutor() as pool:
        objects = list(pool.map(lambda s: host.compile_one(cc, s), c_sources))
        objects += list(pool.map(lambda s: host.compile_one(cxx, s), cpp_sources))
    subprocess.run([*cxx, *map(str, objects), "-lm", "-o", str(BINARIES[board])], cwd=ROOT, check=True)


FIELDS = {"mode": (0, 0, 2), "hz": (16000, 100, 200000), "amplitude": (40, 1, 90),
          "offset": (0, -60, 60), "volts": (-12.345, -999, 999), "generator": (1000, 1, 10000000),
          "ch2": (1, 0, 1)}


def frame(values):
    try:
        board = int(values.get("board", [703])[0])
    except (TypeError, ValueError):
        board = 703
    if board not in BINARIES:
        board = 703
    args = []
    for name, (default, low, high) in FIELDS.items():
        try:
            value = float(values.get(name, [default])[0])
            if not low <= value <= high:
                value = default
        except (TypeError, ValueError):
            value = default
        args.append(str(value))
    strokes = values.get("strokes", [""])[0]
    if len(strokes) > 512 or (strokes and not re.fullmatch(r"(?:[MUDLRV1234HAP][0-9]{2,4},?)+", strokes)):
        strokes = ""
    return subprocess.run([str(BINARIES[board]), *args, strokes], cwd=ROOT, check=True, capture_output=True).stdout


HTML = """<!doctype html><html lang="en"><meta charset="utf-8"><title>OpenOSC UI harness</title>
<style>body{font:16px system-ui;background:#15191e;color:#eee;margin:30px}main{display:flex;gap:28px;align-items:start}
.instrument{width:640px;max-width:100%}img{display:block;width:100%;aspect-ratio:4/3;image-rendering:pixelated;background:#000;border:3px solid #555;border-radius:12px;box-sizing:border-box}
aside{width:310px;background:#252c34;padding:20px;border-radius:12px}label{display:block;margin:13px 0}
input,select{width:100%;font:inherit;padding:6px;box-sizing:border-box;background:#131920;color:white;border:1px solid #65707c}
small{color:#aeb8c1}.keypad{margin:16px auto 0;max-width:540px}.keyrow{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:12px}
.navpad{display:grid;grid-template-areas:'. up .' 'left menu right' '. down .';grid-template-columns:repeat(3,96px);gap:7px;justify-content:center;margin:16px 0}
.navpad .up{grid-area:up}.navpad .down{grid-area:down}.navpad .left{grid-area:left}.navpad .right{grid-area:right}.navpad .menu{grid-area:menu}
.keypad button{font:inherit;min-height:46px;background:#354454;color:#fff;border:1px solid #718192;border-radius:8px;cursor:pointer}
.keypad button:active{background:#52718d}.keypad button:disabled{opacity:.45;cursor:not-allowed}.keypad .power{background:#74343b}
#reset{padding:8px 12px;min-height:36px;background:#354454;color:#fff;border:1px solid #718192;border-radius:6px;cursor:pointer}
@media(max-width:1050px){main{flex-direction:column}aside{box-sizing:border-box;width:min(640px,100%)}}</style>
<h1>OpenOSC UI harness</h1><main><section class="instrument"><img id="screen" alt="Rendered instrument display">
<div class="keypad" aria-label="Device key layout"><div class="keyrow" aria-label="Function keys">
<button data-key="1" disabled title="Instrument handler not hosted">F1</button><button data-key="2" disabled title="Instrument handler not hosted">F2</button><button data-key="3" disabled title="Instrument handler not hosted">F3</button><button data-key="4">F4 / Back</button></div>
<div class="keyrow" aria-label="Mode and measurement keys"><button class="power" data-key="P" disabled title="Instrument handler not hosted">REL / Power</button><button data-key="A" disabled title="Instrument handler not hosted">AUTO / RANGE</button><button data-key="H" disabled title="Instrument handler not hosted">HOLD / SAVE</button><button data-key="V">MODE</button></div>
<div class="navpad" aria-label="Directional pad"><button class="up" data-key="U" aria-label="Up">▲</button><button class="left" data-key="L" aria-label="Left">◀</button><button class="menu" data-key="M">MENU</button><button class="right" data-key="R" aria-label="Right">▶</button><button class="down" data-key="D" aria-label="Down">▼</button></div>
<small>Hold MENU for one second to open Settings. Hold an arrow for repeats.</small></div></section>
<aside><label>Board<select id="board"><option value="703">ZT703S</option><option value="706">ZT706S</option></select></label>
<label>Starting screen<select id="mode"><option value="0">Oscilloscope</option><option value="1">Multimeter</option>
<option value="2">Generator</option></select></label>
<label>Scope frequency (Hz)<input id="hz" type="number" min="100" max="200000" value="16000"></label>
<label>CH1 amplitude (codes)<input id="amplitude" type="range" min="1" max="90" value="40"></label>
<label>CH1 offset (codes)<input id="offset" type="range" min="-60" max="60" value="0"></label>
<label>CH2 enabled<select id="ch2"><option value="1">Yes</option><option value="0">No</option></select></label>
<label>DMM voltage (V)<input id="volts" type="number" min="-999" max="999" step="0.001" value="-12.345"></label>
<label>Generator frequency (Hz)<input id="generator" type="number" min="1" max="10000000" value="1000"></label>
<h2>Key input</h2><p><small>MODE switches the preview screen; MENU and arrows navigate Settings and F4 goes back. F1–F4 instrument functions, HOLD, AUTO and REL require the controller host port.</small></p>
<button id="reset" type="button">Reset key history</button> <small id="keylog"></small>
<p><small>Hold an arrow for repeats. Key timing and Settings navigation use firmware code. This is a UI harness; the firmware's ApplicationController and instrument key handlers are not running.</small></p>
</aside></main>
<script>let pending,strokes=[],down=new Map();function draw(){const q=new URLSearchParams();for(const name of ['board','mode','hz','amplitude','offset','volts','generator','ch2'])q.set(name,document.getElementById(name).value);
q.set('strokes',strokes.join(','));document.getElementById('screen').src='/frame.bmp?'+q+'&t='+Date.now()}
function key(code,ms){strokes.push(code+Math.min(3000,Math.max(80,Math.round(ms))));if(strokes.join(',').length>480)strokes.shift();document.getElementById('keylog').textContent=strokes.slice(-8).join('  ');draw()}
for(const el of document.querySelectorAll('input,select'))el.addEventListener('input',()=>{clearTimeout(pending);pending=setTimeout(draw,80)});
for(const button of document.querySelectorAll('[data-key]')){button.addEventListener('pointerdown',e=>{down.set(button,performance.now());button.setPointerCapture(e.pointerId)});
button.addEventListener('pointerup',()=>{const start=down.get(button);if(start!==undefined){key(button.dataset.key,button.dataset.duration||performance.now()-start);down.delete(button)}});
button.addEventListener('pointercancel',()=>down.delete(button))}
document.getElementById('reset').addEventListener('click',()=>{strokes=[];document.getElementById('keylog').textContent='';draw()});draw()</script></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        request = urlsplit(self.path)
        if request.path == "/":
            body, kind = HTML.encode(), "text/html; charset=utf-8"
        elif request.path == "/frame.bmp":
            try:
                body = frame(parse_qs(request.query))
            except subprocess.CalledProcessError:
                self.send_error(500, "Renderer failed")
                return
            kind = "image/bmp"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def smoke():
    baseline = frame({})
    assert baseline[:2] == b"BM" and len(baseline) == 54 + 320 * 240 * 3
    for values in ({"hz": ["4000"]}, {"amplitude": ["80"]}, {"offset": ["30"]}, {"ch2": ["0"]},
                   {"mode": ["1"]}, {"mode": ["1"], "volts": ["24.5"]}, {"mode": ["2"]},
                   {"board": ["706"], "mode": ["2"]}):
        image = frame(values)
        assert len(image) == len(baseline) and image != baseline, values
    assert frame({"mode": ["1"], "volts": ["24.5"]}) != frame({"mode": ["1"]})
    assert frame({"mode": ["2"], "generator": ["2000"]}) != frame({"mode": ["2"]})
    menu = frame({"strokes": ["M1200"]})
    assert menu != baseline and len(menu) == len(baseline)
    assert frame({"strokes": ["M1200,D80"]}) != menu
    display_menu = frame({"strokes": ["M1200,M80"]})
    assert display_menu != menu and display_menu != baseline
    assert frame({"strokes": ["M1200,M80,480"]}) == menu
    assert frame({"strokes": ["M1200,D80,460"]}) == baseline
    assert frame({"strokes": ["V80"]}) == frame({"mode": ["1"]})
    print("LVGL view harness smoke: 17 renders passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true", help="run render smoke tests and exit")
    parser.add_argument("--port", type=int, default=8765)
    options = parser.parse_args()
    for board in BINARIES:
        build(board)
    smoke()
    if options.test:
        return
    print(f"Open http://127.0.0.1:{options.port}/ in a browser")
    ThreadingHTTPServer(("127.0.0.1", options.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
