import type { VariantProps } from 'class-variance-authority';
import { cva } from 'class-variance-authority';
import { LoaderCircle } from 'lucide-react';
import Link from 'next/link';
import type { ComponentProps, ReactNode } from 'react';

const button = cva(
  'rounded-pill text-body-strong inline-flex items-center justify-center gap-2 transition-colors disabled:cursor-not-allowed disabled:opacity-60',
  {
    variants: {
      variant: {
        primary: 'bg-brand text-on-brand enabled:hover:bg-brand-hover',
        secondary: 'bg-brand-weak text-ink enabled:hover:bg-hover',
        ghost: 'text-brand enabled:hover:bg-hover',
        danger: 'bg-expense-weak text-expense enabled:hover:bg-hover',
      },
      size: {
        // 44px tall on phones (docs/DESIGN_SYSTEM.md §6).
        sm: 'min-h-11 px-4 md:min-h-9',
        md: 'min-h-11 px-5',
      },
    },
    defaultVariants: { variant: 'primary', size: 'md' },
  },
);

interface ButtonProps extends ComponentProps<'button'>, VariantProps<typeof button> {
  /** Disables the button and shows a spinner in place of the icon. */
  loading?: boolean;
  icon?: ReactNode;
}

interface ButtonLinkProps extends ComponentProps<typeof Link>, VariantProps<typeof button> {}

/** A link that looks like a button. Use it to go somewhere, and `Button` to do something. */
export function ButtonLink({ variant, size, className, ...props }: ButtonLinkProps) {
  return <Link className={button({ variant, size, className })} {...props} />;
}

interface ButtonAnchorProps extends ComponentProps<'a'>, VariantProps<typeof button> {
  href: string;
}

/** A plain link that looks like a button, for addresses outside the app's pages, such as the
 * API's redirects. The browser loads them in full. */
export function ButtonAnchor({ variant, size, className, ...props }: ButtonAnchorProps) {
  return <a className={button({ variant, size, className })} {...props} />;
}

export function Button({
  variant,
  size,
  loading = false,
  icon,
  disabled,
  className,
  children,
  type = 'button',
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled === true || loading}
      aria-busy={loading || undefined}
      className={button({ variant, size, className })}
      {...props}
    >
      {loading ? <LoaderCircle aria-hidden className="size-4 animate-spin" /> : icon}
      {children}
    </button>
  );
}
