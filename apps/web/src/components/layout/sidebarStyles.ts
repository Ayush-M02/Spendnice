/** Shared by the sidebar's links and the account menu placed in it. */
export const sidebarItemClass =
  'flex min-h-11 w-full items-center gap-3 rounded-pill px-3.5 font-medium text-ink-2 hover:bg-hover aria-[current=page]:bg-brand-weak aria-[current=page]:font-semibold aria-[current=page]:text-brand';

/** Hidden from sight, but not from screen readers, while only icons show. */
export const sidebarLabelClass = 'sr-only lg:group-data-[collapsed=false]/sidebar:not-sr-only';

/** The square beside each label that holds its icon or the avatar. */
export const sidebarIconClass =
  'relative -mx-1.5 grid size-8 shrink-0 place-items-center [&>svg]:size-5';
