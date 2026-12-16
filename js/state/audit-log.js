// The audit trail. The only write operation is appendEvent: there is no update or delete.
// (In the original app, database triggers also block UPDATE and DELETE on this table.)

export function appendEvent(log, { invoiceId = null, type, actor, details = {} }) {
  const event = Object.freeze({
    id: log.length + 1,
    invoiceId,
    type,
    actor,
    at: new Date().toISOString(),
    details: Object.freeze(structuredClone(details)),
  });
  return [...log, event];
}

export const eventsFor = (log, invoiceId) => log.filter((event) => event.invoiceId === invoiceId);

export function lastEventOfType(log, invoiceId, type) {
  const events = eventsFor(log, invoiceId).filter((event) => event.type === type);
  return events.at(-1) ?? null;
}
