import React from 'react';

/**
 * DataAtlas surface card.
 * Soft white surface with warm hairline border and restrained radius.
 * Preserves all existing props and layout slots.
 */
export default function Card({
  children,
  className = '',
  title,
  subtitle,
  headerAction,
  footer,
  noPadding = false,
  as: Component = 'div',
  ...props
}) {
  return (
    <Component
      className={`bg-surface border border-line rounded-xl overflow-hidden ${className}`}
      {...props}
    >
      {(title || subtitle || headerAction) && (
        <div className="px-6 py-5 border-b border-line-light flex flex-col sm:flex-row sm:items-start justify-between gap-3">
          <div className="min-w-0">
            {title && (
              <h3 className="font-serif text-[22px] leading-snug font-medium text-ink tracking-tight">
                {title}
              </h3>
            )}
            {subtitle && (
              <p className="text-xs text-ink-secondary mt-1 font-sans leading-relaxed">
                {subtitle}
              </p>
            )}
          </div>
          {headerAction && <div className="shrink-0">{headerAction}</div>}
        </div>
      )}
      <div className={noPadding ? '' : 'p-6'}>{children}</div>
      {footer && (
        <div className="px-6 py-4 bg-surface-soft border-t border-line-light text-xs text-ink-secondary">
          {footer}
        </div>
      )}
    </Component>
  );
}
