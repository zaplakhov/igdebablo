"use client"

import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { BotMessageSquare } from "lucide-react"
import Link from "next/link"
import * as React from "react"
import { useRouter } from "next/navigation"
import { api } from "@/lib/api"
import { getPostAuthRedirect } from "@/lib/auth-routing"
import { useLanguage } from "@/contexts/LanguageContext"
import { useToast } from "@/hooks/use-toast"

const getErrorMessage = (error: unknown, fallback: string) => {
  if (error instanceof Error && error.message) {
    return error.message
  }

  return fallback
}

export default function RegisterPage() {
  const router = useRouter()
  const { toast } = useToast()
  const { t } = useLanguage()
  const [isLoading, setIsLoading] = React.useState(false)
  const [email, setEmail] = React.useState("")
  const [password, setPassword] = React.useState("")
  const [confirmPassword, setConfirmPassword] = React.useState("")

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault()

    if (password !== confirmPassword) {
      toast({
        title: t("common.error"),
        description: t("register.passwordMismatch"),
        variant: "destructive",
      })
      return
    }

    setIsLoading(true)

    try {
      await api.auth.register(email, password)
      await api.auth.login(email, password)
      const user = await api.auth.getMe()
      toast({
        title: t("register.successTitle"),
        description: t("register.successDescription"),
      })
      router.push(getPostAuthRedirect(user))
    } catch (error) {
      toast({
        title: t("register.errorTitle"),
        description: getErrorMessage(error, t("register.errorFallback")),
        variant: "destructive",
      })
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <main className="flex items-center justify-center min-h-screen bg-background p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <div className="flex flex-col items-center text-center space-y-2">
            <BotMessageSquare className="w-10 h-10 text-primary" />
            <CardTitle className="text-3xl font-bold">{t("register.title")}</CardTitle>
          </div>
          <CardDescription className="text-center pt-2">
            {t("register.description")}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleRegister} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="email">{t("register.email")}</Label>
              <Input
                id="email"
                type="email"
                placeholder={t("register.emailPlaceholder")}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                disabled={isLoading}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">{t("register.password")}</Label>
              <Input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                disabled={isLoading}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="confirm-password">{t("register.confirmPassword")}</Label>
              <Input
                id="confirm-password"
                type="password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
                disabled={isLoading}
              />
            </div>
            <Button type="submit" className="w-full" disabled={isLoading}>
              {isLoading ? t("register.submitting") : t("register.submit")}
            </Button>
            <div className="mt-4 text-center text-sm">
              {t("register.haveAccount")} {" "}
              <Link href="/" className="underline">
                {t("register.signIn")}
              </Link>
            </div>
          </form>
        </CardContent>
      </Card>
    </main>
  )
}
