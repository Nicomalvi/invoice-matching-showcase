// The two diagrams in "Architecture".
export const ORIGINAL_FLOW = {
  en: [
    { name: 'Browser', detail: 'One HTML page, login per role' },
    { name: 'FastAPI', detail: 'Endpoints and role checks' },
    { name: 'Intake service', detail: 'Register, extract, evaluate' },
    { name: 'AI model', detail: 'Reads the document: Azure OpenAI or a simulated one' },
    { name: 'Rule engine', detail: 'Pure functions' },
    { name: 'PostgreSQL', detail: 'Invoices, evaluations, audit' },
  ],
  es: [
    { name: 'Navegador', detail: 'Una página HTML, login por rol' },
    { name: 'FastAPI', detail: 'Endpoints y control de roles' },
    { name: 'Servicio de recepción', detail: 'Registra, extrae, evalúa' },
    { name: 'Modelo de IA', detail: 'Lee el documento: Azure OpenAI o uno simulado' },
    { name: 'Motor de reglas', detail: 'Funciones puras' },
    { name: 'PostgreSQL', detail: 'Facturas, evaluaciones, auditoría' },
  ],
};

export const PAGE_LAYERS = {
  en: [
    { folder: 'js/domain', role: 'Rule engine, line matcher and one file per rule. No browser code: the tests run it in Node.' },
    { folder: 'js/state', role: 'The store, the storage adapters and the append-only audit log.' },
    { folder: 'js/services', role: 'Intake, review and settings: what each role may do, written once.' },
    { folder: 'js/extraction', role: 'Interchangeable extractors: prepared replies here, a backend call in production.' },
    { folder: 'js/i18n', role: 'One text file per language, and the t() function that picks the text.' },
    { folder: 'js/ui', role: 'Small components (stamp, match table, timeline), demo views and page sections.' },
    { folder: 'js/content', role: 'The words on this page, kept apart from the code that shows them.' },
  ],
  es: [
    { folder: 'js/domain', role: 'Motor de reglas, comparador de líneas y un archivo por regla. Sin código de navegador: los tests lo corren en Node.' },
    { folder: 'js/state', role: 'El store, los adaptadores de almacenamiento y el registro de auditoría que solo agrega eventos.' },
    { folder: 'js/services', role: 'Recepción, revisión y configuración: lo que puede hacer cada rol, escrito una sola vez.' },
    { folder: 'js/extraction', role: 'Extractores intercambiables: respuestas preparadas acá, una llamada a un backend en producción.' },
    { folder: 'js/i18n', role: 'Un archivo de textos por idioma y la función t() que elige el texto.' },
    { folder: 'js/ui', role: 'Componentes chicos (sello, tabla de control, línea de tiempo), vistas de la demo y secciones.' },
    { folder: 'js/content', role: 'Los textos de esta página, separados del código que los muestra.' },
  ],
};
