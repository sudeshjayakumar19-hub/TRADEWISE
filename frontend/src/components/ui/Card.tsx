import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

interface CardProps {
  children: ReactNode;
  className?: string;
}

export function Card({ children, className }: CardProps) {
  return (
    <div
      className={cn(
        "rounded-xl border border-line bg-surface p-5 shadow-sm transition-colors",
        className,
      )}
    >
      {children}
    </div>
  );
}
