import type { ReactNode } from "react";
import { AlertCircle, CheckCircle2, Info, TriangleAlert } from "lucide-react";
import { cn } from "@/lib/cn";

type AlertVariant = "info" | "success" | "warning" | "error";

const VARIANT_STYLES: Record<AlertVariant, { container: string; icon: typeof Info }> = {
  info: {
    container: "border-brand/30 bg-brand/10 text-ink",
    icon: Info,
  },
  success: {
    container: "border-bull/30 bg-bull/10 text-ink",
    icon: CheckCircle2,
  },
  warning: {
    container: "border-warning/35 bg-warning/10 text-ink",
    icon: TriangleAlert,
  },
  error: {
    container: "border-bear/35 bg-bear/10 text-ink",
    icon: AlertCircle,
  },
};

const ICON_COLORS: Record<AlertVariant, string> = {
  info: "text-brand",
  success: "text-bull",
  warning: "text-warning",
  error: "text-bear",
};

interface AlertProps {
  variant?: AlertVariant;
  title?: string;
  children: ReactNode;
  className?: string;
}

export function Alert({ variant = "info", title, children, className }: AlertProps) {
  const { container, icon: Icon } = VARIANT_STYLES[variant];
  return (
    <div
      role={variant === "error" ? "alert" : "status"}
      className={cn("flex gap-3 rounded-xl border p-3.5 text-sm", container, className)}
    >
      <Icon className={cn("mt-0.5 h-4 w-4 shrink-0", ICON_COLORS[variant])} aria-hidden="true" />
      <div className="space-y-1">
        {title && <p className="font-semibold text-ink">{title}</p>}
        <div className="text-ink-muted">{children}</div>
      </div>
    </div>
  );
}
