import type { ComponentProps, ReactNode } from "react";
import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function Button({ children, className, ...props }: ComponentProps<"button">) {
  return <button className={twMerge(clsx("button", className))} {...props}>{children}</button>;
}

export function Table({ columns, children }: { columns: string[]; children: ReactNode }) {
  return (
    <table>
      <thead><tr>{columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
  );
}
