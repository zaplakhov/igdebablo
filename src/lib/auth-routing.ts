import type { User } from "@/lib/api"

export function canBypassOnboarding(user: User): boolean {
  return user.is_admin && !user.is_impersonating
}

export function getPostAuthRedirect(user: User): "/dashboard" | "/onboarding" {
  if (canBypassOnboarding(user) || user.onboarding_completed) {
    return "/dashboard"
  }

  return "/onboarding"
}

