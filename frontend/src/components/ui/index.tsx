import type { ReactNode } from 'react';

/* ============================================================
   Shared UI Primitives — PathForge Neumorphic Design System
   ============================================================ */

// ── Loading ──────────────────────────────────────────────────

export function LoadingState({ message = 'Loading...' }: { message?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-20 animate-fade-in">
      <div className="neu-inset-deep w-20 h-20 rounded-full flex items-center justify-center mb-5">
        <div className="relative w-10 h-10">
          <div
            className="absolute inset-0 rounded-full border-[3px] border-transparent"
            style={{
              borderTopColor: 'var(--accent)',
              animation: 'spin 0.8s linear infinite',
            }}
          />
          <div
            className="absolute inset-1.5 rounded-full border-[3px] border-transparent"
            style={{
              borderBottomColor: 'var(--accent-warm)',
              animation: 'spin 1.2s linear infinite reverse',
            }}
          />
        </div>
      </div>
      <p className="text-muted text-sm">{message}</p>
      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
    </div>
  );
}

// ── Empty State ──────────────────────────────────────────────

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center animate-fade-in">
      {icon && (
        <div className="neu-inset-deep w-16 h-16 rounded-full flex items-center justify-center mb-5">
          <span className="text-2xl opacity-70">{icon}</span>
        </div>
      )}
      <h3 className="text-lg mb-2" style={{ fontFamily: 'var(--font-display)' }}>
        {title}
      </h3>
      {description && <p className="text-muted text-sm max-w-md mb-6">{description}</p>}
      {action}
    </div>
  );
}

// ── Error State ──────────────────────────────────────────────

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center animate-fade-in">
      <div className="neu-inset-deep w-14 h-14 rounded-full flex items-center justify-center mb-5">
        <span className="text-danger text-xl font-semibold">!</span>
      </div>
      <p className="text-muted text-sm max-w-md mb-5">{message}</p>
      {onRetry && (
        <button onClick={onRetry} className="neu-btn px-6 py-2.5 text-sm font-medium">
          Try Again
        </button>
      )}
    </div>
  );
}

// ── Soft Button (presses into the surface when clicked) ─────

export function GlassButton({
  children,
  onClick,
  variant = 'default',
  size = 'md',
  disabled = false,
  className = '',
  type = 'button',
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: 'default' | 'accent' | 'warm' | 'danger' | 'ghost';
  size?: 'sm' | 'md' | 'lg';
  disabled?: boolean;
  className?: string;
  type?: 'button' | 'submit';
}) {
  const sizeClasses = {
    sm: 'px-4 py-2 text-xs',
    md: 'px-6 py-3 text-sm',
    lg: 'px-9 py-4 text-base',
  };

  const variantColor: Record<string, string | undefined> = {
    default: undefined,
    accent: 'var(--accent-strong)',
    warm: 'var(--accent-warm)',
    danger: 'var(--danger)',
    ghost: 'var(--muted-foreground)',
  };

  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`
        ${variant === 'ghost' ? 'bg-transparent shadow-none hover:opacity-80 transition-all duration-300 ease-in-out cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed rounded-[14px]' : 'neu-btn'}
        ${sizeClasses[size]}
        font-semibold
        ${className}
      `}
      style={{ color: variantColor[variant] || 'var(--foreground)' }}
    >
      {children}
    </button>
  );
}

// ── Badge — soft pressed pill ────────────────────────────────

export function Badge({
  children,
  variant = 'default',
  className = '',
}: {
  children: ReactNode;
  variant?: 'default' | 'accent' | 'success' | 'warning' | 'danger' | 'info';
  className?: string;
}) {
  const colors: Record<string, { bg: string; text: string }> = {
    default: { bg: 'var(--surface)', text: 'var(--muted-foreground)' },
    accent: { bg: 'var(--accent-soft)', text: 'var(--accent-strong)' },
    success: { bg: 'var(--success-soft)', text: 'var(--success)' },
    warning: { bg: 'var(--warning-soft)', text: 'var(--warning)' },
    danger: { bg: 'var(--danger-soft)', text: 'var(--danger)' },
    info: { bg: 'var(--info-soft)', text: 'var(--info)' },
  };

  const c = colors[variant] || colors.default;

  return (
    <span
      className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-medium ${className}`}
      style={{
        background: c.bg,
        color: c.text,
        boxShadow: 'var(--shadow-in-sm)',
      }}
    >
      {children}
    </span>
  );
}

// ── Feasibility Badge — always positively framed ─────────────

export function FeasibilityBadge({ status }: { status: string }) {
  const map: Record<string, { variant: 'success' | 'warning' | 'info' | 'default'; label: string }> = {
    feasible: { variant: 'success', label: 'On Track' },
    tight: { variant: 'warning', label: 'Ambitious Pace' },
    infeasible: { variant: 'info', label: 'Needs More Time' },
    unknown: { variant: 'default', label: 'Set Your Hours' },
  };
  const info = map[status] || { variant: 'default' as const, label: status };
  return <Badge variant={info.variant}>{info.label}</Badge>;
}

// ── Priority Badge ───────────────────────────────────────────

export function PriorityBadge({ priority }: { priority: number }) {
  const v = priority >= 0.7 ? 'danger' : priority >= 0.4 ? 'warning' : 'default';
  const label = priority >= 0.7 ? 'High' : priority >= 0.4 ? 'Medium' : 'Low';
  return (
    <Badge variant={v as 'danger' | 'warning' | 'default'}>
      P: {label}
    </Badge>
  );
}

// ── Progress Bar — inset track with raised fill ──────────────

export function ProgressBar({
  value,
  max = 1,
  size = 'md',
  showLabel = false,
  color,
  className = '',
}: {
  value: number;
  max?: number;
  size?: 'sm' | 'md';
  showLabel?: boolean;
  color?: string;
  className?: string;
}) {
  const pct = Math.min(100, Math.max(0, (value / max) * 100));
  const h = size === 'sm' ? 'h-2' : 'h-3';
  const bg = color || 'var(--accent)';

  return (
    <div className={`w-full ${className}`}>
      {showLabel && (
        <div className="flex justify-between mb-1">
          <span className="text-xs text-muted">{Math.round(pct)}%</span>
        </div>
      )}
      <div
        className={`w-full ${h} rounded-full overflow-hidden`}
        style={{ background: 'var(--surface)', boxShadow: 'var(--shadow-in-sm)' }}
      >
        <div
          className={`${h} rounded-full transition-all duration-700 ease-in-out`}
          style={{
            width: `${pct}%`,
            background: `linear-gradient(90deg, ${bg}, ${bg}cc)`,
            animation: 'progress-fill 1s ease-in-out',
          }}
        />
      </div>
    </div>
  );
}

// ── Modal ────────────────────────────────────────────────────

export function Modal({
  open,
  onClose,
  title,
  children,
  size = 'md',
}: {
  open: boolean;
  onClose: () => void;
  title?: string;
  children: ReactNode;
  size?: 'sm' | 'md' | 'lg';
}) {
  if (!open) return null;

  const widthMap = { sm: '420px', md: '560px', lg: '720px' };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 animate-fade-in"
      style={{ background: 'rgba(47, 58, 82, 0.35)' }}
      onClick={onClose}
    >
      <div
        className="animate-fade-rise max-h-[85vh] overflow-y-auto"
        style={{
          width: '100%',
          maxWidth: widthMap[size],
          borderRadius: '20px',
          padding: '24px 28px',
          background: 'var(--surface)',
          boxShadow: 'var(--shadow-out-lg)',
        }}
        onClick={(e) => e.stopPropagation()}
      >
        {title && (
          <div className="flex items-center justify-between mb-5">
            <h3 style={{ fontFamily: 'var(--font-display)' }}>{title}</h3>
            <button
              onClick={onClose}
              className="neu-circle w-9 h-9 flex items-center justify-center cursor-pointer text-muted hover:text-[var(--foreground)]"
              aria-label="Close"
            >
              ×
            </button>
          </div>
        )}
        {children}
      </div>
    </div>
  );
}

// ── Drawer ───────────────────────────────────────────────────

export function Drawer({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title?: string;
  children: ReactNode;
}) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end animate-fade-in"
      style={{ background: 'rgba(47, 58, 82, 0.35)' }}
      onClick={onClose}
    >
      <div
        className="h-full w-full max-w-lg overflow-y-auto animate-slide-right"
        style={{
          background: 'var(--surface)',
          boxShadow: '-14px 0 32px rgba(163, 177, 198, 0.55)',
          padding: '28px',
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between mb-7">
          <h3 style={{ fontFamily: 'var(--font-display)' }}>{title}</h3>
          <button
            onClick={onClose}
            className="neu-circle w-9 h-9 flex items-center justify-center cursor-pointer text-muted hover:text-[var(--foreground)]"
            aria-label="Close drawer"
          >
            ×
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
