"use client";

import dynamic from "next/dynamic";

const Agentation = dynamic(
  () => import("agentation").then((module) => module.Agentation),
  { ssr: false }
);

const endpoint =
  process.env.NEXT_PUBLIC_AGENTATION_ENDPOINT ?? "http://localhost:4747";

export function AgentationProvider() {
  if (
    process.env.NODE_ENV !== "development" ||
    process.env.NEXT_PUBLIC_AGENTATION_ENABLED !== "true"
  ) {
    return null;
  }

  return <Agentation endpoint={endpoint} />;
}
