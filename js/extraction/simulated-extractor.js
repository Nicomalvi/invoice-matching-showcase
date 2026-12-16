// Stand-in for the model. The original app sends each page as an image to a GPT model on
// Azure OpenAI and validates the JSON it returns. Here the replies are
// prepared by hand for the sample documents in data/invoices, in the same format, so the page
// needs no server and no API key.
//
// Any extractor has the same shape: { name, extract(sample) -> Promise<{ documentType, invoice }> }.
// See api-extractor.js for a drop-in version that calls a backend.

export function createSimulatedExtractor({ delayMs = 900 } = {}) {
  return {
    name: 'Prepared replies',
    async extract(sample) {
      await new Promise((resolve) => setTimeout(resolve, delayMs));
      const { document_type: documentType, invoice } = sample.extraction;
      return { documentType, invoice: invoice ? structuredClone(invoice) : null };
    },
  };
}
