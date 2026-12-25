import React from 'react';

/**
 * DataAtlas button component.
 * Primary emphasis uses warm muted olive-sage (#5F6855) with refined pill/soft radii.
 * Preserves all existing props, variants, sizes, loading, and disabled states.
 */
export default function Button({
  children,
  variant = 'primary',
  size = 'md',
  disabled = false,
  loading = false,
  onClick,
  type = 'button',
  className = '',
  icon: Icon,
  ...props
}) {
  const baseStyles =
    'inline-flex items-center justify-center font-sans font-medium tracking-[0.01em] transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40 focus-visible:ring-offset-2 focus-visible:ring-offset-canvas select-none cursor-pointer';

  const sizeStyles = {
    sm: 'text-xs px-3.5 py-1.5 rounded-full gap-1.5',
    md: 'text-sm px-5 py-2.5 rounded-full gap-2',
    lg: 'text-[15px] px-7 py-3 rounded-full gap-2.5',
  };

  const variantStyles = {
    primary:
      'bg-accent text-white hover:bg-accent-hover active:bg-accent-hover/95 shadow-sm disabled:bg-accent/45 disabled:text-white/90 disabled:shadow-none disabled:cursor-not-allowed',
    outline:
      'bg-transparent text-ink border border-line-strong hover:bg-surface hover:border-ink/40 active:bg-surface-muted disabled:opacity-50 disabled:cursor-not-allowed',
    ghost:
      'bg-transparent text-ink-secondary hover:text-ink hover:bg-surface-muted/80 active:bg-surface-muted disabled:opacity-50 disabled:cursor-not-allowed',
    secondary:
      'bg-surface-muted text-ink border border-line hover:bg-line-light active:bg-line disabled:opacity-50 disabled:cursor-not-allowed',
    danger:
      'bg-[#9A3F34] text-white hover:bg-[#82332A] active:bg-[#6E2A22] disabled:opacity-50 disabled:cursor-not-allowed',
  };

  return (
    <button
      type={type}
      disabled={disabled || loading}
      onClick={onClick}
      className={`${baseStyles} ${sizeStyles[size] || sizeStyles.md} ${variantStyles[variant] || variantStyles.primary} ${className}`}
      {...props}
    >
      {loading ? (
        <svg
          className="animate-spin h-4 w-4 text-current"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
          aria-hidden="true"
        >
          <circle
            className="opacity-25"
            cx="12"
            cy="12"
            r="10"
            stroke="currentColor"
            strokeWidth="4"
          />
          <path
            className="opacity-75"
            fill="currentColor"
            d="M4 12a8 8 0 018-8v8H4z"
          />
        </svg>
      ) : Icon ? (
        <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
      ) : null}
      <span>{children}</span>
    </button>
  );
}
