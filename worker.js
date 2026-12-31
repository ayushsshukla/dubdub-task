// Loads Python (Pyodide) and runs crossloop/web.py, the same engine as the command line.
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const ready = (async () => {
  const python = await loadPyodide();
  await python.loadPackage(["numpy", "pydantic", "httpx", "httpcore", "anyio", "idna", "certifi", "h11", "sniffio"]);
  const reply = await fetch("crossloop.zip");
  python.unpackArchive(await reply.arrayBuffer(), "zip");
  return python;
})();

self.onmessage = async ({ data: { job, options } }) => {
  try {
    postMessage({ type: "loading" });
    const python = await ready;
    postMessage({ type: "ready" });
    python.globals.set("job", job);
    python.globals.set("options", JSON.stringify(options));
    python.globals.set("send", (text) => postMessage(JSON.parse(text)));
    python.runPython(`
import json
from crossloop import web
{"simulate": web.simulate, "make": web.make}[job](json.loads(options), lambda e: send(json.dumps(e)))
`);
    postMessage({ type: "done" });
  } catch (e) {
    // The last line of a Python traceback is the part written for people.
    const last = String(e.message || e).trim().split("\n").pop();
    postMessage({ type: "error", text: last.replace(/^[\w.]+(Error|Exception): /, "") });
  }
};
