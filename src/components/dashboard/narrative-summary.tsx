import { Card, CardContent } from '@/components/ui/card'

interface NarrativeSummaryProps {
  summary: string
}

export function NarrativeSummary({ summary }: NarrativeSummaryProps) {
  return (
    <Card className="border-dashed bg-muted/30">
      <CardContent className="p-4 text-sm text-muted-foreground">
        {summary}
      </CardContent>
    </Card>
  )
}
