import { arc, pie } from 'd3-shape';
import type { LucideIcon } from 'lucide-react';
import type { KeyboardEvent } from 'react';

export interface DonutSlice {
  id: string;
  /** Sizes the slice; any whole unit, such as paise. */
  value: number;
  /** An SVG fill class from the category registry, such as `fill-cat-food`. */
  fill: string;
  icon: LucideIcon;
  /** What a screen reader says for the slice: its name and figures, already formatted. */
  label: string;
}

interface DonutProps {
  /** Drawn clockwise from the top, in the order given. */
  slices: readonly DonutSlice[];
  /** Names the chart as a whole, with its total. */
  label: string;
  selectedId: string | null;
  /** Click, tap, Enter or Space on a slice. */
  onSelect: (id: string) => void;
  /** A pointer resting on a slice or the keyboard on it; null when it leaves. */
  onPoint: (id: string | null) => void;
  /** Lets the parent move focus back to a slice. */
  sliceRef: (id: string, element: SVGGElement | null) => void;
  /** The two lines in the hole: a figure and what it is. */
  centre: { value: string; caption: string };
}

const SIZE = 240;
const OUTER = 116;
const INNER = 70;
const ICON = 18;
// Slices narrower than this (in radians) are too thin for an icon.
const ICON_MIN_ANGLE = 0.45;

const layout = pie<DonutSlice>()
  .sort(null)
  .value((slice) => slice.value)
  .padAngle(0.012);
const shape = arc<{ startAngle: number; endAngle: number; padAngle: number }>()
  .innerRadius(INNER)
  .outerRadius(OUTER)
  .cornerRadius(3)
  .digits(2);

/**
 * Slices of a whole, with icons in the large ones. Each slice is a button: pointing at it or
 * focusing it shows its figures in the hole, and choosing it selects it. Geometry only: every
 * figure shown comes in already formatted.
 */
export function Donut({
  slices,
  label,
  selectedId,
  onSelect,
  onPoint,
  sliceRef,
  centre,
}: DonutProps) {
  const arcs = layout(slices.filter((slice) => slice.value > 0));
  const choose = (event: KeyboardEvent, id: string) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    onSelect(id);
  };
  return (
    <svg
      role="group"
      aria-label={label}
      viewBox={`${-SIZE / 2} ${-SIZE / 2} ${SIZE} ${SIZE}`}
      className="aspect-square w-full max-w-80"
    >
      {arcs.map((part) => {
        const { id, fill, icon: Icon, label: sliceLabel } = part.data;
        const dimmed = selectedId !== null && selectedId !== id;
        // Whole units: the server and the browser can differ in the last digit of a sine, and
        // the HTML they each build must match.
        const [x, y] = shape.centroid(part).map(Math.round) as [number, number];
        return (
          <g
            key={id}
            ref={(element) => sliceRef(id, element)}
            role="button"
            tabIndex={0}
            aria-label={sliceLabel}
            aria-pressed={selectedId === id}
            onClick={() => onSelect(id)}
            onKeyDown={(event) => choose(event, id)}
            onPointerEnter={() => onPoint(id)}
            onPointerLeave={() => onPoint(null)}
            onFocus={() => onPoint(id)}
            onBlur={() => onPoint(null)}
            className={`group cursor-pointer transition-opacity outline-none motion-reduce:transition-none ${dimmed ? 'opacity-35' : ''}`}
          >
            <path
              d={shape(part) ?? ''}
              className={`${fill} stroke-surface group-hover:opacity-85 group-focus-visible:stroke-ink`}
              strokeWidth={1.5}
            />
            {part.endAngle - part.startAngle >= ICON_MIN_ANGLE && (
              <Icon
                x={x - ICON / 2}
                y={y - ICON / 2}
                width={ICON}
                height={ICON}
                aria-hidden
                className="pointer-events-none text-surface"
              />
            )}
          </g>
        );
      })}
      <g aria-hidden>
        <text y={-2} textAnchor="middle" className="fill-ink text-section-title tabular-nums">
          {centre.value}
        </text>
        <text y={20} textAnchor="middle" className="fill-ink-2 text-small">
          {centre.caption.length > 18 ? `${centre.caption.slice(0, 17)}…` : centre.caption}
        </text>
      </g>
    </svg>
  );
}

/** The donut with nothing to show: a grey ring, where the slices will be, and a caption. */
export function EmptyDonut({ label, centre }: { label: string; centre: DonutProps['centre'] }) {
  const ring = (OUTER + INNER) / 2;
  return (
    <svg
      role="img"
      aria-label={label}
      viewBox={`${-SIZE / 2} ${-SIZE / 2} ${SIZE} ${SIZE}`}
      className="aspect-square w-full max-w-80"
    >
      <circle r={ring} className="fill-none stroke-hover" strokeWidth={OUTER - INNER} />
      <g aria-hidden>
        <text y={-2} textAnchor="middle" className="fill-ink-3 text-section-title tabular-nums">
          {centre.value}
        </text>
        <text y={20} textAnchor="middle" className="fill-ink-3 text-small">
          {centre.caption}
        </text>
      </g>
    </svg>
  );
}
