import { lazy, type ComponentType } from 'react';

function createLazyPage<P extends object = object>(
  factory: () => Promise<{ default: ComponentType<P> }>
): ComponentType<P> {
  return lazy(factory);
}

/** Ленивая загрузка именованного экспорта страницы. */
export function lazyNamedPage<P extends object = object>(
  loader: () => Promise<Record<string, ComponentType<P>>>,
  exportName: string
) {
  return createLazyPage(async () => {
    const module = await loader();
    const component = module[exportName];

    if (!component) {
      throw new Error(`Страница "${exportName}" не найдена в public API`);
    }

    return { default: component };
  });
}
