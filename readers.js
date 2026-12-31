// The three readers, drawn as plain tokens.
export const READERS = {
  sports_fan: {
    name: "Sports fan", color: "#b5d8ee",
    mark: '<path d="M5.5 5.5c4 3.5 4 9.5 0 13M18.5 5.5c-4 3.5-4 9.5 0 13" fill="none" stroke="#12161c" stroke-width="1.8" stroke-linecap="round"/>',
  },
  entertainment_fan: {
    name: "Film and music fan", color: "#f3cd7c",
    mark: '<path d="M12 6l1.7 4.3L18 12l-4.3 1.7L12 18l-1.7-4.3L6 12l4.3-1.7z" fill="#12161c" stroke="#12161c" stroke-linejoin="round"/>',
  },
  current_affairs_fan: {
    name: "Current affairs fan", color: "#4a5d9e",
    mark: '<path d="M7.5 8.5h9M7.5 12h9M7.5 15.5h5" stroke="#fff" stroke-width="2" stroke-linecap="round"/>',
  },
};

export const disc = ({ color, mark }) => `<circle cx="12" cy="12" r="11.5" fill="${color}"/>${mark}`;
export const token = (id) =>
  `<svg class="token" viewBox="0 0 24 24" aria-hidden="true">${disc(READERS[id])}</svg>`;
export const label = (id) => `<span class="reader">${token(id)}${READERS[id].name}</span>`;
