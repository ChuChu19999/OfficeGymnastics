export const payloadKeys = {
  all: ['payloads'] as const,
  lists: () => [...payloadKeys.all, 'list'] as const,
  list: () => [...payloadKeys.lists()] as const,
};
