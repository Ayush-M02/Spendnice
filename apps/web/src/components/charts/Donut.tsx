import { arc, pie } from 'd3-shape';
import type { LucideIcon } from 'lucide-react';

export interface DonutSlice {
  id: string;
  /** Sizes the slice; any whole unit, such as paise. */
  value: number;
  /** An SVG fill class from the category registry, such as `fill-cat-food`. */
  fill: string;
  icon: LucideIcon;
  /** Shown when a pointer rests on the slice: its name and figures, already formatted. */
  title: string;
}

interface DonutProps {
  /** Drawn clockwise from the top, in the order given. */
  slices: readonly DonutSlice[];
  /** Says what the chart shows, totals included. The same data must also be in a list. */
  label: string;
  selectedId: string | null;
  /** Click or tap. Keyboard users choose from the list beside the chart. */
  onSelect: (id: string) => void;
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
  .cornerRadius(3);

/** Slices of a whole, with icons in the large ones. Geometry only: every figure shown comes in
 * already formatted. */
export function Donut({ slices, label, selectedId, onSelect, centre }: DonutProps) {
  const arcs = layout(slices.filter((slice) => slice.value > 0));
  return (
    <svg
      role="img"
      aria-label={label}
      viewBox={`${-SIZE / 2} ${-SIZE / 2} ${SIZE} ${SIZE}`}
      className="aspect-square w-full max-w-60"
    >
      {arcs.map((part) => {
        const { id, fill, icon: Icon, title } = part.data;
        const dimmed = selectedId !== null && selectedId !== id;
        const [x, y] = shape.centroid(part);
        return (
          <g
            key={id}
            onClick={() => onSelect(id)}
            className={`cursor-pointer transition-opacity motion-reduce:transition-none ${dimmed ? 'opacity-35' : ''}`}
          >
            <title>{title}</title>
            <path d={shape(part) ?? ''} className={`${fill} stroke-surface`} strokeWidth={1.5} />
            {part.endAngle - part.startAngle >= ICON_MIN_ANGLE && (
              <Icon
                x={x - ICON / 2}
                y={y - ICON / 2}
                width={ICON}
                height={ICON}
                className="pointer-events-none text-surface"
              />
            )}
          </g>
        );
      })}
      <text y={-2} textAnchor="middle" className="fill-ink text-section-title tabular-nums">
        {centre.value}
      </text>
      <text y={20} textAnchor="middle" className="fill-ink-2 text-small">
        {centre.caption.length > 18 ? `${centre.caption.slice(0, 17)}…` : centre.caption}
      </text>
    </svg>
  );
}
