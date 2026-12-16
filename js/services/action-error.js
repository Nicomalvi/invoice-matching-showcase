// Thrown when an action is not allowed. `code` lets the interface show the reason in any
// language (see errors.* in js/i18n); `message` is the English text, used by tests and logs.
export class ActionError extends Error {
  constructor(code, message, vars = {}) {
    super(message);
    this.code = code;
    this.vars = vars;
  }
}

export function requireCapability(can, user, capability, code, message) {
  if (!can(user, capability)) throw new ActionError(code, message);
}
