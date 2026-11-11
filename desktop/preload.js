const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('wb', {
  chooseFile: (opts) => ipcRenderer.invoke('wb:choose-file', opts),
  runBatch: (payload) => ipcRenderer.invoke('wb:run-batch', payload),
  runBatchCountry: (payload) => ipcRenderer.invoke('wb:run-batch-country', payload),
  runReports: (payload) => ipcRenderer.invoke('wb:run-reports', payload),
  kill: () => ipcRenderer.send('wb:kill'),
  onProcData: (cb) => {
    const listener = (_e, msg) => cb(msg);
    ipcRenderer.on('wb:proc-data', listener);
    return () => ipcRenderer.off('wb:proc-data', listener);
  },
  getEnv: (key) => ipcRenderer.invoke('wb:get-env', key),
  setEnv: (pairs) => ipcRenderer.invoke('wb:set-env', pairs),
});
