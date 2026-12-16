// The rubber stamp that shows an invoice's status. Sizes: "small" for lists, "large" for headers.
import { html } from '../dom.js';
import { statusLabel, statusTone } from '../format.js';

export const stamp = (status, size = 'small') =>
  html`<span class="stamp stamp--${statusTone(status)} stamp--${size}">${statusLabel(status)}</span>`;
