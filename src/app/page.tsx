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
import { useToast } from "@/hooks/use-toast"
import { useLanguage } from "@/contexts/LanguageContext"

const getErrorMessage = (error: unknown, fallback: string) => {
  if (error instanceof Error && error.message) {
    return error.message
  }

  return fallback
}

export default function LoginPage() {
  const router = useRouter()
  const { toast } = useToast()
  const { t, mounted } = useLanguage()
  const [isLoading, setIsLoading] = React.useState(false)
  const [email, setEmail] = React.useState("")
  const [password, setPassword] = React.useState("")

  const handleSignIn = async (e: React.FormEvent) => {
    e.preventDefault()
    setIsLoading(true)

    try {
      await api.auth.login(email, password)
      toast({
        title: "Успешный вход",
        description: "Вы успешно вошли в систему",
      })
      router.push("/dashboard")
    } catch (error) {
      toast({
        title: "Ошибка входа",
        description: getErrorMessage(error, "Неверный email или пароль"),
        variant: "destructive",
      })
    } finally {
      setIsLoading(false)
    }
  }

  if (!mounted) {
    return (
      <main className="flex items-center justify-center min-h-screen bg-background p-4">
        <Card className="w-full max-w-sm">
          <CardHeader>
            <div className="flex flex-col items-center text-center space-y-2">
              <BotMessageSquare className="w-10 h-10 text-primary" />
              <CardTitle className="text-3xl font-bold">И где бабло?</CardTitle>
            </div>
          </CardHeader>
        </Card>
      </main>
    )
  }

  return (
    <main className="flex items-center justify-center min-h-screen bg-background p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <div className="flex flex-col items-center text-center space-y-2">
            <BotMessageSquare className="w-10 h-10 text-primary" />
            <CardTitle className="text-3xl font-bold">И где бабло?</CardTitle>
          </div>
          <CardDescription className="text-center pt-2">
            {t('login.description')}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSignIn} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="email">{t('login.email')}</Label>
              <Input
                id="email"
                type="email"
                placeholder="seller@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                disabled={isLoading}
              />
            </div>
            <div className="space-y-2">
              <div className="flex items-center">
                <Label htmlFor="password">{t('login.password')}</Label>
              </div>
              <Input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                disabled={isLoading}
              />
            </div>
            <Button type="submit" className="w-full" disabled={isLoading}>
              {isLoading ? t('login.submitting') : t('login.submit')}
            </Button>
            <div className="mt-4 text-center text-sm">
              {t('login.haveAccount')}{" "}
              <Link href="/register" className="underline">
                {t('login.register')}
              </Link>
            </div>
          </form>
        </CardContent>
      </Card>
    </main>
  )
}
