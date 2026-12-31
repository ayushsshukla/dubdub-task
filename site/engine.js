// Talks to the Python engine, which runs in a worker so the page stays smooth.
let worker, busy;

export function stopEngine() {
  worker?.terminate();
  worker = undefined;
  busy?.({ stopped: true });
  busy = undefined;
}

export function runEngine(job, options, onEvent) {
  if (busy) stopEngine();
  worker ||= new Worker("worker.js", { type: "module" });
  return new Promise((resolve, reject) => {
    busy = resolve;
    worker.onmessage = ({ data }) => {
      if (data.type === "done") resolve({ stopped: false });
      else if (data.type === "error") reject(new Error(data.text));
      else return onEvent(data);
      busy = undefined;
    };
    worker.onerror = (e) => {
      busy = undefined;
      worker = undefined;
      reject(new Error(e.message || "The engine could not start. Check your connection and try again."));
    };
    worker.postMessage({ job, options });
  });
}
