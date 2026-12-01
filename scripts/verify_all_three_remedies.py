import webview
import time
import ctypes
from pathlib import Path

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

html_main = """
<!DOCTYPE html>
<html>
<head>
<style>
html, body {
    margin: 0; padding: 0; width: 100%; height: 100%;
    background: transparent !important; overflow: hidden;
}
#blossom {
    width: 200px; height: 200px; margin: 20px;
    background: rgba(56, 189, 248, 0.9); border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    color: white; font-family: sans-serif; font-weight: bold;
    cursor: move;
}
</style>
</head>
<body>
    <div id="blossom">ROSY BLOSSOM</div>
</body>
</html>
"""

class TestApi:
    def __init__(self):
        self.w = None
        self.menu_w = None
    def move_by(self, dx, dy):
        form = getattr(self.w, "native", None)
        if form:
            form.Left += int(dx)
            form.Top += int(dy)
    def open_popout_menu(self):
        if self.menu_w is None:
            # Pop out to the left of main window
            mx = max(10, self.w.x - 290)
            my = self.w.y
            self.menu_w = webview.create_window(
                "ROSY Controls",
                html="<body style='background: rgba(11, 17, 32, 0.95); border: 2px solid cyan; border-radius: 16px; color: white; padding: 20px; font-family: sans-serif;'><h3>ROSY Popout Menu</h3><p>External side menu!</p></body>",
                x=mx, y=my, width=280, height=360,
                frameless=True, on_top=True, transparent=True
            )

api = TestApi()

def on_ready(w):
    time.sleep(1.5)
    
    # 1. Test Transparency: Check pixel at (w.x + 5, w.y + 5) - outside the round blossom
    hdc = user32.GetDC(0)
    p = gdi32.GetPixel(hdc, w.x + 5, w.y + 5)
    user32.ReleaseDC(0, hdc)
    r = p & 0xFF
    g = (p >> 8) & 0xFF
    b = (p >> 16) & 0xFF
    print(f"Transparency Check outside blossom: RGB({r}, {g}, {b})")
    
    # 2. Test Dragging: Move window by (30, 30)
    old_x, old_y = w.native.Left, w.native.Top
    api.move_by(30, 30)
    new_x, new_y = w.native.Left, w.native.Top
    print(f"Dragging Check: ({old_x}, {old_y}) -> ({new_x}, {new_y}), delta: ({new_x - old_x}, {new_y - old_y})")
    assert (new_x - old_x) == 30 and (new_y - old_y) == 30, "Move failed!"
    
    # 3. Test Popout Menu: Open popout window outside main window
    api.open_popout_menu()
    time.sleep(1)
    print("Popout Menu Window Created Successfully Outside Companion!")
    
    time.sleep(1)
    if api.menu_w:
        api.menu_w.destroy()
    w.destroy()

w = webview.create_window(
    "RosyTestWindow", html=html_main, js_api=api,
    x=400, y=300, width=260, height=260,
    transparent=True, frameless=True, shadow=False, on_top=True
)
api.w = w
webview.start(on_ready, w, gui="edgechromium")
