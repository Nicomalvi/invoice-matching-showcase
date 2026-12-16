// A tiny store: one state object, replaced (never edited) on every change.
// Views subscribe and redraw when it changes.

export function createStore({ initialState, storage }) {
  const saved = storage.load();
  let state = saved && saved.version === initialState().version ? saved : initialState();
  const listeners = new Set();

  const notify = () => listeners.forEach((listener) => listener(state));

  return {
    getState: () => state,

    /** change receives the current state and returns the next one. */
    update(change) {
      state = change(state);
      storage.save(state);
      notify();
    },

    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },

    reset() {
      storage.clear();
      state = initialState();
      notify();
    },
  };
}
