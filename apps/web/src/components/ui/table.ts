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
