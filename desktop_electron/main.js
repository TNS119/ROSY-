/**
 * ROSY Native Electron Desktop Companion Shell
 * 100% Native DirectComposition Alpha Transparency
 * Zero-Taskbar Footprint, Fluid Dragging, and Full Popout Side Menu Controls
 */

const { app, BrowserWindow, Tray, Menu, screen, ipcMain, globalShortcut, session, desktopCapturer } = require('electron');
const path = require('path');
const fs = require('fs');
const http = require('http');

// Performance & Audio Autoplay Flags
app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');
if (process.platform === 'linux') {
  app.commandLine.appendSwitch('enable-transparent-visuals');
}

let companionWindow = null;
let menuWindow = null;
let settingsWindow = null;
let tray = null;

let isCameraActive = false;
let isScreenActive = false;
let isMicrophoneMuted = false;
let isStandbyActive = false;
let currentWidgetSize = 200; // Launch size 200px (Part 4 requirement)
let currentTint = '#38bdf8';
let isAdaptiveColor = true;
let isAppQuitting = false;

function syncStateToAllWindows() {
  const state = {
    isStandby: isStandbyActive,
    isCamera: isCameraActive,
    isScreen: isScreenActive,
    isMuted: isMicrophoneMuted,
    size: currentWidgetSize,
    tint: currentTint,
    adaptiveColor: isAdaptiveColor
  };
  if (menuWindow && !menuWindow.isDestroyed()) {
    menuWindow.webContents.send('companion-state-sync', state);
  }
  if (settingsWindow && !settingsWindow.isDestroyed()) {
    settingsWindow.webContents.send('companion-state-sync', state);
  }
}

function exitAppCompletely() {
  if (isAppQuitting) return;
  isAppQuitting = true;
  console.log('[Electron] Initiating complete application termination...');

  // 1. Immediately destroy system tray so icon vanishes from Windows notification bar instantly
  if (tray && !tray.isDestroyed()) {
    try {
      tray.destroy();
      tray = null;
    } catch (e) {
      console.error('Error destroying tray:', e);
    }
  }

  // 2. Unregister all global hotkeys
  try {
    globalShortcut.unregisterAll();
  } catch (e) {
    console.error('Error unregistering shortcuts:', e);
  }

  // 3. Destroy all windows cleanly without allowing e.preventDefault() to cancel shutdown
  try {
    const windows = BrowserWindow.getAllWindows();
    for (const win of windows) {
      if (win && !win.isDestroyed()) {
        win.removeAllListeners('close');
        win.destroy();
      }
    }
  } catch (e) {
    console.error('Error destroying windows:', e);
  }

  // 4. Trigger Electron application quit
  try {
    app.quit();
  } catch (_) {}

  // 5. Hard process fallback after short timeout to guarantee zero zombie processes
  setTimeout(() => {
    try {
      process.exit(0);
    } catch (_) {}
  }, 100);
}

const BASE_URL = process.env.ROSY_BACKEND_URL || 'http://127.0.0.1:8000';
const ROOT_DIR = path.resolve(__dirname, '..');

function resolveIconPath() {
  const candidates = [
    path.join(ROOT_DIR, 'assets', 'rosy_icon.ico'),
    path.join(__dirname, '..', 'assets', 'rosy_icon.ico'),
    path.join(__dirname, 'assets', 'rosy_icon.ico'),
    path.join(process.cwd(), 'assets', 'rosy_icon.ico'),
    path.join(process.resourcesPath || '', 'assets', 'rosy_icon.ico'),
    path.join(ROOT_DIR, 'App_icon', 'ROSY_icon.png'),
    path.join(process.cwd(), 'App_icon', 'ROSY_icon.png')
  ];
  for (const cand of candidates) {
    if (fs.existsSync(cand)) return cand;
  }
  return path.join(ROOT_DIR, 'assets', 'rosy_icon.ico');
}
const ICON_PATH = resolveIconPath();

// Enforce single instance
const gotTheLock = app.requestSingleInstanceLock();
if (!gotTheLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (companionWindow && !companionWindow.isDestroyed()) {
      if (!companionWindow.isVisible()) companionWindow.show();
      companionWindow.setAlwaysOnTop(true, 'screen-saver');
      companionWindow.focus();
    } else {
      createCompanionWindow();
    }
  });
}

function positionMenuWindow() {
  if (!companionWindow || companionWindow.isDestroyed() || !menuWindow || menuWindow.isDestroyed()) return;
  const [wx, wy] = companionWindow.getPosition();
  const [ww, wh] = companionWindow.getSize();
  const [mw, mh] = menuWindow.getSize();

  const currentScreen = screen.getDisplayNearestPoint({ x: wx, y: wy });
  const bounds = currentScreen.workArea;

  let mx, my;
  // If companion is near the right screen edge, pop out to the LEFT
  if (wx + ww + mw + 10 > bounds.x + bounds.width) {
    mx = Math.max(bounds.x + 10, wx - mw - 10);
  } else {
    mx = Math.min(bounds.x + bounds.width - mw - 10, wx + ww + 10);
  }
  my = Math.max(bounds.y + 10, Math.min(bounds.y + bounds.height - mh - 10, wy));

  menuWindow.setPosition(mx, my);
}

function createCompanionWindow() {
  const primaryDisplay = screen.getPrimaryDisplay();
  const { x: areaX, y: areaY, width: screenW, height: screenH } = primaryDisplay.workArea;

  const widgetW = currentWidgetSize || 360;
  const widgetH = widgetW + 70;
  const widgetX = Math.round(areaX + screenW - widgetW - 30);
  const widgetY = Math.round(areaY + screenH - widgetH - 40);

  companionWindow = new BrowserWindow({
    title: 'ROSY',
    width: widgetW,
    height: widgetH,
    x: widgetX,
    y: widgetY,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    skipTaskbar: true, // Never show companion on taskbar
    hasShadow: false,
    maximizable: false, // Disables Windows 11 Snap Suggestions / Snap Layouts
    minimizable: false,
    fullscreenable: false,
    minWidth: widgetW,
    maxWidth: widgetW,
    minHeight: widgetH,
    maxHeight: widgetH,
    icon: ICON_PATH,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      nodeIntegration: false,
      contextIsolation: true,
      backgroundThrottling: true
    }
  });

  companionWindow.setAlwaysOnTop(true, 'screen-saver');
  if (companionWindow.setVisibleOnAllWorkspaces) {
    companionWindow.setVisibleOnAllWorkspaces(true);
  }

  companionWindow.loadURL(`${BASE_URL}/widget`);

  companionWindow.once('ready-to-show', () => {
    console.log(`[Electron] companionWindow ready-to-show at (${widgetX}, ${widgetY}) size ${widgetW}x${widgetH}`);
    companionWindow.show();
    companionWindow.setAlwaysOnTop(true, 'screen-saver');
    companionWindow.setIgnoreMouseEvents(true, { forward: true });
  });

  companionWindow.webContents.on('did-finish-load', () => {
    console.log('[Electron] companionWindow finished loading /widget');
    if (companionWindow && !companionWindow.isDestroyed()) {
      companionWindow.show();
      companionWindow.setAlwaysOnTop(true, 'screen-saver');
      companionWindow.setIgnoreMouseEvents(true, { forward: true });
    }
  });

  companionWindow.webContents.on('context-menu', (event, params) => {
    event.preventDefault();
    toggleControlsMenuSafely();
  });

  companionWindow.webContents.on('did-fail-load', (event, errorCode, errorDescription) => {
    console.error(`[Electron] companionWindow failed to load (${errorCode}): ${errorDescription}`);
    setTimeout(() => {
      if (companionWindow && !companionWindow.isDestroyed()) {
        companionWindow.loadURL(`${BASE_URL}/widget`);
      }
    }, 1000);
  });

  companionWindow.webContents.on('render-process-gone', (event, details) => {
    console.error('[Electron] companionWindow render-process-gone:', details);
  });

  companionWindow.webContents.on('console-message', (event, level, message, line, sourceId) => {
    console.log(`[Widget Console] ${message} (${sourceId}:${line})`);
  });

  companionWindow.on('closed', () => {
    console.log('[Electron] companionWindow was closed');
    companionWindow = null;
  });

  companionWindow.on('move', () => {
    if (menuWindow && !menuWindow.isDestroyed() && menuWindow.isVisible()) {
      positionMenuWindow();
    }
  });
}

function createMenuWindow() {
  const menuW = 300;
  const menuH = 510;

  menuWindow = new BrowserWindow({
    title: 'ROSY Controls',
    width: menuW,
    height: menuH,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    skipTaskbar: true, // Never show side menu on taskbar
    hasShadow: false,
    maximizable: false,
    minimizable: false,
    fullscreenable: false,
    minWidth: menuW,
    maxWidth: menuW,
    minHeight: menuH,
    maxHeight: menuH,
    show: false,
    icon: ICON_PATH,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      nodeIntegration: false,
      contextIsolation: true,
      backgroundThrottling: true
    }
  });

  menuWindow.setAlwaysOnTop(true, 'screen-saver');
  if (menuWindow.setVisibleOnAllWorkspaces) {
    menuWindow.setVisibleOnAllWorkspaces(true);
  }

  menuWindow.loadURL(`${BASE_URL}/menu`);

  menuWindow.webContents.on('did-fail-load', () => {
    setTimeout(() => {
      if (menuWindow && !menuWindow.isDestroyed()) {
        menuWindow.loadURL(`${BASE_URL}/menu`);
      }
    }, 1000);
  });

  menuWindow.on('close', (e) => {
    if (!isAppQuitting) {
      e.preventDefault();
      menuWindow.hide();
    }
  });

  // Automatically close controls menu when clicked outside (blur) to prevent menu clutter/flicker
  menuWindow.on('blur', () => {
    if (menuWindow && !menuWindow.isDestroyed() && menuWindow.isVisible()) {
      menuWindow.hide();
    }
  });
}

function createSettingsWindow() {
  const primaryDisplay = screen.getPrimaryDisplay();
  const { width: screenW, height: screenH } = primaryDisplay.workAreaSize;

  const settingsW = 1280;
  const settingsH = 850;
  const settingsX = Math.max(20, Math.floor((screenW - settingsW) / 2));
  const settingsY = Math.max(20, Math.floor((screenH - settingsH) / 2));

  settingsWindow = new BrowserWindow({
    title: 'ROSY: Multimodal AI Agent',
    width: settingsW,
    height: settingsH,
    x: settingsX,
    y: settingsY,
    frame: true,
    transparent: false,
    skipTaskbar: false, // Settings window DOES appear on taskbar when open
    resizable: true,
    show: false,
    icon: ICON_PATH,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      nodeIntegration: false,
      contextIsolation: true,
      backgroundThrottling: true
    }
  });

  settingsWindow.loadURL(`${BASE_URL}/`);

  settingsWindow.webContents.on('did-fail-load', () => {
    setTimeout(() => {
      if (settingsWindow && !settingsWindow.isDestroyed()) {
        settingsWindow.loadURL(`${BASE_URL}/`);
      }
    }, 1000);
  });

  // When closing settings, destroy and nullify so its Chromium renderer process completely exits and frees memory
  settingsWindow.on('closed', () => {
    settingsWindow = null;
  });
}

function openSettingsWindow() {
  if (!settingsWindow || settingsWindow.isDestroyed()) {
    createSettingsWindow();
  }
  const curUrl = settingsWindow.webContents.getURL();
  if (!curUrl || curUrl.includes('ERR_') || curUrl === 'about:blank') {
    settingsWindow.loadURL(`${BASE_URL}/`);
  }
  settingsWindow.show();
  settingsWindow.focus();
}

function createTray() {
  try {
    tray = new Tray(ICON_PATH);
    tray.setToolTip('ROSY: Multimodal AI Agent');

    const updateTrayMenu = () => {
      const isCompanionVisible = companionWindow && companionWindow.isVisible();
      const contextMenu = Menu.buildFromTemplate([
        {
          label: 'Open Companion Hub and Settings...',
          click: () => {
            openSettingsWindow();
          }
        },
        { type: 'separator' },
        {
          label: isMicrophoneMuted ? 'Microphone: Muted' : 'Microphone: Live',
          click: () => {
            isMicrophoneMuted = !isMicrophoneMuted;
            if (companionWindow && !companionWindow.isDestroyed()) {
              companionWindow.webContents.executeJavaScript(`
                if (window.toggleMute) {
                  window.toggleMute(${isMicrophoneMuted});
                } else if (typeof isMicMuted !== 'undefined') {
                  isMicMuted = ${isMicrophoneMuted};
                  if (micStream) micStream.getAudioTracks().forEach(t => t.enabled = !${isMicrophoneMuted});
                  if (window.showGlassyPopup) window.showGlassyPopup("${isMicrophoneMuted ? 'Microphone Muted' : 'Microphone Live'}", "MIC", 2000);
                }
              `).catch(() => {});
            }
            updateTrayMenu();
            syncStateToAllWindows();
          }
        },
        {
          label: isStandbyActive ? 'Wake Up' : 'Standby Mode',
          click: () => {
            isStandbyActive = !isStandbyActive;
            if (companionWindow && !companionWindow.isDestroyed()) {
              companionWindow.webContents.executeJavaScript(`
                if (window.toggleStandby) {
                  window.toggleStandby(${isStandbyActive});
                } else if (typeof isStandbyMode !== 'undefined') {
                  isStandbyMode = ${isStandbyActive};
                  if (ws && ws.readyState === WebSocket.OPEN) {
                    ws.send(JSON.stringify({ type: "${isStandbyActive ? 'standby' : 'wake_up'}", active: ${isStandbyActive} }));
                  }
                  if (window.rosyVisualEngine) window.rosyVisualEngine.setState("${isStandbyActive ? 'standby' : 'active'}");
                  if (window.showGlassyPopup) window.showGlassyPopup("${isStandbyActive ? 'Entering Standby' : 'Awake & Listening'}", "STANDBY", 2000);
                }
              `).catch(() => {});
            }
            updateTrayMenu();
            syncStateToAllWindows();
          }
        },
        { type: 'separator' },
        {
          label: isCompanionVisible ? 'Hide Companion (Alt+D+C)' : 'Show Companion (Alt+D+C)',
          click: () => {
            if (companionWindow) {
              if (isCompanionVisible) {
                companionWindow.hide();
                if (menuWindow) menuWindow.hide();
              } else {
                companionWindow.show();
              }
              updateTrayMenu();
            }
          }
        },
        {
          label: 'Exit ROSY (Alt+D+Q)',
          click: () => {
            exitAppCompletely();
          }
        }
      ]);
      tray.setContextMenu(contextMenu);
    };

    updateTrayMenu();

    tray.on('double-click', () => {
      openSettingsWindow();
    });
  } catch (err) {
    console.error('Tray creation note:', err);
  }
}

let lastMenuToggleTime = 0;
function toggleControlsMenuSafely() {
  const now = Date.now();
  if (now - lastMenuToggleTime < 350) return;
  lastMenuToggleTime = now;
  if (!menuWindow || menuWindow.isDestroyed()) return;
  if (menuWindow.isVisible()) {
    menuWindow.hide();
  } else {
    positionMenuWindow();
    menuWindow.show();
    menuWindow.setAlwaysOnTop(true, 'screen-saver');
    menuWindow.focus();
  }
}

// IPC Handlers
ipcMain.on('toggle-controls-menu', () => {
  toggleControlsMenuSafely();
});

ipcMain.on('close-controls-menu', () => {
  if (menuWindow && menuWindow.isVisible()) {
    menuWindow.hide();
  }
});

ipcMain.on('open-settings', () => {
  openSettingsWindow();
});

ipcMain.on('hide-settings', () => {
  if (settingsWindow && !settingsWindow.isDestroyed()) {
    settingsWindow.hide();
  }
});

ipcMain.on('eval-widget-js', (event, code) => {
  if (companionWindow && !companionWindow.isDestroyed()) {
    companionWindow.webContents.executeJavaScript(code).catch(() => {});
  }
});

// Dynamic Mouse Passthrough: Allow clicking background desktop contents around the widget
ipcMain.on('set-ignore-mouse-events', (event, ignore, options) => {
  const win = BrowserWindow.fromWebContents(event.sender);
  if (win && !win.isDestroyed()) {
    win.setIgnoreMouseEvents(Boolean(ignore), options || { forward: true });
  }
});

ipcMain.on('notify-state-update', (event, partial) => {
  if (!partial || typeof partial !== 'object') return;
  if (typeof partial.tint === 'string') currentTint = partial.tint;
  if (typeof partial.adaptiveColor === 'boolean') isAdaptiveColor = partial.adaptiveColor;
  if (typeof partial.isMuted === 'boolean') isMicrophoneMuted = partial.isMuted;
  if (typeof partial.isStandby === 'boolean') isStandbyActive = partial.isStandby;
  if (typeof partial.isCamera === 'boolean') isCameraActive = partial.isCamera;
  if (typeof partial.isScreen === 'boolean') isScreenActive = partial.isScreen;
  syncStateToAllWindows();
});

// Dynamic Companion Sizing with Stable Desktop Anchoring & Clamping
ipcMain.on('set-widget-size', (event, sizePx) => {
  if (companionWindow && !companionWindow.isDestroyed()) {
    const val = Math.max(150, Math.min(400, parseInt(sizePx) || 360));
    currentWidgetSize = val;
    const h = val + 70;
    const [curX, curY] = companionWindow.getPosition();
    const [oldW, oldH] = companionWindow.getSize();

    // Maintain bottom-right anchor so resizing doesn't drift across screen
    let newX = curX + (oldW - val);
    let newY = curY + (oldH - h);

    const display = screen.getDisplayNearestPoint({ x: newX, y: newY });
    const { x: areaX, y: areaY, width: areaW, height: areaH } = display.workArea;

    newX = Math.max(areaX, Math.min(areaX + areaW - val, newX));
    newY = Math.max(areaY, Math.min(areaY + areaH - h, newY));

    companionWindow.setMinimumSize(val, h);
    companionWindow.setMaximumSize(val, h);
    companionWindow.setBounds({ x: newX, y: newY, width: val, height: h });
    companionWindow.webContents.executeJavaScript(`
      if (window.rosyVisualEngine && window.rosyVisualEngine.setScale) {
        window.rosyVisualEngine.setScale(${val});
      }
      window.currentWidgetSize = ${val};
      if (typeof updatePopupPosition === 'function') updatePopupPosition();
    `).catch(() => {});
    positionMenuWindow();
  }
});

// Synchronize Current State into Side Menu
ipcMain.handle('get-companion-state', async () => {
  if (companionWindow && !companionWindow.isDestroyed()) {
    try {
      const state = await companionWindow.webContents.executeJavaScript(`
        ({
          frost: window.rosyState ? (window.rosyState.frost > 0.5 ? 'hard' : 'smooth') : 'smooth',
          tint: window.rosyState ? window.rosyState.tint : '#38bdf8',
          adaptiveColor: window.rosyState ? Boolean(window.rosyState.adaptiveColor) : true,
          size: window.currentWidgetSize || ${currentWidgetSize},
          isMuted: typeof isMicMuted !== 'undefined' ? isMicMuted : false,
          isStandby: typeof isStandbyMode !== 'undefined' ? isStandbyMode : ${isStandbyActive},
          isCamera: typeof isCameraActive !== 'undefined' ? isCameraActive : ${isCameraActive},
          isScreen: typeof isScreenActive !== 'undefined' ? isScreenActive : ${isScreenActive}
        })
      `);
      if (typeof state.isStandby !== 'undefined') isStandbyActive = state.isStandby;
      if (typeof state.isCamera !== 'undefined') isCameraActive = state.isCamera;
      if (typeof state.isScreen !== 'undefined') isScreenActive = state.isScreen;
      return state;
    } catch (_) {}
  }
  return {
    frost: 'smooth',
    size: currentWidgetSize,
    isMuted: isMicrophoneMuted,
    isStandby: isStandbyActive,
    isCamera: isCameraActive,
    isScreen: isScreenActive
  };
});

ipcMain.on('move-window-by', (event, { dx, dy }) => {
  if (companionWindow && !companionWindow.isDestroyed()) {
    const [x, y] = companionWindow.getPosition();
    const [w, h] = companionWindow.getSize();

    const targetX = x + parseInt(dx);
    const targetY = y + parseInt(dy);
    const display = screen.getDisplayNearestPoint({ x: targetX, y: targetY });
    const { x: areaX, y: areaY, width: areaW, height: areaH } = display.workArea;

    // Strict boundary clamping: ROSY can never be dragged behind screen edges or taskbar
    const clampedX = Math.max(areaX, Math.min(areaX + areaW - w, targetX));
    const clampedY = Math.max(areaY, Math.min(areaY + areaH - h, targetY));

    companionWindow.setPosition(clampedX, clampedY);
    companionWindow.webContents.executeJavaScript(`
      if (typeof updatePopupPosition === 'function') updatePopupPosition();
    `).catch(() => {});
  }
});

ipcMain.on('start-drag', () => {
  // Handled natively by Chromium -webkit-app-region: drag
});

ipcMain.handle('toggle-camera', async () => {
  if (companionWindow && !companionWindow.isDestroyed()) {
    try {
      const res = await companionWindow.webContents.executeJavaScript(`
        window.toggleCamera ? window.toggleCamera() : false;
      `);
      isCameraActive = Boolean(res);
    } catch (e) {
      console.error('Camera toggle error:', e);
    }
  }
  syncStateToAllWindows();
  return isCameraActive;
});

ipcMain.handle('toggle-screen', async () => {
  if (companionWindow && !companionWindow.isDestroyed()) {
    try {
      const res = await companionWindow.webContents.executeJavaScript(`
        window.toggleScreen ? window.toggleScreen() : false;
      `);
      isScreenActive = Boolean(res);
    } catch (e) {
      console.error('Screen toggle error:', e);
    }
  }
  syncStateToAllWindows();
  return isScreenActive;
});

ipcMain.handle('toggle-mute', async () => {
  if (companionWindow && !companionWindow.isDestroyed()) {
    try {
      const res = await companionWindow.webContents.executeJavaScript(`
        window.toggleMute ? window.toggleMute() : false;
      `);
      isMicrophoneMuted = Boolean(res);
    } catch (e) {
      console.error('Mute toggle error:', e);
    }
  }
  syncStateToAllWindows();
  return isMicrophoneMuted;
});

ipcMain.handle('toggle-standby', async () => {
  if (companionWindow && !companionWindow.isDestroyed()) {
    try {
      const res = await companionWindow.webContents.executeJavaScript(`
        window.toggleStandby ? window.toggleStandby() : false;
      `);
      isStandbyActive = Boolean(res);
    } catch (e) {
      console.error('Standby toggle error:', e);
    }
  }
  syncStateToAllWindows();
  return isStandbyActive;
});

ipcMain.on('companion-state-updated', (event, state) => {
  if (state) {
    if (typeof state.isCamera !== 'undefined') isCameraActive = Boolean(state.isCamera);
    if (typeof state.isScreen !== 'undefined') isScreenActive = Boolean(state.isScreen);
    if (typeof state.isStandby !== 'undefined') isStandbyActive = Boolean(state.isStandby);
    if (typeof state.isMuted !== 'undefined') isMicrophoneMuted = Boolean(state.isMuted);
    if (typeof state.size !== 'undefined') currentWidgetSize = Number(state.size);
    syncStateToAllWindows();
  }
});

ipcMain.on('exit-app', () => {
  exitAppCompletely();
});

ipcMain.handle('get-window-position', () => {
  if (companionWindow && !companionWindow.isDestroyed()) {
    const [x, y] = companionWindow.getPosition();
    const [w, h] = companionWindow.getSize();
    const primary = screen.getPrimaryDisplay();
    return {
      x, y, width: w, height: h,
      screen_width: primary.workAreaSize.width,
      screen_height: primary.workAreaSize.height
    };
  }
  return { x: 0, y: 0, width: 390, height: 430, screen_width: 1920, screen_height: 1080 };
});

// Wait for Backend Readiness
function waitForBackend(url, timeoutMs = 15000) {
  return new Promise((resolve, reject) => {
    const startTime = Date.now();
    const check = () => {
      http.get(`${url}/api/health`, (res) => {
        if (res.statusCode === 200) {
          resolve(true);
        } else if (Date.now() - startTime < timeoutMs) {
          setTimeout(check, 250);
        } else {
          reject(new Error('Backend timeout'));
        }
      }).on('error', () => {
        if (Date.now() - startTime < timeoutMs) {
          setTimeout(check, 250);
        } else {
          reject(new Error('Backend connection failed'));
        }
      });
    };
    check();
  });
}

app.whenReady().then(async () => {
  // Grant media and screen capture permissions seamlessly
  if (session && session.defaultSession) {
    session.defaultSession.setPermissionRequestHandler((webContents, permission, callback) => {
      callback(true);
    });
    session.defaultSession.setPermissionCheckHandler((webContents, permission) => {
      return true;
    });
    if (session.defaultSession.setDisplayMediaRequestHandler) {
      session.defaultSession.setDisplayMediaRequestHandler((request, callback) => {
        desktopCapturer.getSources({ types: ['screen'] }).then((sources) => {
          if (sources && sources.length > 0) {
            callback({ video: sources[0] });
          } else {
            callback({});
          }
        }).catch((e) => {
          console.error('Screen capture request error:', e);
          callback({});
        });
      });
    }
  }

  try {
    await waitForBackend(BASE_URL);
  } catch (e) {
    console.log('Backend readiness wait note:', e.message);
  }

  let needsOnboarding = false;
  try {
    const res = await fetch(`${BASE_URL}/api/onboarding/status`);
    if (res.ok) {
      const status = await res.json();
      needsOnboarding = !status.onboarding_complete;
    }
  } catch (_) {}

  const launchDesktopCompanion = () => {
    createCompanionWindow();
    createMenuWindow();
    // Lazy-load Settings Window: do NOT spawn Settings on launch to save ~80MB RAM & eliminate child processes
    createTray();
  };

  if (needsOnboarding) {
    let onboardingWin = new BrowserWindow({
      width: 680,
      height: 620,
      resizable: false,
      frame: true,
      autoHideMenuBar: true,
      backgroundColor: '#070b14',
      title: 'ROSY Setup & Permissions',
      icon: getIconPath(),
      webPreferences: {
        preload: path.join(__dirname, 'preload.js'),
        contextIsolation: true,
        nodeIntegration: false,
      },
    });
    onboardingWin.loadURL(`${BASE_URL}/onboarding.html`);
    ipcMain.once('onboarding-completed', () => {
      if (onboardingWin && !onboardingWin.isDestroyed()) {
        onboardingWin.close();
      }
      onboardingWin = null;
      launchDesktopCompanion();
    });
  } else {
    launchDesktopCompanion();
  }

  // Register Global Hotkeys (Alt + X, Alt + Shift + Space, Alt + D + C, Alt + D + Q)
  const triggerOpenRosy = () => {
    if (companionWindow && !companionWindow.isDestroyed()) {
      companionWindow.webContents.executeJavaScript(`
        if (typeof isStandbyMode !== 'undefined' && isStandbyMode && window.triggerWakeUp) {
          window.triggerWakeUp();
        }
      `).catch(() => {});
    }
    if (settingsWindow && !settingsWindow.isDestroyed() && settingsWindow.isVisible()) {
      settingsWindow.hide();
    } else {
      openSettingsWindow();
    }
  };

  try { globalShortcut.register('Alt+X+Space', triggerOpenRosy); } catch (_) {}
  try { globalShortcut.register('Alt+X', triggerOpenRosy); } catch (_) {}
  try { globalShortcut.register('Alt+Shift+Space', triggerOpenRosy); } catch (_) {}

  globalShortcut.register('Alt+D+C', () => {
    if (companionWindow) {
      if (companionWindow.isVisible()) {
        companionWindow.hide();
        if (menuWindow) menuWindow.hide();
      } else {
        companionWindow.show();
      }
    }
  });

  globalShortcut.register('Alt+D+Q', () => {
    exitAppCompletely();
  });
});

app.on('before-quit', () => {
  isAppQuitting = true;
  if (tray && !tray.isDestroyed()) {
    try { tray.destroy(); tray = null; } catch (_) {}
  }
});

app.on('will-quit', () => {
  globalShortcut.unregisterAll();
});
