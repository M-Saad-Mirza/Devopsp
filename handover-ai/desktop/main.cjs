'use strict';

const { app, BrowserWindow, dialog, session } = require('electron');

const selectedPort = Number(process.env.HANDOVER_PORT || '8000');
if (!Number.isInteger(selectedPort) || selectedPort < 1024 || selectedPort > 65535) {
  throw new Error('HANDOVER_PORT must be a valid local port from 1024 to 65535.');
}
const appOrigin = `http://127.0.0.1:${selectedPort}`;
let mainWindow;

function isAppNavigation(value) {
  try {
    const url = new URL(value);
    return url.origin === appOrigin && (url.pathname === '/' || url.pathname === '/index.html');
  } catch {
    return false;
  }
}

async function ensureBackend() {
  try {
    const response = await fetch(`${appOrigin}/api/health`, { signal: AbortSignal.timeout(5000) });
    if (!response.ok) return false;
    const result = await response.json();
    return result.status === 'ok';
  } catch {
    return false;
  }
}

async function createWindow() {
  if (!(await ensureBackend())) {
    dialog.showErrorBox('Start Handover AI first',
      'The local application server is not ready. Open the project folder and run start.ps1, then reopen this desktop app. Check PostgreSQL if startup fails.');
    app.quit();
    return;
  }

  mainWindow = new BrowserWindow({
    title: 'Handover AI',
    width: 1440,
    height: 940,
    minWidth: 940,
    minHeight: 660,
    backgroundColor: '#f7f8fc',
    show: false,
    autoHideMenuBar: true,
    webPreferences: {
      nodeIntegration: false,
      nodeIntegrationInWorker: false,
      nodeIntegrationInSubFrames: false,
      contextIsolation: true,
      sandbox: true,
      webSecurity: true,
      allowRunningInsecureContent: false,
      devTools: !app.isPackaged,
      spellcheck: false,
      partition: 'handover-session',
    },
  });
  mainWindow.removeMenu();
  mainWindow.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  mainWindow.webContents.on('will-navigate', (event, url) => {
    if (!isAppNavigation(url)) event.preventDefault();
  });
  mainWindow.webContents.on('will-attach-webview', event => event.preventDefault());
  mainWindow.webContents.on('will-redirect', (event, url) => {
    if (!isAppNavigation(url)) event.preventDefault();
  });
  mainWindow.once('ready-to-show', () => mainWindow.show());
  mainWindow.on('closed', () => { mainWindow = null; });
  await mainWindow.loadURL(appOrigin);
}

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });
  app.whenReady().then(async () => {
    const rendererSession = session.fromPartition('handover-session');
    rendererSession.setPermissionRequestHandler((_contents, _permission, callback) => callback(false));
    rendererSession.setPermissionCheckHandler(() => false);
    rendererSession.on('will-download', event => event.preventDefault());
    rendererSession.webRequest.onBeforeRequest((details, callback) => {
      // No remote pages, trackers, model APIs, or scripts are loaded by the renderer.
      const permitted = details.url.startsWith(`${appOrigin}/`) || details.url.startsWith('data:') || details.url.startsWith('blob:');
      callback({ cancel: !permitted });
    });
    rendererSession.webRequest.onHeadersReceived((details, callback) => {
      callback({
        responseHeaders: {
          ...details.responseHeaders,
          'Content-Security-Policy': ["default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; object-src 'none'; frame-src 'none'; base-uri 'none'"],
        },
      });
    });
    await createWindow();
  }).catch(error => {
    dialog.showErrorBox('Handover AI could not open', error.message);
    app.quit();
  });
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) void createWindow();
  });
  app.on('window-all-closed', () => app.quit());
}
