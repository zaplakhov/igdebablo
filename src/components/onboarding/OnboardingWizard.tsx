"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { CheckCircle2, ChevronRight, Loader2 } from "lucide-react"
import { api, WBAccount } from "@/lib/api"
import { useToast } from "@/hooks/use-toast"
import { cn } from "@/lib/utils"
import { Button } from "@/components/ui/button"
import { WBConnectStep } from "./WBConnectStep"
import { CostPriceUploadStep } from "./CostPriceUploadStep"

interface OnboardingWizardProps {
    initialAccounts?: WBAccount[]
    hasCostPrices?: boolean
}

const steps = [
    { id: 1, name: "Подключить Wildberries", description: "Добавьте API токен" },
    { id: 2, name: "Загрузить себестоимость", description: "Загрузите CSV файл" },
]

export function OnboardingWizard({
    initialAccounts = [],
    hasCostPrices = false
}: OnboardingWizardProps) {
    const router = useRouter()
    const { toast } = useToast()
    const [currentStep, setCurrentStep] = React.useState(() => {
        // Определяем начальный шаг на основе данных
        if (initialAccounts.length > 0) return 2
        return 1
    })
    const [isCompleting, setIsCompleting] = React.useState(false)
    const [wbAccounts, setWbAccounts] = React.useState<WBAccount[]>(initialAccounts)
    const [costPriceUploaded, setCostPriceUploaded] = React.useState(hasCostPrices)
    const hasRequestedCompletionRef = React.useRef(false)

    const completeOnboarding = React.useCallback(async (successDescription: string) => {
        setIsCompleting(true)
        try {
            await api.auth.completeOnboarding()
            toast({
                title: "Добро пожаловать!",
                description: successDescription,
            })
            router.replace("/dashboard")
        } catch (error: any) {
            toast({
                title: "Ошибка",
                description: error.message || "Не удалось завершить настройку",
                variant: "destructive",
            })
        } finally {
            setIsCompleting(false)
        }
    }, [router, toast])

    React.useEffect(() => {
        if (wbAccounts.length > 0 && costPriceUploaded && !isCompleting && !hasRequestedCompletionRef.current) {
            hasRequestedCompletionRef.current = true
            void completeOnboarding("Настройка завершена. Переходим к аналитике.")
        }
    }, [completeOnboarding, costPriceUploaded, isCompleting, wbAccounts.length])

    const handleWBConnected = React.useCallback((account: WBAccount) => {
        setWbAccounts((currentAccounts) => {
            if (currentAccounts.some((currentAccount) => currentAccount.id === account.id)) {
                return currentAccounts
            }

            return [...currentAccounts, account]
        })
        setCurrentStep(2)
    }, [])

    const handleCostPriceUploaded = () => {
        setCostPriceUploaded(true)
    }

    const handleComplete = async () => {
        await completeOnboarding("Настройка завершена. Переходим к аналитике.")
    }

    const handleSkipCostPrice = async () => {
        await completeOnboarding("Вы можете загрузить себестоимость позже в Настройках.")
    }

    const canComplete = wbAccounts.length > 0

    return (
        <div className="max-w-2xl mx-auto">
            {/* Progress Steps */}
            <nav aria-label="Progress" className="mb-8">
                <ol className="flex items-center">
                    {steps.map((step, stepIdx) => (
                        <li
                            key={step.id}
                            className={cn(
                                stepIdx !== steps.length - 1 ? "pr-8 sm:pr-20 flex-1" : "",
                                "relative"
                            )}
                        >
                            {step.id < currentStep ? (
                                /* Completed step */
                                <>
                                    <div className="absolute inset-0 flex items-center" aria-hidden="true">
                                        <div className="h-0.5 w-full bg-primary" />
                                    </div>
                                    <div className="relative flex h-10 w-10 items-center justify-center rounded-full bg-primary">
                                        <CheckCircle2 className="h-6 w-6 text-primary-foreground" />
                                    </div>
                                </>
                            ) : step.id === currentStep ? (
                                /* Current step */
                                <>
                                    <div className="absolute inset-0 flex items-center" aria-hidden="true">
                                        <div className="h-0.5 w-full bg-muted" />
                                    </div>
                                    <div className="relative flex h-10 w-10 items-center justify-center rounded-full border-2 border-primary bg-background">
                                        <span className="text-sm font-medium text-primary">{step.id}</span>
                                    </div>
                                </>
                            ) : (
                                /* Upcoming step */
                                <>
                                    <div className="absolute inset-0 flex items-center" aria-hidden="true">
                                        <div className="h-0.5 w-full bg-muted" />
                                    </div>
                                    <div className="relative flex h-10 w-10 items-center justify-center rounded-full border-2 border-muted bg-background">
                                        <span className="text-sm font-medium text-muted-foreground">{step.id}</span>
                                    </div>
                                </>
                            )}
                            <div className="mt-3">
                                <span className={cn(
                                    "text-sm font-medium",
                                    step.id <= currentStep ? "text-primary" : "text-muted-foreground"
                                )}>
                                    {step.name}
                                </span>
                                <p className="text-xs text-muted-foreground">{step.description}</p>
                            </div>
                        </li>
                    ))}
                </ol>
            </nav>

            {/* Step Content */}
            <div className="bg-card rounded-lg border shadow-sm p-6">
                {currentStep === 1 && (
                    <WBConnectStep onConnected={handleWBConnected} />
                )}
                {currentStep === 2 && (
                    <CostPriceUploadStep
                        onUploaded={handleCostPriceUploaded}
                        isUploaded={costPriceUploaded}
                    />
                )}

                {/* Navigation */}
                <div className="mt-6 pt-6 border-t flex justify-between items-center">
                    {currentStep === 2 && (
                        <Button
                            variant="ghost"
                            onClick={handleSkipCostPrice}
                            disabled={isCompleting}
                        >
                            Пропустить
                        </Button>
                    )}
                    {currentStep === 1 && <div />}

                    {currentStep === 2 && (
                        <Button
                            onClick={handleComplete}
                            disabled={!canComplete || isCompleting}
                            className="min-w-[160px]"
                        >
                            {isCompleting ? (
                                <>
                                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                                    Завершаем...
                                </>
                            ) : (
                                <>
                                    Завершить настройку
                                    <ChevronRight className="ml-2 h-4 w-4" />
                                </>
                            )}
                        </Button>
                    )}
                </div>
            </div>
        </div>
    )
}
