// Classic dedicated worker. Only the packaged CPython program supplies code.
const assets = {"digest":"51787b2d9ff13d06fa74d0e8bf087a92a98450e058bb59c00f2be860fb34b96f","version":"0.29.3"};
const progress = message => self.postMessage({ progress: message });
const hex = bytes => Array.from(new Uint8Array(bytes), n => n.toString(16).padStart(2, '0')).join('');

async function initialize() {
  progress('Loading the analysis engine');
  const indexURL = new URL('./runtime/', self.location.href).href;
  importScripts(indexURL + 'pyodide.js');
  const quiet = () => {};
  const [python, response] = await Promise.all([
    loadPyodide({ indexURL, stdout: quiet, stderr: quiet, packages: [] }),
    fetch('./engine.zip?v=' + assets.digest, {credentials: 'omit', redirect: 'error'})
  ]);
  if (!response.ok || python.version !== assets.version) throw Error('Engine unavailable');
  const bytes = await response.arrayBuffer();
  if (hex(await crypto.subtle.digest('SHA-256', bytes)) !== assets.digest) throw Error('Engine checksum mismatch');
  progress('Preparing file readers and analysis methods');
  python.unpackArchive(new Uint8Array(bytes), 'zip', {extractDir:'/tmp/scholarlens'});
  // Inputs are passed as values across a single, fixed function boundary.
  const dispatch = python.runPython(
    'import sys, os\n' +
    'sys.path.insert(0, "/tmp/scholarlens")\n' +
    'os.environ.update(OPENPYXL_DEFUSEDXML="True", OPENPYXL_LXML="False")\n' +
    'from bridge import create_dispatch\n' +
    'create_dispatch()'
  );
  self.onmessage = ({data: {id, op, payload, buffer}}) => {
    try {
      const result = dispatch(op, JSON.stringify(payload), buffer ? new Uint8Array(buffer) : null);
      self.postMessage({id, ...JSON.parse(result)});
    } catch {
      self.postMessage({id, error: 'Analysis interrupted. Try a smaller table.'});
    }
  };
  self.postMessage({ready: true});
}
initialize().catch(() => self.postMessage({failed: true}));
