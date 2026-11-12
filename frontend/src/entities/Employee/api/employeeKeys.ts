export const employeeKeys = {
  all: ['employees'] as const,
  searches: () => [...employeeKeys.all, 'search'] as const,
  search: (searchFio: string) => [...employeeKeys.searches(), searchFio] as const,
};
