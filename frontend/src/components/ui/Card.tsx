import type { HTMLAttributes, ReactNode } from "react";
import { cn } from "@/lib/cn";

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
  className?: string;
}

export function Card({ children, className, ...rest }: CardProps) {
  return (
    <div
      {...rest}
      className={cn(
        "rounded-xl border border-line bg-surface p-[var(--card-pad,1.25rem)] shadow-sm transition-colors",
        className,
      )}
    >
      {children}
    </div>
  );
}
