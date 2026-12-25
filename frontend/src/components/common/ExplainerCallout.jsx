import React from 'react';

/**
 * Editorial callout designed to explain data analysis and machine learning ideas
 * in clear, calm language without visual clutter.
 */
export default function ExplainerCallout({
  term,
  children,
  className = '',
}) {
  return (
    <div
      className={`border-l-2 border-accent pl-5 py-1 text-sm text-ink-secondary ${className}`}
    >
      <div className="space-y-1 leading-relaxed">
        {term && (
          <h4 className="font-serif text-lg font-medium text-ink tracking-tight">
            {term}
          </h4>
        )}
        <div className="text-[13.5px] leading-relaxed text-ink-secondary">{children}</div>
      </div>
    </div>
  );
}
