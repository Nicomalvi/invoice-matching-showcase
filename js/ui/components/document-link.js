// Link to the file that was uploaded (PDF or image), so it can be compared with what was read.
import { html } from '../dom.js';
import { t } from '../../i18n/i18n.js';

export const DOCUMENTS_URL = './data/invoices';

export const documentLink = (fileName) => html`
  <a class="document-link" href="${DOCUMENTS_URL}/${encodeURIComponent(fileName)}" target="_blank" rel="noopener"
    aria-label="${t('doc.viewFile', { file: fileName })}">${t('doc.view')}</a>`;
