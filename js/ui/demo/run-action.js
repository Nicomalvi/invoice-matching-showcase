// Runs a service call from a button: shows the success message, or the reason it was refused.
import { ActionError } from '../../services/action-error.js';
import { showToast } from '../components/toast.js';
import { t } from '../../i18n/i18n.js';

export async function runAction(action, successMessage) {
  try {
    await action();
    if (successMessage) showToast(successMessage, 'ok');
    return true;
  } catch (error) {
    if (!(error instanceof ActionError)) console.error(error);
    const message = error instanceof ActionError ? t(`errors.${error.code}`, error.vars, error.message) : error.message;
    showToast(message, 'error');
    return false;
  }
}
