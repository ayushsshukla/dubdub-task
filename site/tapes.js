// Recordings of real runs: kept on this device, or shipped with the site as files.
const KEY = "crossloop-recordings";
const KEEP = 5;

export function savedTapes() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || [];
  } catch {
    return [];
  }
}

export function saveTape(tape) {
  const tapes = [tape, ...savedTapes()].slice(0, KEEP);
  try {
    localStorage.setItem(KEY, JSON.stringify(tapes));
    return true;
  } catch {
    return false; // storage is full or blocked; the file can still be saved
  }
}

export const isTape = (t) => t?.kind === "crossloop-recording" && Array.isArray(t.events);

export function tapeName(tape) {
  const made = new Date(tape.made).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
  return `Made ${made}`;
}

export function tapeLength(tape) {
  const minutes = Math.floor(tape.seconds / 60);
  return minutes ? `${minutes} min ${tape.seconds % 60} s` : `${tape.seconds} s`;
}

// Same events, same order. Only the gaps between them are changed.
const GAPS = { message: 650, stage: 900, search: 350, grid: 700, puzzle: 1100 };
export async function playTape(tape, onEvent, stopped) {
  for (const event of tape.events) {
    if (!GAPS[event.type]) continue;
    if (stopped()) return false;
    onEvent(event);
    const gap = event.type === "message" && !event.asking ? 1100 : GAPS[event.type];
    await new Promise((done) => setTimeout(done, gap));
  }
  return !stopped();
}
