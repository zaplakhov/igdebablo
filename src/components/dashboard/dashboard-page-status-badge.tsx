import * as React from "react"

import { cn } from "@/lib/utils"

import { toneClass } from "./dashboard-page-utils"

export function StatusBadge({ status, children }: { status: string; children?: React.ReactNode }) {
  return (
    <span className={cn("inline-flex items-center justify-center rounded-full border px-2.5 py-1 text-center text-xs font-medium leading-tight", toneClass(status))}>
      {children ?? (status === "ok" ? "Норма" : status === "critical" ? "Критично" : "Внимание")}
    </span>
  )
}
