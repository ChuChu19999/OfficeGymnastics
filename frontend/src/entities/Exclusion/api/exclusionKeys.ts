import type { ExclusionListFilters } from './exclusions';

export const exclusionKeys = {
  all: ['exclusions'] as const,
  lists: () => [...exclusionKeys.all, 'list'] as const,
  list: (filters?: ExclusionListFilters) => [...exclusionKeys.lists(), filters ?? null] as const,
};
