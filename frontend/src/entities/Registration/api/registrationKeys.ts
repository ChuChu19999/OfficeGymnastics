import type { RegistrationListParams } from './registrations';

export const registrationKeys = {
  all: ['registrations'] as const,
  lists: () => [...registrationKeys.all, 'list'] as const,
  list: (params: RegistrationListParams) => [...registrationKeys.lists(), params] as const,
};
