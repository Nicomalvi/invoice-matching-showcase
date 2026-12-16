// Technologies, by layer: the original application and this page.
export const STACK = {
  en: [
    { layer: 'API', original: 'Python 3.12, FastAPI, Uvicorn', page: 'None: everything runs in the browser' },
    { layer: 'Validation', original: 'Pydantic models for model output and API input', page: 'Plain objects with the same fields' },
    { layer: 'Rule engine', original: 'Pure Python functions, Decimal money', page: 'The same rules ported to JavaScript modules, one file per rule' },
    { layer: 'AI extraction', original: 'GPT on Azure OpenAI, or a simulated model that needs no key; PyMuPDF, httpx with retries', page: 'Prepared replies in the format the model returns' },
    { layer: 'Storage', original: 'SQLAlchemy 2 on PostgreSQL (SQLite locally), append-only audit triggers', page: 'An in-browser store saved to localStorage' },
    { layer: 'Auth', original: 'HTTP Basic, roles checked on every endpoint', page: 'A user switcher; the same role checks in the services' },
    { layer: 'Tests', original: '197 pytest tests, on SQLite by default or on PostgreSQL', page: 'node:test suite, plus a test that compares both engines on 800 altered invoices' },
    { layer: 'Languages', original: 'English', page: 'English and Spanish, one text file per language' },
    { layer: 'Delivery', original: 'Render Blueprint with a health check; not deployed now', page: 'Static files; any static host works' },
  ],
  es: [
    { layer: 'API', original: 'Python 3.12, FastAPI, Uvicorn', page: 'No hay: todo corre en el navegador' },
    { layer: 'Validación', original: 'Modelos Pydantic para la salida del modelo y la entrada de la API', page: 'Objetos simples con los mismos campos' },
    { layer: 'Motor de reglas', original: 'Funciones puras en Python, dinero con Decimal', page: 'Las mismas reglas pasadas a módulos JavaScript, un archivo por regla' },
    { layer: 'Extracción con IA', original: 'GPT en Azure OpenAI, o un modelo simulado que no necesita clave; PyMuPDF, httpx con reintentos', page: 'Respuestas preparadas con el formato que devuelve el modelo' },
    { layer: 'Almacenamiento', original: 'SQLAlchemy 2 sobre PostgreSQL (SQLite en local), auditoría protegida con triggers', page: 'Un store en el navegador guardado en localStorage' },
    { layer: 'Autenticación', original: 'HTTP Basic, roles controlados en cada endpoint', page: 'Un selector de usuario; los mismos controles de rol en los servicios' },
    { layer: 'Tests', original: '197 tests de pytest, sobre SQLite por defecto o PostgreSQL', page: 'Suite de node:test, más un test que compara los dos motores con 800 facturas alteradas' },
    { layer: 'Idiomas', original: 'Inglés', page: 'Inglés y español, un archivo de textos por idioma' },
    { layer: 'Publicación', original: 'Render Blueprint con health check; hoy no está desplegado', page: 'Archivos estáticos; sirve cualquier hosting estático' },
  ],
};
