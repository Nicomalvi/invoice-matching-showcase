// The pipeline, in order. Shown in "How it works".
export const STEPS = {
  en: [
    { title: 'Upload', text: 'An intake user uploads a PDF or a photo of a supplier invoice.' },
    { title: 'Read', text: 'A GPT model on Azure OpenAI turns the pages into structured data, line items included. It marks what it cannot read instead of guessing.' },
    { title: 'Match', text: 'Each invoice line is matched to its purchase order line and to the goods actually received.' },
    { title: 'Decide', text: 'Deterministic rules give exactly one outcome: auto-pay, rejected or held for review. The model never decides.' },
    { title: 'Review', text: 'An AP analyst checks held invoices, fixes misread data and decides with a comment. Large approvals go to the manager.' },
  ],
  es: [
    { title: 'Subir', text: 'Un usuario de recepción sube un PDF o una foto de la factura del proveedor.' },
    { title: 'Leer', text: 'Un modelo GPT en Azure OpenAI convierte las páginas en datos estructurados, ítems incluidos. Marca lo que no puede leer en lugar de adivinar.' },
    { title: 'Comparar', text: 'Cada línea de la factura se compara con su línea de la orden de compra y con la mercadería realmente recibida.' },
    { title: 'Decidir', text: 'Reglas deterministas dan un único resultado: pago automático, rechazo o revisión. El modelo nunca decide.' },
    { title: 'Revisar', text: 'Un analista de Cuentas a Pagar revisa las facturas retenidas, corrige datos mal leídos y decide con un comentario. Las aprobaciones grandes van al gerente.' },
  ],
};
