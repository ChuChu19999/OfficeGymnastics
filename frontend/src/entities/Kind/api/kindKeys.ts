export const kindKeys = {
  all: ['kinds'] as const,
  lists: () => [...kindKeys.all, 'list'] as const,
  list: () => [...kindKeys.lists()] as const,
};
