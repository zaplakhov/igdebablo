import { DashboardHeroSummary } from '@/components/dashboard/dashboard-hero-summary'
import { DashboardKpiGrid } from '@/components/dashboard/dashboard-kpi-grid'
import { DashboardWhatChanged } from '@/components/dashboard/dashboard-what-changed'
import { DashboardExpenseStructureSection } from '@/components/dashboard/dashboard-expense-structure-section'
import { DashboardAdsMiniPnlSection } from '@/components/dashboard/dashboard-ads-mini-pnl-section'
import { DashboardWaterfallSection } from '@/components/dashboard/dashboard-waterfall-section'
import { DashboardTopLeaksSection } from '@/components/dashboard/dashboard-top-leaks-section'
import type {
  DashboardAdsMiniPnlV2,
  DashboardExpenseStructureV2,
  DashboardKpiSummaryV2,
  DashboardProfitWaterfallV2,
  DashboardTopLeaksV2,
} from '@/types/api-contract'

interface DashboardPageShellProps {
  summary: DashboardKpiSummaryV2
  waterfall: DashboardProfitWaterfallV2 | null
  expenseStructure: DashboardExpenseStructureV2 | null
  topLeaks: DashboardTopLeaksV2 | null
  adsMiniPnl: DashboardAdsMiniPnlV2 | null
}

export function DashboardPageShell({ summary, waterfall, expenseStructure, topLeaks, adsMiniPnl }: DashboardPageShellProps) {
  return (
    <div className="space-y-4">
      <DashboardHeroSummary summary={summary.hero_summary} />
      <DashboardWhatChanged whatChanged={summary.what_changed} priorityActions={summary.priority_actions} />
      <DashboardKpiGrid cards={summary.cards} />
      {waterfall ? <DashboardWaterfallSection data={waterfall} /> : null}
      {expenseStructure ? <DashboardExpenseStructureSection data={expenseStructure} /> : null}
      {topLeaks ? <DashboardTopLeaksSection data={topLeaks} /> : null}
      {adsMiniPnl ? <DashboardAdsMiniPnlSection data={adsMiniPnl} /> : null}
    </div>
  )
}
