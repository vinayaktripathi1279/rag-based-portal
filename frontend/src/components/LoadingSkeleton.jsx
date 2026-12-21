export function SkeletonLine({ className = '' }) {
  return <div className={`animate-pulse rounded-lg bg-slate-200/70 ${className}`} />;
}

export function CardSkeleton() {
  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-card space-y-3">
      <SkeletonLine className="h-3.5 w-24" />
      <SkeletonLine className="h-8 w-16" />
      <SkeletonLine className="h-3 w-32" />
    </div>
  );
}

export function TableSkeleton({ rows = 4 }) {
  return (
    <div className="space-y-3 p-4">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex items-center gap-4">
          <SkeletonLine className="h-9 w-9 rounded-xl shrink-0" />
          <div className="flex-1 space-y-2">
            <SkeletonLine className="h-3.5 w-1/2" />
            <SkeletonLine className="h-3 w-1/4" />
          </div>
          <SkeletonLine className="h-6 w-16 rounded-full" />
        </div>
      ))}
    </div>
  );
}
