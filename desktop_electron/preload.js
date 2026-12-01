const { contextBridge, ipcRenderer } = require('electron');

const api = {
  toggle_controls_menu: () => ipcRenderer.send('toggle-controls-menu'),
  close_controls_menu: () => ipcRenderer.send('close-controls-menu'),
  show_context_menu: () => ipcRenderer.send('toggle-controls-menu'),
  open_settings: () => ipcRenderer.send('open-settings'),
  hide_settings: () => ipcRenderer.send('hide-settings'),
  toggle_camera: () => ipcRenderer.invoke('toggle-camera'),
  toggle_screen: () => ipcRenderer.invoke('toggle-screen'),
  toggle_mute: () => ipcRenderer.invoke('toggle-mute'),
  toggle_standby: () => ipcRenderer.invoke('toggle-standby'),
  set_widget_size: (size) => ipcRenderer.send('set-widget-size', size),
  get_companion_state: () => ipcRenderer.invoke('get-companion-state'),
  eval_widget_js: (code) => ipcRenderer.send('eval-widget-js', code),
  move_window_by: (dx, dy) => ipcRenderer.send('move-window-by', { dx, dy }),
  set_ignore_mouse_events: (ignore, options) => ipcRenderer.send('set-ignore-mouse-events', ignore, options),
  start_drag: () => ipcRenderer.send('start-drag'),
  exit_app: () => ipcRenderer.send('exit-app'),
  get_window_position: () => ipcRenderer.invoke('get-window-position'),
  notify_state_update: (state) => ipcRenderer.send('companion-state-updated', state),
  completeOnboarding: () => ipcRenderer.send('onboarding-completed'),
  on_state_sync: (callback) => {
    ipcRenderer.on('companion-state-sync', (_, s) => callback(s));
  },
};

// Electron IPC bridge
contextBridge.exposeInMainWorld('electronAPI', api);
