'use client';

import { keepPreviousData } from '@tanstack/react-query';
import {
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Download,
  Paperclip,
  Pencil,
  Search,
  SearchX,
  SlidersHorizontal,
  Trash2,
} from 'lucide-react';
import { useEffect, useId, useRef, useState } from 'react';

import type {
  CategoryDetails,
  PaymentMethod,
  SortOrder,
  Source,
  TransactionDetails,
  TransactionsListParams,
  TransactionType,
} from '@/api';
import {
  exportsTransactionsCsv,
  useTransactionsDelete,
  useTransactionsList,
  useTransactionsRestore,
} from '@/api';
import { CategoryTag } from '@/components/category/CategoryTag';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Chip } from '@/components/ui/Chip';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { SelectField } from '@/components/ui/Select';
import { TextField } from '@/components/ui/TextField';
import { ApiError } from '@/lib/api/errors';
import { useApiMutation } from '@/lib/api/mutation';
import { saveFile } from '@/lib/download';
import { formatCount, formatDate, formatINR } from '@/lib/format';
import { showToast } from '@/lib/toast';
import { useDebounced } from '@/lib/useDebounced';
import { useLeaveApp } from '@/lib/useLeaveApp';

import { useCategories } from './EntryData';
import type { ShowRequest } from './shower';
import { onShowTransactions } from './shower';
import { EditTransactionDialog } from './EditTransactionDialog';
import { PAYMENT_METHOD_LABELS, SOURCE_LABELS, TYPE_LABELS } from './labels';

interface Filters {
  type: TransactionType | '';
  category_id: string;
  payment_method: PaymentMethod | '';
  source: Source | '';
  date_from: string;
  date_to: string;
}

const NO_FILTERS: Filters = {
  type: '',
  category_id: '',
  payment_method: '',
  source: '',
  date_from: '',
  date_to: '',
};

const SORTS: readonly { value: SortOrder; label: string }[] = [
  { value: 'newest', label: 'Newest first' },
  { value: 'oldest', label: 'Oldest first' },
  { value: 'largest', label: 'Largest amount' },
  { value: 'smallest', label: 'Smallest amount' },
];

const SEARCH_AFTER_MS = 300;

const AMOUNT_COLOURS: Record<TransactionType, string> = {
  income: 'text-income',
  expense: 'text-expense',
  transfer: 'text-transfer',
};

interface TransactionsCardProps {
  /** How many there are in all, shown beside the title. */
  recorded?: number;
  /** The period shown, once Wallet View has one (M3). Without it, every transaction. */
  dateFrom?: string;
  dateTo?: string;
}

/** Search, filter, page through, edit, delete and export transactions (PRODUCT_SPEC §4.5). */
export function TransactionsCard({ recorded, dateFrom, dateTo }: TransactionsCardProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [request, setRequest] = useState<ShowRequest | null>(null);
  const bodyId = useId();
  const place = useRef<HTMLDivElement>(null);
  // Another part of the page can send someone here, filtered to one category.
  useEffect(
    () =>
      onShowTransactions((next) => {
        setRequest(next);
        setIsOpen(true);
        requestAnimationFrame(() => place.current?.focus());
      }),
    [],
  );
  return (
    <div ref={place} tabIndex={-1} className="scroll-mt-20 outline-none">
      <Card
        title="Transactions"
        actions={
          <div className="flex items-center gap-3">
            {recorded !== undefined && (
              <span className="text-small text-ink-2">{formatCount(recorded)} recorded in all</span>
            )}
            <Button
              variant="secondary"
              size="sm"
              aria-expanded={isOpen}
              aria-controls={bodyId}
              icon={
                isOpen ? (
                  <ChevronUp aria-hidden className="size-4" />
                ) : (
                  <ChevronDown aria-hidden className="size-4" />
                )
              }
              onClick={() => setIsOpen((open) => !open)}
            >
              {isOpen ? 'Hide transactions' : 'Show transactions'}
            </Button>
          </div>
        }
      >
        <div id={bodyId}>
          {isOpen && (
            <TransactionsBrowser
              // A new request starts the list afresh, filtered to its category.
              key={request?.seq ?? 0}
              {...(request && { categoryId: request.categoryId })}
              {...(dateFrom !== undefined && { dateFrom })}
              {...(dateTo !== undefined && { dateTo })}
            />
          )}
        </div>
      </Card>
    </div>
  );
}

interface TransactionsBrowserProps extends Omit<TransactionsCardProps, 'recorded'> {
  /** Starts filtered to this category. */
  categoryId?: string;
}

function TransactionsBrowser({ dateFrom, dateTo, categoryId }: TransactionsBrowserProps) {
  const searchBox = useRef<HTMLInputElement>(null);
  const table = useRef<HTMLTableElement>(null);
  const [search, setSearch] = useState('');
  const [filters, setFilters] = useState<Filters>(
    categoryId ? { ...NO_FILTERS, category_id: categoryId } : NO_FILTERS,
  );
  const [sort, setSort] = useState<SortOrder>('newest');
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<TransactionDetails | null>(null);
  // Its Edit button gets the focus back. Kept apart, because closing clears `editing` first.
  const lastEdited = useRef<string | null>(null);
  const [deleting, setDeleting] = useState<TransactionDetails | null>(null);
  const [isExporting, setIsExporting] = useState(false);
  const leaveApp = useLeaveApp();

  const q = useDebounced(search.trim().slice(0, 100), SEARCH_AFTER_MS);
  // Empty filters are left out: the generated client would send `null` as the text "null".
  const chosen = Object.entries({
    q,
    ...filters,
    date_from: filters.date_from || dateFrom,
    date_to: filters.date_to || dateTo,
  }).filter(([, value]) => value);
  const query = { ...Object.fromEntries(chosen), sort } as TransactionsListParams;
  const list = useTransactionsList(
    { ...query, page },
    {
      query: {
        placeholderData: keepPreviousData,
        // A refused search fails the same way every time; other failures get two more tries.
        retry: (failures, error) => error.code !== 'VALIDATION_FAILED' && failures < 2,
      },
    },
  );
  const categories = useCategories();
  const categoryById = new Map(categories.data?.map((category) => [category.id, category]));

  const filterCount = Object.values(filters).filter(Boolean).length;
  const isFiltered = q !== '' || filterCount > 0;
  const [showFilters, setShowFilters] = useState(false);
  const filtersId = useId();
  const change = <K extends keyof Filters>(name: K, value: Filters[K]) => {
    setFilters((current) => ({ ...current, [name]: value }));
    setPage(1);
  };
  const clearFilters = () => {
    setSearch('');
    setFilters(NO_FILTERS);
    setPage(1);
  };

  // Deleting the last row of the last page would leave an empty page; show the one before.
  const data = list.data;
  const lastPage = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;
  if (data && !list.isPlaceholderData && page > lastPage) setPage(lastPage);

  // Undo must work after this card has gone, e.g. once the last transaction is deleted and
  // the page shows its empty state. Callbacks on the hooks run even then.
  const restore = useApiMutation(useTransactionsRestore, {
    successMessage: 'Transaction restored',
  });
  const deletedId = useRef<string | null>(null);
  const remove = useApiMutation(useTransactionsDelete, {
    onSuccess: () => {
      setDeleting(null);
      const transactionId = deletedId.current;
      if (!transactionId) return;
      showToast({
        variant: 'success',
        title: 'Transaction deleted',
        action: { label: 'Undo', onClick: () => restore.mutate({ transactionId }) },
      });
    },
  });

  const exportCsv = async () => {
    setIsExporting(true);
    try {
      const file: unknown = await exportsTransactionsCsv(query);
      if (file instanceof File) saveFile(file);
    } catch (error) {
      // Shown, as for any other request. The limit is easy to reach while filtering.
      if (!(error instanceof ApiError)) throw error;
      if (error.code === 'UNAUTHENTICATED') leaveApp();
      else showToast({ variant: 'error', title: error.message });
    } finally {
      setIsExporting(false);
    }
  };

  // A refused range is the person's to fix, not a failure to retry.
  const isRefused = list.error?.code === 'VALIDATION_FAILED';
  // The reason is a field error on the whole query; the message only says to look for one.
  const refusal = isRefused
    ? (Object.values(list.error?.fieldErrors ?? {})[0] ?? list.error?.message)
    : undefined;

  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_14rem]">
        <div>
          <TextField
            ref={searchBox}
            label="Search"
            type="search"
            placeholder="Merchant or description"
            endAction={<Search aria-hidden className="mr-3 size-4 text-ink-3" />}
            value={search}
            maxLength={100}
            onChange={(event) => {
              setSearch(event.target.value);
              setPage(1);
            }}
          />
        </div>
        <SelectField
          label="Sort by"
          value={sort}
          onChange={(event) => {
            setSort(event.target.value as SortOrder);
            setPage(1);
          }}
        >
          {SORTS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </SelectField>
      </div>
      {/* Phones show the rest on request, so the transactions come first. */}
      <Button
        variant="secondary"
        size="sm"
        className="self-start md:hidden"
        aria-expanded={showFilters}
        aria-controls={filtersId}
        icon={<SlidersHorizontal aria-hidden className="size-4" />}
        onClick={() => setShowFilters((shown) => !shown)}
      >
        {filterCount > 0 ? `Filters (${filterCount})` : 'Filters'}
      </Button>
      <div
        id={filtersId}
        className={`gap-3 sm:grid-cols-2 md:grid lg:grid-cols-3 ${showFilters ? 'grid' : 'hidden'}`}
      >
        <SelectField
          label="Type"
          value={filters.type}
          onChange={(event) => change('type', event.target.value as Filters['type'])}
        >
          <option value="">All types</option>
          {Object.entries(TYPE_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <SelectField
          label="Category"
          value={filters.category_id}
          onChange={(event) => change('category_id', event.target.value)}
        >
          <option value="">All categories</option>
          {(['expense', 'income', 'transfer'] as const).map((type) => (
            <optgroup key={type} label={TYPE_LABELS[type]}>
              {categories.data
                ?.filter((category) => category.type === type)
                .map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
            </optgroup>
          ))}
        </SelectField>
        <SelectField
          label="Payment method"
          value={filters.payment_method}
          onChange={(event) =>
            change('payment_method', event.target.value as Filters['payment_method'])
          }
        >
          <option value="">All methods</option>
          {Object.entries(PAYMENT_METHOD_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <SelectField
          label="Source"
          value={filters.source}
          onChange={(event) => change('source', event.target.value as Filters['source'])}
        >
          <option value="">All sources</option>
          {Object.entries(SOURCE_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <TextField
          label="From"
          type="date"
          value={filters.date_from}
          {...((filters.date_to || dateTo) && { max: filters.date_to || dateTo })}
          {...(dateFrom && { min: dateFrom })}
          onChange={(event) => change('date_from', event.target.value)}
        />
        <TextField
          label="To"
          type="date"
          value={filters.date_to}
          {...((filters.date_from || dateFrom) && { min: filters.date_from || dateFrom })}
          {...(dateTo && { max: dateTo })}
          error={refusal}
          onChange={(event) => change('date_to', event.target.value)}
        />
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <p className="grow text-small text-ink-2" aria-live="polite">
          {data &&
            !isRefused &&
            `${formatCount(data.total)} ${data.total === 1 ? 'transaction' : 'transactions'}`}
        </p>
        {isFiltered && (
          <Button variant="ghost" size="sm" onClick={clearFilters}>
            Clear filters
          </Button>
        )}
        <Button
          variant="secondary"
          size="sm"
          icon={<Download aria-hidden className="size-4" />}
          loading={isExporting}
          disabled={!data || data.total === 0 || isRefused}
          onClick={() => void exportCsv()}
        >
          Export CSV
        </Button>
      </div>

      {list.isError && !isRefused && !data && (
        <div className="flex flex-col items-start gap-3">
          <Banner variant="error">
            We couldn&apos;t load your transactions. {list.error.message}
          </Banner>
          <Button variant="secondary" onClick={() => void list.refetch()}>
            Try again
          </Button>
        </div>
      )}
      {list.isPending && <RowsLoading />}
      {data && data.total === 0 && !isRefused && (
        <div className="flex flex-col items-center gap-2 py-8 text-center">
          <SearchX aria-hidden className="size-6 text-ink-3" />
          <p className="text-body-strong">
            {isFiltered ? 'No transactions match these filters' : 'No transactions yet'}
          </p>
          <p className="text-ink-2">
            {isFiltered
              ? 'Try a different search or a wider date range.'
              : 'Add one with Add transaction. It will appear here.'}
          </p>
          {isFiltered && (
            <Button variant="secondary" size="sm" onClick={clearFilters}>
              Clear filters
            </Button>
          )}
        </div>
      )}
      {data && data.items.length > 0 && !isRefused && (
        <>
          <table
            ref={table}
            aria-busy={list.isFetching || undefined}
            className="w-full border-collapse text-left max-md:block"
          >
            <thead className="text-small text-ink-2 max-md:hidden">
              <tr className="border-b border-line">
                <th scope="col" className="py-2 pr-3 font-medium">
                  Date
                </th>
                <th scope="col" className="py-2 pr-3 font-medium">
                  Description
                </th>
                <th scope="col" className="py-2 pr-3 font-medium">
                  Category
                </th>
                <th scope="col" className="py-2 pr-3 font-medium">
                  Type
                </th>
                <th scope="col" className="py-2 pr-3 text-right font-medium">
                  Amount
                </th>
                <th scope="col" className="py-2 pr-3 font-medium">
                  Source
                </th>
                <th scope="col" className="py-2 text-right font-medium">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody className="max-md:flex max-md:flex-col max-md:gap-3">
              {data.items.map((transaction) => (
                <Row
                  key={transaction.id}
                  transaction={transaction}
                  category={categoryById.get(transaction.category_id)}
                  onEdit={() => {
                    lastEdited.current = transaction.id;
                    setEditing(transaction);
                  }}
                  onDelete={() => setDeleting(transaction)}
                />
              ))}
            </tbody>
          </table>
          <nav
            aria-label="Pages of transactions"
            className="flex flex-wrap items-center justify-between gap-3"
          >
            <p className="text-small text-ink-2">
              Showing {formatCount((data.page - 1) * data.page_size + 1)}–
              {formatCount((data.page - 1) * data.page_size + data.items.length)} of{' '}
              {formatCount(data.total)}
            </p>
            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                aria-label="Previous page"
                icon={<ChevronLeft aria-hidden className="size-4" />}
                disabled={page <= 1}
                onClick={() => setPage(page - 1)}
              />
              <span className="text-small whitespace-nowrap">
                Page {formatCount(data.page)} of {formatCount(lastPage)}
              </span>
              <Button
                variant="secondary"
                size="sm"
                aria-label="Next page"
                icon={<ChevronRight aria-hidden className="size-4" />}
                disabled={page >= lastPage}
                onClick={() => setPage(page + 1)}
              />
            </div>
          </nav>
        </>
      )}

      <EditTransactionDialog
        // The list's copy, which is fresh after a receipt is added or removed.
        transaction={editing && (data?.items.find(({ id }) => id === editing.id) ?? editing)}
        onClose={() => setEditing(null)}
        returnFocusTo={() =>
          table.current?.querySelector<HTMLElement>(`[data-edit="${lastEdited.current}"]`) ??
          searchBox.current
        }
      />
      <ConfirmDialog
        title="Delete this transaction?"
        open={deleting !== null}
        onOpenChange={(open) => {
          if (!open) setDeleting(null);
        }}
        // Its row is gone, so the focus goes back to the search.
        returnFocusTo={searchBox}
        confirmLabel="Delete"
        isPending={remove.isPending}
        onConfirm={() => {
          if (!deleting) return;
          deletedId.current = deleting.id;
          remove.mutate({ transactionId: deleting.id });
        }}
      >
        {deleting &&
          `${deleting.description} · ${formatINR(deleting.amount_paise)} · ${formatDate(deleting.date)}. You can undo this straight after.`}
      </ConfirmDialog>
    </div>
  );
}

interface RowProps {
  transaction: TransactionDetails;
  category: CategoryDetails | undefined;
  onEdit: () => void;
  onDelete: () => void;
}

// On phones each row is a small card, its cells labelled.
const cellClass =
  'py-3 pr-3 align-middle max-md:flex max-md:items-center max-md:justify-between max-md:gap-3 max-md:py-1 max-md:pr-0 max-md:before:text-small max-md:before:text-ink-2 max-md:before:content-[attr(data-label)]';

function Row({ transaction, category, onEdit, onDelete }: RowProps) {
  const { type, description, attachment } = transaction;
  const sign = type === 'income' ? 'income' : type === 'expense' ? 'expense' : undefined;
  return (
    <tr className="border-b border-line max-md:flex max-md:flex-col max-md:rounded-md max-md:border max-md:p-3">
      <td data-label="Date" className={`${cellClass} whitespace-nowrap`}>
        {formatDate(transaction.date)}
      </td>
      <td data-label="Description" className={`${cellClass} break-words`}>
        <span className="inline-flex items-center gap-2">
          {description}
          {attachment && (
            // A plain link: the API answers with a redirect to the file's own address.
            <a
              href={attachment.url}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={`Receipt for ${description}`}
              className="-my-2 grid size-11 shrink-0 place-items-center rounded-pill text-ink-2 hover:bg-hover"
            >
              <Paperclip aria-hidden className="size-4" />
            </a>
          )}
        </span>
      </td>
      <td data-label="Category" className={cellClass}>
        <CategoryTag category={category} />
      </td>
      <td data-label="Type" className={cellClass}>
        <Chip variant={type}>{TYPE_LABELS[type]}</Chip>
      </td>
      <td
        data-label="Amount"
        className={`${cellClass} text-right font-semibold whitespace-nowrap ${AMOUNT_COLOURS[type]}`}
      >
        {formatINR(transaction.amount_paise, sign ? { sign } : {})}
      </td>
      <td data-label="Source" className={`${cellClass} text-ink-2`}>
        {SOURCE_LABELS[transaction.source]}
      </td>
      <td className="py-2 text-right whitespace-nowrap max-md:flex max-md:justify-end">
        <button
          type="button"
          data-edit={transaction.id}
          aria-label={`Edit ${description}`}
          onClick={onEdit}
          className="inline-grid size-11 place-items-center rounded-pill text-ink-2 hover:bg-hover"
        >
          <Pencil aria-hidden className="size-4" />
        </button>
        <button
          type="button"
          aria-label={`Delete ${description}`}
          onClick={onDelete}
          className="inline-grid size-11 place-items-center rounded-pill text-ink-2 hover:bg-hover"
        >
          <Trash2 aria-hidden className="size-4" />
        </button>
      </td>
    </tr>
  );
}

function RowsLoading() {
  return (
    <div aria-busy className="flex flex-col gap-2">
      <p role="status" className="sr-only">
        Loading
      </p>
      {Array.from({ length: 5 }, (_, index) => (
        <div key={index} className="h-12 animate-pulse rounded-md bg-hover" />
      ))}
    </div>
  );
}
