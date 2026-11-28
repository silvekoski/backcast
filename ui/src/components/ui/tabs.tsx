import { Tabs as TabsPrimitive } from "radix-ui";
import type { ComponentProps } from "react";
import { cn } from "@/lib";

export const Tabs = TabsPrimitive.Root;
export const TabsContent = TabsPrimitive.Content;

export function TabsList({ className, ...props }: ComponentProps<typeof TabsPrimitive.List>) {
  return <TabsPrimitive.List className={cn("bg-muted inline-flex max-w-full gap-1 overflow-x-auto rounded-xl p-1", className)} {...props} />;
}
export function TabsTrigger({ className, ...props }: ComponentProps<typeof TabsPrimitive.Trigger>) {
  return (
    <TabsPrimitive.Trigger
      className={cn(
        "text-muted-foreground data-[state=active]:bg-card data-[state=active]:text-foreground focus-visible:ring-primary/15 h-8 shrink-0 cursor-pointer rounded-lg px-3 text-sm font-medium outline-none focus-visible:ring-4 data-[state=active]:shadow-sm",
        className,
      )}
      {...props}
    />
  );
}
