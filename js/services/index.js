// Builds every service from its dependencies. To swap a piece (another extractor, another
// storage), change it here or in main.js; nothing else needs to know.
import { createIntakeService } from './intake-service.js';
import { createReviewService } from './review-service.js';
import { createSettingsService } from './settings-service.js';

export function createServices({ store, reference, extractor }) {
  return {
    intake: createIntakeService({ store, reference, extractor }),
    review: createReviewService({ store, reference }),
    settings: createSettingsService({ store }),
  };
}
