/**
 * Classes for a table that turns into a list of small cards on phones, each cell labelled
 * by its `data-label`.
 */
export const stackedTableClass = 'w-full border-collapse text-left max-md:block';
export const stackedHeadClass = 'text-small text-ink-2 max-md:hidden';
export const stackedBodyClass = 'max-md:flex max-md:flex-col max-md:gap-3';
export const stackedRowClass =
  'border-b border-line max-md:flex max-md:flex-col max-md:rounded-md max-md:border max-md:p-3';
export const stackedCellClass =
  'py-3 pr-3 align-middle max-md:flex max-md:items-center max-md:justify-between max-md:gap-3 max-md:py-1 max-md:pr-0 max-md:before:text-small max-md:before:text-ink-2 max-md:before:content-[attr(data-label)]';
/** The cell of a row's buttons, at its end. */
export const stackedActionsClass =
  'py-2 text-right whitespace-nowrap max-md:flex max-md:justify-end';

/**
 * The same, for a wide table that turns into cards whenever its own box is narrower than
 * 48rem, wherever it sits. An ancestor needs the `@container` class.
 */
export const narrowStacked = {
  table: 'w-full border-collapse text-left @max-3xl:block',
  head: 'text-small text-ink-2 @max-3xl:hidden',
  body: '@max-3xl:flex @max-3xl:flex-col @max-3xl:gap-3',
  row: 'border-b border-line @max-3xl:flex @max-3xl:flex-col @max-3xl:rounded-md @max-3xl:border @max-3xl:p-3',
  cell: 'py-3 pr-3 align-middle @max-3xl:flex @max-3xl:items-center @max-3xl:justify-between @max-3xl:gap-3 @max-3xl:py-1 @max-3xl:pr-0 @max-3xl:before:text-small @max-3xl:before:text-ink-2 @max-3xl:before:content-[attr(data-label)]',
  actions: 'py-2 text-right whitespace-nowrap @max-3xl:flex @max-3xl:justify-end',
} as const;
