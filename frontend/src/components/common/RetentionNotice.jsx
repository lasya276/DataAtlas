import React from 'react';
import { Clock } from 'lucide-react';
import { useDataset } from '../../context/DatasetContext';

/**
 * Editorial disclaimer explaining the server's opportunistic 48-hour temporary retention policy.
 * Preserves the exact sentence asserted by existing frontend verification checks.
 */
export default function RetentionNotice({ compact = false, className = '' }) {
  const { activeDataset } = useDataset();

  if (compact) {
    return (
      <div
        className={`flex items-center gap-2 text-xs text-ink-secondary bg-surface-muted/70 px-3.5 py-2 rounded-full border border-line ${className}`}
      >
        <Clock className="w-3.5 h-3.5 text-accent shrink-0" aria-hidden="true" />
        <span>
          Datasets are stored temporarily for up to <strong>48 hours</strong>.
        </span>
      </div>
    );
  }

  return (
    <div
      className={`border-l-2 border-line-strong pl-5 py-1 text-sm text-ink-secondary ${className}`}
    >
      <div className="space-y-1.5">
        <p className="font-serif text-lg font-medium text-ink tracking-tight">
          Temporary storage for up to 48 hours
        </p>
        <p className="text-[13.5px] leading-relaxed text-ink-secondary">
          Uploaded files and cleaned versions are stored securely on the server for up to 48 hours so you can run analyses and experiments. Expired files are removed when the server runs its cleanup process. Be sure to download any cleaned CSV files you want to keep permanently.
        </p>
        {activeDataset?.uploaded_at && (
          <p className="text-xs text-ink-muted pt-0.5">
            Uploaded{' '}
            {new Date(activeDataset.uploaded_at).toLocaleString(undefined, {
              dateStyle: 'medium',
              timeStyle: 'short',
            })}
          </p>
        )}
      </div>
    </div>
  );
}
