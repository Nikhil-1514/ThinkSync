import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Check, ChevronDown, Search, X } from 'lucide-react';

export interface SelectOption {
  value: string;
  label: string;
  sublabel?: string;
  meta?: string;
  badge?: string;
  disabled?: boolean;
  searchText?: string;
}

interface SearchableSelectProps {
  label?: string;
  placeholder?: string;
  searchPlaceholder?: string;
  emptyText?: string;
  options: SelectOption[];
  value: string;
  onChange: (value: string) => void;
  includeOtherOption?: boolean;
  otherValue?: string;
  otherLabel?: string;
  isLoading?: boolean;
  disabled?: boolean;
  error?: string;
}

export const OTHER_OPTION_VALUE = '__OTHER__';

export const SearchableSelect: React.FC<SearchableSelectProps> = ({
  label,
  placeholder = 'Search and select...',
  searchPlaceholder = 'Type name, district, or mandal...',
  emptyText = 'No matching records found.',
  options,
  value,
  onChange,
  includeOtherOption = false,
  otherValue = OTHER_OPTION_VALUE,
  otherLabel = 'Other / Not Listed (Enter manually)',
  isLoading = false,
  disabled = false,
  error,
}) => {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return options;
    return options.filter((opt) => {
      const hay = `${opt.label} ${opt.sublabel ?? ''} ${opt.searchText ?? ''}`.toLowerCase();
      return hay.includes(q);
    });
  }, [options, query]);

  const selectedOption = options.find((o) => o.value === value);
  const displayLabel =
    value === otherValue
      ? otherLabel
      : selectedOption
      ? selectedOption.sublabel
        ? `${selectedOption.label} — ${selectedOption.sublabel}`
        : selectedOption.label
      : '';

  return (
    <div ref={containerRef} className="relative w-full">
      {label && (
        <label className="mb-1.5 block text-sm font-medium text-slate-700">
          {label}
        </label>
      )}

      <button
        type="button"
        disabled={disabled}
        onClick={() => setOpen((o) => !o)}
        className={`flex w-full items-center justify-between gap-2 rounded-lg border bg-white px-3.5 py-2.5 text-left text-sm transition-colors focus:outline-none focus:ring-2 disabled:cursor-not-allowed disabled:bg-slate-100 ${
          error
            ? 'border-rose-300 focus:ring-rose-500/20'
            : 'border-slate-300 focus:border-teal-600 focus:ring-teal-500/20'
        }`}
      >
        <span className={`truncate ${displayLabel ? 'text-slate-900' : 'text-slate-400'}`}>
          {isLoading ? 'Loading options...' : displayLabel || placeholder}
        </span>
        <div className="flex items-center gap-1 shrink-0">
          {value && !disabled && (
            <span
              role="button"
              tabIndex={0}
              onClick={(e) => {
                e.stopPropagation();
                onChange('');
                setQuery('');
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.stopPropagation();
                  onChange('');
                }
              }}
              className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
              aria-label="Clear selection"
            >
              <X className="h-3.5 w-3.5" />
            </span>
          )}
          <ChevronDown className="h-4 w-4 text-slate-400" />
        </div>
      </button>

      {error && <p className="mt-1 text-xs text-rose-600">{error}</p>}

      {open && !disabled && (
        <div className="absolute left-0 right-0 z-50 mt-1.5 rounded-xl border border-slate-200 bg-white shadow-xl">
          <div className="border-b border-slate-100 p-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={searchPlaceholder}
                className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-2.5 text-xs text-slate-900 focus:border-teal-600 focus:bg-white focus:outline-none"
              />
            </div>
          </div>

          <div className="max-h-60 overflow-y-auto py-1">
            {isLoading ? (
              <p className="px-3 py-4 text-center text-xs text-slate-500">
                Loading options...
              </p>
            ) : filtered.length === 0 ? (
              <p className="px-3 py-4 text-center text-xs text-slate-500">
                {emptyText}
              </p>
            ) : (
              filtered.map((opt) => {
                const isSelected = opt.value === value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    disabled={opt.disabled}
                    onClick={() => {
                      if (opt.disabled) return;
                      onChange(opt.value);
                      setOpen(false);
                    }}
                    className={`flex w-full items-start justify-between gap-2 px-3 py-2 text-left text-xs transition-colors ${
                      opt.disabled
                        ? 'cursor-not-allowed bg-slate-50/60 opacity-60'
                        : isSelected
                        ? 'bg-teal-50 text-teal-900 hover:bg-teal-50/70'
                        : 'text-slate-700 hover:bg-teal-50/70'
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <p className="font-medium text-slate-900 truncate">{opt.label}</p>
                        {opt.badge && (
                          <span className="rounded-full bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800">
                            {opt.badge}
                          </span>
                        )}
                      </div>
                      {opt.sublabel && (
                        <p className="text-[11px] text-slate-500 truncate">
                          {opt.sublabel}
                        </p>
                      )}
                      {opt.meta && (
                        <p className="mt-0.5 text-[11px] text-slate-500 truncate">
                          {opt.meta}
                        </p>
                      )}
                    </div>
                    {isSelected && <Check className="mt-0.5 h-3.5 w-3.5 text-teal-700 shrink-0" />}
                  </button>
                );
              })
            )}

            {includeOtherOption && (
              <button
                type="button"
                onClick={() => {
                  onChange(otherValue);
                  setOpen(false);
                }}
                className={`flex w-full items-center justify-between border-t border-slate-100 px-3 py-2.5 text-left text-xs font-semibold text-sky-700 hover:bg-sky-50 ${
                  value === otherValue ? 'bg-sky-50' : ''
                }`}
              >
                <span>{otherLabel}</span>
                {value === otherValue && <Check className="h-3.5 w-3.5 text-sky-700" />}
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
