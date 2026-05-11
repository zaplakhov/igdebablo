import type {
  NotificationSettingsResponse,
  NotificationSettingsUpdate,
} from "@/types/api-contract"

export const NOTIFICATION_RULE_GROUPS: Record<string, "health" | "marketing" | "catalog"> = {
  critical_net_loss: "health",
  profit_drop: "health",
  ad_cost_overrun: "marketing",
  expense_spike: "marketing",
  returns_spike: "catalog",
  sku_bleeding: "catalog",
  silent_profit_erosion: "health",
}

export type SettingsTabValue = "profile" | "wildberries" | "notifications"

const NOTIFICATION_HASH_TABS: Record<string, SettingsTabValue> = {
  '#profile': 'profile',
  '#wildberries': 'wildberries',
  '#notifications': 'notifications',
  '#notification-control-center': 'notifications',
  '#notification-history': 'notifications',
}

export function getSettingsTabFromHash(hash: string): SettingsTabValue | null {
  return NOTIFICATION_HASH_TABS[hash] ?? null
}

function cloneNotificationSettings(settings: NotificationSettingsResponse): NotificationSettingsResponse {
  return {
    ...settings,
    quiet_hours: { ...settings.quiet_hours },
    digest: { ...settings.digest },
    channel: { ...settings.channel },
    summary: {
      ...settings.summary,
      enabled_rules: [...settings.summary.enabled_rules],
      instant_rules: [...settings.summary.instant_rules],
      business_hours_rules: [...settings.summary.business_hours_rules],
      digest_rules: [...settings.summary.digest_rules],
      quiet_hours: { ...settings.summary.quiet_hours },
      digest: { ...settings.summary.digest },
    },
    rules: settings.rules.map((rule) => ({ ...rule })),
  }
}

export function applyNotificationPreset(settings: NotificationSettingsResponse, preset: string): NotificationSettingsResponse {
  const next = cloneNotificationSettings(settings)
  next.preset = preset

  if (preset === "always_on") {
    next.is_active = true
    next.critical_override = true
    next.quiet_hours.enabled = false
    next.digest.enabled = true
    next.rules = next.rules.map((rule) => ({
      ...rule,
      is_enabled: true,
      delivery_mode: rule.rule_code === "silent_profit_erosion" ? "digest" : "instant",
    }))
    return next
  }

  if (preset === "working_day") {
    next.is_active = true
    next.critical_override = true
    next.quiet_hours.enabled = true
    next.digest.enabled = true
    next.rules = next.rules.map((rule) => ({
      ...rule,
      is_enabled: true,
      delivery_mode:
        rule.rule_code === "critical_net_loss"
          ? "instant"
          : rule.rule_code === "sku_bleeding" || rule.rule_code === "silent_profit_erosion"
            ? "digest"
            : rule.rule_code === "ad_cost_overrun" || rule.rule_code === "profit_drop" || rule.rule_code === "expense_spike" || rule.rule_code === "returns_spike"
            ? "business_hours"
            : rule.delivery_mode,
    }))
    return next
  }

  if (preset === "critical_only") {
    next.is_active = true
    next.critical_override = true
    next.digest.enabled = false
    next.rules = next.rules.map((rule) => ({
      ...rule,
      is_enabled: rule.rule_code === "critical_net_loss",
      delivery_mode: rule.rule_code === "critical_net_loss" ? "instant" : "digest",
    }))
    return next
  }

  if (preset === "digest_only") {
    next.is_active = true
    next.critical_override = false
    next.quiet_hours.enabled = false
    next.digest.enabled = true
    next.rules = next.rules.map((rule) => ({
      ...rule,
      is_enabled: true,
      delivery_mode: "digest",
    }))
  }

  return next
}

export function buildNotificationPayload(settings: NotificationSettingsResponse): NotificationSettingsUpdate {
  return {
    is_active: settings.is_active,
    preset: settings.preset,
    critical_override: settings.critical_override,
    quiet_hours: settings.quiet_hours,
    digest: settings.digest,
    rules: Object.fromEntries(
      settings.rules.map((rule) => [
        rule.rule_code,
        {
          is_enabled: rule.is_enabled,
          delivery_mode: rule.delivery_mode,
          threshold: rule.threshold,
          recovery_threshold: rule.recovery_threshold,
          cooldown_hours: rule.cooldown_hours,
          lookback_days: rule.lookback_days,
          sample_guard: rule.sample_guard,
        },
      ])
    ),
  }
}

function formatPolicyRuleList(ruleCodes: string[], settings: NotificationSettingsResponse | null, t: (key: string) => string) {
  if (!settings) {
    return t('notifications.policyNone')
  }

  const labels = settings.rules
    .filter((rule) => ruleCodes.includes(rule.rule_code) && rule.is_enabled)
    .map((rule) => rule.title)

  return labels.length > 0 ? labels.join(', ') : t('notifications.policyNone')
}

export function buildNotificationPolicySummary(settings: NotificationSettingsResponse | null, t: (key: string) => string) {
  if (!settings) {
    return []
  }

  const quietHours = settings.quiet_hours.enabled
    ? `${settings.quiet_hours.start}-${settings.quiet_hours.end}`
    : t('notifications.policyDisabled')

  const digestTime = settings.digest.enabled
    ? settings.digest.time
    : t('notifications.policyDisabled')

  const instantRules = settings.rules.filter((rule) => rule.is_enabled && rule.delivery_mode === 'instant').map((rule) => rule.rule_code)
  const businessHoursRules = settings.rules.filter((rule) => rule.is_enabled && rule.delivery_mode === 'business_hours').map((rule) => rule.rule_code)
  const digestRules = settings.rules.filter((rule) => rule.is_enabled && rule.delivery_mode === 'digest').map((rule) => rule.rule_code)

  return [
    t('notifications.policyInstant').replace('{value}', formatPolicyRuleList(instantRules, settings, t)),
    t('notifications.policyBusinessHours').replace('{value}', formatPolicyRuleList(businessHoursRules, settings, t)),
    t('notifications.policyDigest').replace('{value}', formatPolicyRuleList(digestRules, settings, t)),
    t('notifications.policyQuietHours').replace('{value}', quietHours),
    t('notifications.policyDigestTime').replace('{value}', digestTime),
    t('notifications.policyCriticalOverride').replace('{value}', settings.critical_override ? t('notifications.policyEnabled') : t('notifications.policyDisabled')),
  ]
}
