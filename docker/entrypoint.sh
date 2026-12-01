#!/bin/bash
set -e

echo "🚀 [ROSY Sandbox] Starting Xvfb virtual framebuffer on :99 ($RESOLUTION)..."
Xvfb :99 -screen 0 $RESOLUTION -ac +extension GLX +render -noreset &
sleep 1

echo "🪟 [ROSY Sandbox] Starting lightweight Fluxbox window manager..."
fluxbox &
sleep 1

echo "📡 [ROSY Sandbox] Starting x11vnc server on port 5900..."
x11vnc -display :99 -nopw -listen 0.0.0.0 -xkb -ncache 10 -ncache_cr -forever -shared &
sleep 1

echo "🌐 [ROSY Sandbox] Starting websockify / noVNC on port 6080..."
websockify --web /usr/share/novnc/ 6080 localhost:5900 &
sleep 1

echo "🌐 [ROSY Sandbox] Launching Chromium with remote CDP on port 9222..."
chromium \
    --remote-debugging-port=9222 \
    --remote-debugging-address=0.0.0.0 \
    --no-sandbox \
    --disable-gpu \
    --disable-dev-shm-usage \
    --disable-software-rasterizer \
    --window-size=1280,800 \
    --user-data-dir=/tmp/chromium-profile \
    "about:blank"
