"use client"

import * as React from "react"
import { format } from "date-fns"
import { ChevronLeft, ChevronRight } from "lucide-react"
import { DayPicker } from "react-day-picker"
import { ru } from "react-day-picker/locale"

import { cn } from "@/lib/utils"
import { buttonVariants } from "@/components/ui/button"

// Импортируем стили react-day-picker
import "react-day-picker/style.css"

export type CalendarProps = React.ComponentProps<typeof DayPicker>

function Calendar({
  className,
  classNames,
  formatters,
  showOutsideDays = true,
  weekStartsOn = 1,
  ...props
}: CalendarProps) {
  return (
    <DayPicker
      showOutsideDays={showOutsideDays}
      locale={ru}
      weekStartsOn={weekStartsOn}
      formatters={{
        formatCaption: (month) => format(month, "LLLL yyyy", { locale: ru }),
        formatWeekdayName: (weekday) => format(weekday, "EEEEEE", { locale: ru }),
        ...formatters,
      }}
      className={cn("rdp-calendar p-3", className)}
      classNames={{
        months: "rdp-months flex flex-col sm:flex-row gap-4",
        month: "rdp-month space-y-4",
        month_caption: "rdp-month_caption flex justify-center pt-1 relative items-center h-10",
        caption_label: "rdp-caption_label text-sm font-medium",
        nav: "rdp-nav flex items-center gap-1",
        button_previous: cn(
          buttonVariants({ variant: "outline" }),
          "rdp-button_previous h-7 w-7 bg-transparent p-0 opacity-50 hover:opacity-100 absolute left-1"
        ),
        button_next: cn(
          buttonVariants({ variant: "outline" }),
          "rdp-button_next h-7 w-7 bg-transparent p-0 opacity-50 hover:opacity-100 absolute right-1"
        ),
        month_grid: "rdp-month_grid w-full border-collapse",
        weekdays: "rdp-weekdays flex",
        weekday: "rdp-weekday text-muted-foreground w-9 font-normal text-[0.8rem] flex items-center justify-center h-9",
        week: "rdp-week flex w-full mt-2",
        day: "rdp-day h-9 w-9 text-center text-sm p-0 relative",
        day_button: cn(
          buttonVariants({ variant: "ghost" }),
          "rdp-day_button h-9 w-9 p-0 font-normal cursor-pointer hover:bg-accent hover:text-accent-foreground"
        ),
        selected: "rdp-selected bg-primary text-primary-foreground hover:bg-primary hover:text-primary-foreground focus:bg-primary focus:text-primary-foreground rounded-md",
        today: "rdp-today bg-accent text-accent-foreground font-semibold rounded-md",
        outside: "rdp-outside text-muted-foreground opacity-50",
        disabled: "rdp-disabled text-muted-foreground opacity-50 cursor-not-allowed",
        range_start: "rdp-range_start",
        range_end: "rdp-range_end",
        range_middle: "rdp-range_middle",
        hidden: "rdp-hidden invisible",
        ...classNames,
      }}
      components={{
        Chevron: ({ orientation }) => {
          if (orientation === "left") {
            return <ChevronLeft className="h-4 w-4" />
          }
          return <ChevronRight className="h-4 w-4" />
        },
      }}
      {...props}
    />
  )
}
Calendar.displayName = "Calendar"

export { Calendar }
