import type { PayloadListFilters } from './payloads';

export const payloadKeys = {
  all: ['payloads'] as const,
  lists: () => [...payloadKeys.all, 'list'] as const,
  list: (filters?: PayloadListFilters) => [...payloadKeys.lists(), filters ?? null] as const,
};
