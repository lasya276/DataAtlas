import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, ChevronDown } from 'lucide-react';
import ExplainerCallout from '../../components/common/ExplainerCallout';
import RetentionNotice from '../../components/common/RetentionNotice';
import { useDataset } from '../../context/DatasetContext';
import heroSculpture from '../../assets/hero-data-sculpture.png';

const WORKFLOW_STEPS = [
  {
    number: '01',
    title: 'Upload',
    description:
      'Bring in any CSV file up to 50 MB. DataAtlas checks its structure, counts rows and columns, and keeps your file ready for the session.',
  },
  {
    number: '02',
    title: 'Understand',
    description:
      'See each column’s type, summary statistics, missing values, duplicates, and suggested columns worth exploring.',
  },
  {
    number: '03',
    title: 'Clean',
    description:
      'Review and customize suggested fixes before approving them. Cleaning always saves a separate copy so your original stays intact.',
  },
  {
    number: '04',
    title: 'Experiment',
    description:
      'Choose a modeling path—predict a category, estimate a number, group similar rows, or flag unusual observations.',
  },
  {
    number: '05',
    title: 'Review',
    description:
      'Compare model metrics, inspect visual results, and export structured summaries from the Reports workspace.',
  },
];

const EXPERIMENT_GUIDE = [
  {
    name: 'Classification',
    summary: 'Predict which category or label a record belongs to.',
  },
  {
    name: 'Regression',
    summary: 'Estimate a continuous number from related columns.',
  },
  {
    name: 'Clustering',
    summary: 'Discover natural groups of similar rows without labels.',
  },
  {
    name: 'Anomaly detection',
    summary: 'Surface unusual observations that stand apart from the rest.',
  },
];

export default function OverviewPage() {
  const { activeDataset, isCleanedActive } = useDataset();

  return (
    <div className="w-full overflow-x-clip">
      {/* Asymmetrical Editorial Split Hero */}
      <section className="max-w-[1280px] mx-auto px-5 sm:px-8 lg:px-10 pt-6 lg:pt-0 pb-12 sm:pb-14">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          {/* Left Typography & Actions */}
          <div className="lg:col-span-5 space-y-7 lg:pr-4">
            <h1 className="font-serif font-normal text-[3.4rem] sm:text-[4.4rem] xl:text-[5rem] leading-[0.98] tracking-[-0.025em] text-ink">
              Make sense of
              <br />
              <em className="italic font-normal text-accent">your data.</em>
            </h1>

            <p className="text-[16px] sm:text-[17px] leading-[1.65] text-ink-secondary max-w-[440px]">
              Explore your datasets, understand what’s missing, and put your data to work with machine learning.
            </p>

            <div className="pt-2 flex flex-wrap items-center gap-x-6 gap-y-4">
              <Link
                to="/datasets"
                className="group inline-flex items-center justify-center gap-2.5 h-12 px-7 rounded-full bg-accent text-white text-[14.5px] font-medium tracking-[0.01em] hover:bg-accent-hover transition-colors duration-200 shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40 focus-visible:ring-offset-2 focus-visible:ring-offset-canvas"
              >
                <span>{activeDataset ? 'Continue with dataset' : 'Upload a dataset'}</span>
                <ArrowRight className="w-4 h-4 editorial-link-arrow" aria-hidden="true" />
              </Link>

              <Link
                to="/experiments"
                className="group inline-flex items-center gap-1.5 text-[14.5px] font-medium text-ink hover:text-accent transition-colors duration-150 border-b border-line-strong hover:border-accent pb-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40 rounded-sm"
              >
                <span>{activeDataset ? 'Run experiments' : 'Explore experiments'}</span>
              </Link>
            </div>
          </div>

          {/* Right Bespoke 3D Data Sculpture with Organic Arched Framing */}
          <div className="lg:col-span-7">
            <div className="relative w-full aspect-[4/3] sm:aspect-[16/13] lg:aspect-[12/10.5] overflow-hidden rounded-tl-[160px] sm:rounded-tl-[240px] lg:rounded-tl-[300px] rounded-tr-[28px] rounded-br-[28px] rounded-bl-[28px] bg-surface-muted shadow-soft">
              <img
                src={heroSculpture}
                alt=""
                aria-hidden="true"
                className="w-full h-full object-cover object-center select-none"
                decoding="async"
              />
            </div>
          </div>
        </div>
      </section>

      {/* Active Dataset Summary Strip (Only when a dataset is loaded) */}
      {activeDataset && (
        <section
          aria-labelledby="active-dataset-heading"
          className="border-y border-line bg-surface/75"
        >
          <div className="max-w-[1280px] mx-auto px-5 sm:px-8 lg:px-10 py-8 sm:py-10">
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
              <div className="min-w-0 space-y-1.5">
                <div className="flex flex-wrap items-center gap-3">
                  <h2
                    id="active-dataset-heading"
                    className="font-serif text-[26px] leading-tight font-medium text-ink tracking-tight"
                  >
                    Currently open
                  </h2>
                  <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-accent-tint text-accent-hover border border-accent/20">
                    {isCleanedActive ? 'Cleaned version' : 'Original version'}
                  </span>
                </div>
                <p
                  className="text-[15px] font-medium text-ink break-words"
                  title={activeDataset.filename}
                >
                  {activeDataset.filename}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-x-10 gap-y-4">
                <dl className="flex items-center gap-8 sm:gap-10">
                  <div>
                    <dt className="text-[12px] text-ink-muted">Rows</dt>
                    <dd
                      className="mt-1 font-serif text-[28px] leading-none font-medium text-ink"
                      style={{ fontVariantNumeric: 'lining-nums tabular-nums' }}
                    >
                      {activeDataset.row_count !== null && activeDataset.row_count !== undefined
                        ? activeDataset.row_count.toLocaleString()
                        : '—'}
                    </dd>
                  </div>
                  <div className="h-9 w-px bg-line" aria-hidden="true" />
                  <div>
                    <dt className="text-[12px] text-ink-muted">Columns</dt>
                    <dd
                      className="mt-1 font-serif text-[28px] leading-none font-medium text-ink"
                      style={{ fontVariantNumeric: 'lining-nums tabular-nums' }}
                    >
                      {activeDataset.column_count !== null && activeDataset.column_count !== undefined
                        ? activeDataset.column_count.toLocaleString()
                        : '—'}
                    </dd>
                  </div>
                </dl>

                <Link
                  to="/datasets"
                  className="group inline-flex items-center gap-2 h-10 px-5 rounded-full border border-line-strong bg-surface text-[13.5px] font-medium text-ink hover:border-ink/45 transition-colors"
                >
                  <span>Open workspace</span>
                  <ArrowRight className="w-3.5 h-3.5 editorial-link-arrow" aria-hidden="true" />
                </Link>
              </div>
            </div>

            <details className="mt-5 pt-4 border-t border-line-light text-xs group max-w-xl">
              <summary className="cursor-pointer text-ink-muted hover:text-ink transition-colors list-none inline-flex items-center gap-1.5">
                <span>Technical details</span>
                <ChevronDown className="w-3.5 h-3.5 group-open:rotate-180 transition-transform" aria-hidden="true" />
              </summary>
              <p className="mt-2 text-ink-secondary">
                Dataset ID:{' '}
                <span className="font-mono text-[11px] text-ink select-all break-all">
                  {activeDataset.dataset_id}
                </span>
              </p>
            </details>
          </div>
        </section>
      )}

      {/* Calm Empty-State Orientation Band (When no dataset is loaded) */}
      {!activeDataset && (
        <section className="border-y border-line bg-surface/55">
          <div className="max-w-[1280px] mx-auto px-5 sm:px-8 lg:px-10 py-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
            <div className="max-w-2xl space-y-1.5">
              <h2 className="font-serif text-[28px] leading-tight font-medium text-ink tracking-tight">
                Start with a CSV file you already have
              </h2>
              <p className="text-[14.5px] leading-relaxed text-ink-secondary">
                Once uploaded, DataAtlas profiles every column, flags missing or inconsistent values, lets you approve a cleaned copy without overwriting the original, and unlocks machine learning experiments.
              </p>
            </div>
            <Link
              to="/datasets"
              className="group shrink-0 inline-flex items-center gap-2 h-11 px-6 rounded-full border border-line-strong bg-surface text-[14px] font-medium text-ink hover:border-ink/50 transition-colors"
            >
              <span>Go to Datasets</span>
              <ArrowRight className="w-3.5 h-3.5 editorial-link-arrow" aria-hidden="true" />
            </Link>
          </div>
        </section>
      )}

      {/* How DataAtlas Works — Editorial Sequence */}
      <section className="max-w-[1280px] mx-auto px-5 sm:px-8 lg:px-10 py-20 sm:py-24">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-start">
          <div className="lg:col-span-4 space-y-3">
            <h2 className="font-serif text-[2.4rem] sm:text-[2.9rem] leading-[1.06] font-normal tracking-[-0.02em] text-ink">
              From raw file to <em className="italic text-accent">clear insight.</em>
            </h2>
            <p className="text-[15px] leading-relaxed text-ink-secondary max-w-sm">
              You can move directly to any section at any time, or follow this natural path when working with a new dataset.
            </p>
          </div>

          <div className="lg:col-span-8">
            <ol className="divide-y divide-line border-t border-b border-line">
              {WORKFLOW_STEPS.map((item) => (
                <li
                  key={item.number}
                  className="py-6 sm:py-7 grid grid-cols-1 sm:grid-cols-[3.5rem_11rem_1fr] gap-2 sm:gap-6 items-baseline"
                >
                  <span
                    className="font-serif text-[22px] text-accent italic"
                    style={{ fontVariantNumeric: 'lining-nums tabular-nums' }}
                  >
                    {item.number}
                  </span>
                  <h3 className="font-serif text-[26px] leading-tight font-medium text-ink">
                    {item.title}
                  </h3>
                  <p className="text-[14.5px] leading-[1.65] text-ink-secondary">
                    {item.description}
                  </p>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      {/* What You Can Run — Plain-Language ML Guide */}
      <section className="border-t border-line bg-surface-soft">
        <div className="max-w-[1280px] mx-auto px-5 sm:px-8 lg:px-10 py-20 sm:py-24">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-6 mb-12">
            <div className="max-w-xl space-y-2.5">
              <h2 className="font-serif text-[2.3rem] sm:text-[2.75rem] leading-[1.08] font-normal tracking-[-0.02em] text-ink">
                Four ways to explore a dataset
              </h2>
              <p className="text-[15px] leading-relaxed text-ink-secondary">
                Not sure which method fits your question? Start from what you want to learn.
              </p>
            </div>
            <Link
              to="/experiments"
              className="group shrink-0 inline-flex items-center gap-2 text-[14px] font-medium text-ink hover:text-accent transition-colors border-b border-line-strong hover:border-accent pb-1"
            >
              <span>Open Experiments</span>
              <ArrowRight className="w-3.5 h-3.5 editorial-link-arrow" aria-hidden="true" />
            </Link>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-x-8 gap-y-10">
            {EXPERIMENT_GUIDE.map((item) => (
              <div
                key={item.name}
                className="border-t border-line pt-5 space-y-2"
              >
                <h3 className="font-serif text-[24px] leading-snug font-medium text-ink">
                  {item.name}
                </h3>
                <p className="text-[14px] leading-relaxed text-ink-secondary">
                  {item.summary}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Approach & Temporary Storage Note */}
      <section className="max-w-[1280px] mx-auto px-5 sm:px-8 lg:px-10 pt-16 sm:pt-20 pb-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-10 lg:gap-16">
          <ExplainerCallout term="Designed for clarity">
            Machine learning works best when you understand your data first. Take time to check for missing values, review every suggested change before applying it, and compare models side by side—DataAtlas never modifies your original upload.
          </ExplainerCallout>

          <RetentionNotice />
        </div>
      </section>
    </div>
  );
}
