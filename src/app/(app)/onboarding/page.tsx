"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { api, WBAccount } from "@/lib/api"
import { getPostAuthRedirect } from "@/lib/auth-routing"
import { checkAuth } from "@/lib/auth"
import { OnboardingWizard } from "@/components/onboarding"
import { Loader2 } from "lucide-react"

export default function OnboardingPage() {
    const router = useRouter()
    const [isLoading, setIsLoading] = React.useState(true)
    const [wbAccounts, setWbAccounts] = React.useState<WBAccount[]>([])
    const [hasCostPrices, setHasCostPrices] = React.useState(false)

    React.useEffect(() => {
        const loadData = async () => {
            const isAuth = await checkAuth()
            if (!isAuth) {
                router.push("/")
                return
            }

            try {
                // Проверяем, не завершён ли уже онбординг
                const user = await api.auth.getMe()
                const redirectTo = getPostAuthRedirect(user)
                if (redirectTo !== "/onboarding") {
                    router.replace(redirectTo)
                    return
                }

                // Загружаем данные для определения начального шага
                const [accounts, costPriceData] = await Promise.all([
                    api.wb.getAccounts().catch(() => []),
                    api.costPrices.getLastUploadDate().catch(() => ({ has_data: false })),
                ])

                setWbAccounts(accounts)
                setHasCostPrices(costPriceData.has_data)
            } catch (error) {
                console.error("Ошибка загрузки данных онбординга:", error)
            } finally {
                setIsLoading(false)
            }
        }

        loadData()
    }, [router])

    if (isLoading) {
        return (
            <div className="flex items-center justify-center min-h-[60vh]">
                <div className="text-center">
                    <Loader2 className="h-8 w-8 animate-spin mx-auto text-primary" />
                    <p className="mt-4 text-muted-foreground">Загрузка...</p>
                </div>
            </div>
        )
    }

    return (
        <div className="py-8 px-4">
            <div className="text-center mb-8">
                <h1 className="text-3xl font-bold tracking-tight">Добро пожаловать! 👋</h1>
                <p className="text-muted-foreground mt-2">
                    Давайте настроим ваш аккаунт для работы с аналитикой
                </p>
            </div>

            <OnboardingWizard
                initialAccounts={wbAccounts}
                hasCostPrices={hasCostPrices}
            />
        </div>
    )
}
