const { app, BrowserWindow, shell, dialog, ipcMain } = require('electron');
const path = require('path');
const fs = require('fs');
const { spawn } = require('child_process');
require('dotenv').config({ path: path.join(__dirname, '..', '.env') });

let mainWindow;

function venvBin() {
  const base = path.join(__dirname, '.venv');
  return process.platform === 'win32' ? path.join(base, 'Scripts') : path.join(base, 'bin');
}
function execPath(name) {
  const bin = venvBin();
  const exe = process.platform === 'win32' ? `${name}.exe` : name;
  return path.join(bin, exe);
}
function ensureDir(p) { try { fs.mkdirSync(p, { recursive: true }); } catch {} }
function logToRenderer(msg, kind = 'stdout') {
  if (mainWindow?.webContents) mainWindow.webContents.send('wb:proc-data', { type: kind, chunk: String(msg) });
}

const ENV_PATH = path.join(__dirname, '..', '.env');

function readDotEnv() {
  try {
    if (!fs.existsSync(ENV_PATH)) return {};
    const text = fs.readFileSync(ENV_PATH, 'utf8');
    const out = {};
    for (const line of text.split(/\r?\n/)) {
      const m = line.match(/^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$/);
      if (m) {
        let v = m[2];
        if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) v = v.slice(1,-1);
        out[m[1]] = v;
      }
    }
    return out;
  } catch { return {}; }
}

function writeDotEnv(pairs) {
  const current = readDotEnv();
  Object.assign(current, pairs);
  const lines = Object.entries(current).map(([k,v]) => `${k}=${/[\s#"'=]/.test(v) ? JSON.stringify(v) : v}`);
  fs.writeFileSync(ENV_PATH, lines.join('\n') + '\n', 'utf8');
  for (const [k,v] of Object.entries(pairs)) process.env[k] = v; // важнo: дети унаследуют
}

function runExec(execName, argsArray, opts, onData) {
  const exe = execPath(execName);
  const cwd = path.join(__dirname, '..');
  ensureDir(path.join(cwd, 'out'));
  ensureDir(path.join(cwd, 'debug'));

  logToRenderer(`$ ${exe} ${argsArray.join(' ')}\n(cwd=${cwd})`);
  const env = { ...process.env, PYTHONUNBUFFERED: '1', DEBUG: 'pw:api' };
  if (env.GOOGLE_API_KEY && !env.GEMINI_API_KEY) env.GEMINI_API_KEY = env.GOOGLE_API_KEY;
  if (env.GEMINI_API_KEY && !env.GOOGLE_API_KEY) env.GOOGLE_API_KEY = env.GEMINI_API_KEY;

  const child = spawn(exe, argsArray, { cwd, env });
  let stopTail = () => {};

  if (opts?.logFile) {
    let pos = 0;
    const file = path.isAbsolute(opts.logFile) ? opts.logFile : path.join(cwd, opts.logFile);
    if (!fs.existsSync(file)) { try { ensureDir(path.dirname(file)); fs.writeFileSync(file, ''); } catch {} }
    else { try { pos = fs.statSync(file).size; } catch {} }

    const dir = path.dirname(file);
    const onChunk = (chunk) => onData({ type: 'stdout', chunk });
    const readNew = () => {
      fs.stat(file, (err, st) => {
        if (err || !st || st.size <= pos) return;
        const s = fs.createReadStream(file, { encoding: 'utf8', start: pos, end: st.size });
        s.on('data', onChunk);
        s.on('end', () => { pos = st.size; });
      });
    };
    const watcher = fs.watch(dir, { persistent: true }, (evt, fname) => {
      if (fname && path.join(dir, fname) === file) readNew();
    });
    readNew();
    stopTail = () => { try { watcher.close(); } catch {} };
  }

  child.on('error', (err) => onData({ type: 'stderr', chunk: `[spawn error] ${err?.message || err}\n` }));
  child.stdout.on('data', (d) => onData({ type: 'stdout', chunk: d.toString() }));
  child.stderr.on('data', (d) => onData({ type: 'stderr', chunk: d.toString() }));
  child.on('close', (code) => {
    stopTail();
    onData({ type: 'stdout', chunk: `\n[exit] code=${code}\n` });
    onData({ type: 'exit', code });
  });

  return child;
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 840,
    backgroundColor: '#0a0a0a',
    titleBarStyle: 'hiddenInset',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true
    }
  });
  mainWindow.loadFile(path.join(__dirname, 'renderer', 'index.html'));
  mainWindow.on('closed', () => (mainWindow = null));
}
app.whenReady().then(createWindow);
app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });
app.on('activate', () => { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });

ipcMain.handle('wb:choose-file', async (_evt, { multi = false } = {}) => {
  const res = await dialog.showOpenDialog(mainWindow, {
    properties: [multi ? 'multiSelections' : 'openFile'],
    filters: [{ name: 'Excel', extensions: ['xlsx', 'xls'] }]
  });
  if (res.canceled) return multi ? [] : res.filePaths[0] ?? null;
  return multi ? res.filePaths : res.filePaths[0];
});

ipcMain.handle('wb:run-batch', async (_evt, payload) => {
  const args = [
    '--excel', payload.excel,
    '--column', payload.column || 'brand',
    '--samples', String(payload.samples ?? 5),
    '--xlsx-out', payload.xlsxOut || 'wb_summary_wb_agent_1_fix.xlsx',
    '--output', 'json',
    '--out-file', payload.outFile || 'wb_batch_1_fix.json',
    '--artifacts-dir', payload.artifactsDir || 'debug',
    '--dump', payload.dump || 'unknown',
    '--log-file', payload.logFile || 'wb_batch_1_fix.log',
    ...(payload.headless ? ['--headless'] : []),
    ...(payload.sheet ? ['--sheet', payload.sheet] : ['--sheet', 'Лист1'])
  ];
  const logFile = payload.logFile || 'wb_batch_1_fix.log';

  return new Promise((resolve) => {
    const child = runExec('wb-batch', args, { logFile }, (msg) => {
      mainWindow?.webContents.send('wb:proc-data', msg);
      if (msg.type === 'exit') resolve({ code: msg.code });
    });
    ipcMain.once('wb:kill', () => child.kill('SIGTERM'));
  });
});

ipcMain.handle('wb:run-batch-country', async (_evt, payload) => {
  const args = [
    '--excel', payload.excel,
    '--column', payload.column || 'brand',
    '--samples', String(payload.samples ?? 5),
    '--xlsx-out', payload.xlsxOut || 'wb_summary_country.xlsx',
    '--output', 'json',
    '--out-file', payload.outFile || 'wb_batch_country_logs.json',
    '--artifacts-dir', payload.artifactsDir || 'debug',
    '--dump', payload.dump || 'unknown',
    '--log-file', payload.logFile || 'wb_batch_country_logs.log',
    ...(payload.headless ? ['--headless'] : []),
    ...(payload.sheet ? ['--sheet', payload.sheet] : ['--sheet', 'Лист1'])
  ];
  const logFile = payload.logFile || 'wb_batch_country_logs.log';

  return new Promise((resolve) => {
    const child = runExec('wb-batch-country', args, { logFile }, (msg) => {
      mainWindow?.webContents.send('wb:proc-data', msg);
      if (msg.type === 'exit') resolve({ code: msg.code });
    });
    ipcMain.once('wb:kill', () => child.kill('SIGTERM'));
  });
});

ipcMain.handle('wb:run-reports', async (_evt, payload) => {
  const args = [
    '--file1', payload.xlsxSeller,
    '--file2', payload.xlsxCountry,
    '--out_dir', payload.outDir || 'out',
    '--xlsx_mode', payload.xlsxMode || 'multi_sheet',
    ...(payload.opinionMode === false ? [] : ['--opinion_mode'])
  ];
  const logFile = payload.logFile || 'out/reports_cli.log';

  return new Promise((resolve) => {
    const child = runExec('wb-brand-reports', args, { logFile }, (msg) => {
      mainWindow?.webContents.send('wb:proc-data', msg);
      if (msg.type === 'exit') resolve({ code: msg.code });
    });
    ipcMain.once('wb:kill', () => child.kill('SIGTERM'));
  });
});

ipcMain.on('wb:kill', () => { /* handled per-run promise above */ });

ipcMain.handle('wb:get-env', async (_evt, key) => {
  if (!key) return null;
  const fileEnv = readDotEnv();
  return fileEnv[key] || process.env[key] || null;
});
ipcMain.handle('wb:set-env', async (_evt, pairs) => {
  if (!pairs || typeof pairs !== 'object') return false;
  const out = { ...pairs };
  if (out.GOOGLE_API_KEY && !out.GEMINI_API_KEY) out.GEMINI_API_KEY = out.GOOGLE_API_KEY;
  if (out.GEMINI_API_KEY && !out.GOOGLE_API_KEY) out.GOOGLE_API_KEY = out.GEMINI_API_KEY;
  writeDotEnv(out);
  logToRenderer(`[env] updated: ${Object.keys(out).join(', ')}\n`);
  return true;
});