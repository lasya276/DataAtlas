import React from 'react';

/**
 * DataAtlas editorial status and categorization badge.
 * Preserves all existing variants and sizes while matching the warm olive-sage design system.
 */
export default function Badge({
  children,
  variant = 'sage',
  size = 'md',
  className = '',
}) {
  const sizeStyles = {
    sm: 'text-[11px] px-2.5 py-0.5',
    md: 'text-xs px-3 py-1',
  };

  const variantStyles = {
    sage: 'bg-accent-tint text-ink border border-accent-border font-medium',
    teal: 'bg-accent-tint text-accent-hover border border-accent/25 font-medium',
    navy: 'bg-ink text-canvas font-medium',
    stone: 'bg-surface-muted text-ink-secondary border border-line font-medium',
    amber: 'bg-amber-50 text-amber-900 border border-amber-300/80 font-medium',
    red: 'bg-red-50 text-red-900 border border-red-200 font-medium',
  };

  return (
    <span
      className={`inline-flex items-center rounded-full font-sans tracking-wide leading-none select-none ${sizeStyles[size] || sizeStyles.md} ${variantStyles[variant] || variantStyles.sage} ${className}`}
    >
      {children}
    </span>
  );
}
