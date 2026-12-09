import type { ComponentProps, ReactNode } from "react";
import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function Button({ children, className, ...props }: ComponentProps<"button">) {
  return <button className={twMerge(clsx("button", className))} {...props}>{children}</button>;
}

export function Badge({ className, ...props }: ComponentProps<"span">) {
  return <span className={twMerge(clsx("badge", className))} {...props} />;
}

export function Card({ title, children }: { title: string; children: ReactNode }) {
  return <section className="card"><h2>{title}</h2>{children}</section>;
}

export function Table({ columns, children }: { columns: string[]; children: ReactNode }) {
  return (
    <table>
      <thead><tr>{columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
  );
}
