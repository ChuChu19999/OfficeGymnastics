export const exclusionKeys = {
  all: ['exclusions'] as const,
  lists: () => [...exclusionKeys.all, 'list'] as const,
  list: () => [...exclusionKeys.lists()] as const,
};
