// Talks to the Python engine. Each job has its own worker, so learning can run during making.
const jobs = {};

export function stopEngine(job) {
  jobs[job]?.worker.terminate();
  jobs[job]?.finish?.({ stopped: true });
  delete jobs[job];
}

export function runEngine(job, options, onEvent) {
  if (jobs[job]?.finish) stopEngine(job);
  const mine = (jobs[job] ||= { worker: new Worker("worker.js", { type: "module" }) });
  return new Promise((resolve, reject) => {
    mine.finish = resolve;
    mine.worker.onmessage = ({ data }) => {
      if (data.type === "done") resolve({ stopped: false });
      else if (data.type === "error") reject(new Error(data.text));
      else return onEvent(data);
      mine.finish = undefined;
    };
    mine.worker.onerror = (e) => {
      delete jobs[job];
      reject(new Error(e.message || "The engine could not start. Check your connection and try again."));
    };
    mine.worker.postMessage({ job, options });
  });
}
