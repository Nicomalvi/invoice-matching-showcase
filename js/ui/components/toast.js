// Short messages after an action ("Approved", or why it was refused).
let region;

export function showToast(message, tone = 'info') {
  if (!region) {
    region = document.createElement('div');
    region.className = 'toasts';
    region.setAttribute('role', 'status');
    region.setAttribute('aria-live', 'polite');
    document.body.append(region);
  }
  const toast = document.createElement('p');
  toast.className = `toast toast--${tone}`;
  toast.textContent = message;
  region.append(toast);
  setTimeout(() => toast.remove(), 4200);
}
