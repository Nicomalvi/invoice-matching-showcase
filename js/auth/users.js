// Demo users. In the original app they come from environment variables and log in with a password;
// here the visitor switches between them freely.
export const USERS = [
  { id: 'ingrid', name: 'Ingrid', role: 'intake' },
  { id: 'ana', name: 'Ana', role: 'analyst' },
  { id: 'marco', name: 'Marco', role: 'manager' },
];

export const findUser = (id) => USERS.find((user) => user.id === id) ?? USERS[0];
