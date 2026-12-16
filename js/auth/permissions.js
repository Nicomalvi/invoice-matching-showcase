// What each role may do. Services check these before acting, so the rules live in one place
// and the UI only hides what the services would refuse anyway.

const ANALYST = ['view_all', 'view_audit', 'correct', 're_evaluate', 'decide'];

export const ROLE_CAPABILITIES = {
  intake: ['upload', 'view_own'],
  analyst: ANALYST,
  manager: [...ANALYST, 'resolve_escalation', 'change_final_decision', 'change_parameters'],
};

export const can = (user, capability) => ROLE_CAPABILITIES[user.role]?.includes(capability) ?? false;
