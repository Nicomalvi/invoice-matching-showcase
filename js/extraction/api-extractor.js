// Not used by the static page: shows how the simulated extractor would be swapped for a real one.
// Pass it to createIntakeService instead of the simulated extractor (see js/main.js).
// The API key stays on the server: the browser only talks to your own backend.

export function createApiExtractor({ endpoint }) {
  return {
    name: 'Backend extraction',
    async extract(sample) {
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_name: sample.file_name }),
      });
      if (!response.ok) throw new Error(`Extraction failed (${response.status})`);
      const reply = await response.json();
      return { documentType: reply.document_type, invoice: reply.invoice };
    },
  };
}
