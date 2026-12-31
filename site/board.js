// Draws a 9x9 grid of cells and knows which cells each word covers.
export const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};

export const cellsOf = (word) =>
  [...word.answer].map((_, i) => {
    const down = word.direction === "down";
    return (word.row - 1 + (down ? i : 0)) * 9 + (word.col - 1 + (down ? 0 : i));
  });

export function drawBoard(rows, { numbers = {}, onTap } = {}) {
  const board = el("div", { className: "board" });
  const cells = [...rows.join("")].map((letter, i) => {
    const filled = letter !== "#";
    const cell = el(filled && onTap ? "button" : "div", { className: filled ? "cell on" : "cell" });
    if (filled) {
      if (numbers[i]) cell.append(el("i", { textContent: numbers[i] }));
      cell.append(el("span"));
      if (onTap) {
        cell.type = "button";
        cell.tabIndex = -1;
        cell.setAttribute("aria-label", `Row ${Math.floor(i / 9) + 1}, column ${(i % 9) + 1}`);
        cell.addEventListener("click", () => onTap(i));
      }
    }
    board.append(cell);
    return cell;
  });
  return { board, cells };
}

export function setLetter(cell, letter) {
  const span = cell.querySelector("span");
  if (span.textContent === letter) return;
  span.textContent = letter;
  cell.classList.remove("pop");
  if (letter) {
    void cell.offsetWidth; // restarts the animation
    cell.classList.add("pop");
  }
}
