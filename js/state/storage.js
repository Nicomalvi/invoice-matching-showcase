// Where the demo state is kept between visits. Two interchangeable adapters with the same shape:
//   { load() -> state | null, save(state), clear() }
// The store does not care which one it gets.

export function createLocalStorage(key) {
  return {
    load() {
      try {
        const text = window.localStorage.getItem(key);
        return text ? JSON.parse(text) : null;
      } catch {
        return null; // storage blocked or corrupt: start fresh
      }
    },
    save(state) {
      try { window.localStorage.setItem(key, JSON.stringify(state)); } catch { /* storage full or blocked */ }
    },
    clear() {
      try { window.localStorage.removeItem(key); } catch { /* nothing to clear */ }
    },
  };
}

export function createMemoryStorage() {
  let saved = null;
  return {
    load: () => (saved ? structuredClone(saved) : null),
    save: (state) => { saved = structuredClone(state); },
    clear: () => { saved = null; },
  };
}
