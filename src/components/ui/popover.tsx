"use client"

import * as React from "react"
import * as PopoverPrimitive from "@radix-ui/react-popover"

import { cn } from "@/lib/utils"

const Popover = PopoverPrimitive.Root

const PopoverTrigger = PopoverPrimitive.Trigger

const PopoverContent = React.forwardRef<
  React.ElementRef<typeof PopoverPrimitive.Content>,
  React.ComponentPropsWithoutRef<typeof PopoverPrimitive.Content>
>(({ className, align = "center", sideOffset = 4, onPointerDownOutside, onInteractOutside, ...props }, ref) => (
  <PopoverPrimitive.Portal>
    <PopoverPrimitive.Content
      ref={ref}
      align={align}
      sideOffset={sideOffset}
      className={cn(
        "z-50 w-72 rounded-md border bg-popover p-4 text-popover-foreground shadow-md outline-none data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0 data-[state=closed]:zoom-out-95 data-[state=open]:zoom-in-95 data-[side=bottom]:slide-in-from-top-2 data-[side=left]:slide-in-from-right-2 data-[side=right]:slide-in-from-left-2 data-[side=top]:slide-in-from-bottom-2 pointer-events-auto",
        className
      )}
      onPointerDownOutside={(e) => {
        // Блокируем закрытие при клике внутри календаря (react-day-picker v9)
        const target = e.target as HTMLElement
        if (
          target.closest('.rdp-root') ||
          target.closest('.rdp-calendar') ||
          target.closest('.rdp-day') ||
          target.closest('.rdp-day_button') ||
          target.closest('.rdp-month_grid') ||
          target.closest('.rdp-weekday') ||
          target.closest('.rdp-nav') ||
          target.closest('.rdp-button_previous') ||
          target.closest('.rdp-button_next') ||
          target.closest('.rdp-chevron') ||
          target.closest('[role="gridcell"]') ||
          target.closest('[role="grid"]')
        ) {
          e.preventDefault()
          return
        }
        onPointerDownOutside?.(e)
      }}
      onInteractOutside={(e) => {
        // Блокируем закрытие при любом взаимодействии с календарем
        const target = e.target as HTMLElement
        if (
          target.closest('.rdp-root') ||
          target.closest('.rdp-calendar') ||
          target.closest('.rdp-day') ||
          target.closest('.rdp-day_button') ||
          target.closest('.rdp-month_grid') ||
          target.closest('.rdp-nav') ||
          target.closest('.rdp-button_previous') ||
          target.closest('.rdp-button_next')
        ) {
          e.preventDefault()
          return
        }
        onInteractOutside?.(e)
      }}
      {...props}
    />
  </PopoverPrimitive.Portal>
))
PopoverContent.displayName = PopoverPrimitive.Content.displayName

export { Popover, PopoverTrigger, PopoverContent }
