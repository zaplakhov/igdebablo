"use client"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { api, User } from "@/lib/api"
import { MoreHorizontal, Ban, CheckCircle, UserPlus, Copy, Check, AlertCircle } from "lucide-react"
import * as React from "react"
import { useToast } from "@/hooks/use-toast"
import { useRouter } from "next/navigation"
import { checkAuth } from "@/lib/auth"
import { useLanguage } from "@/contexts/LanguageContext"

export default function AdminPage() {
  const router = useRouter()
  const { toast } = useToast()
  const { t } = useLanguage()
  const [users, setUsers] = React.useState<User[]>([]);
  const [isLoading, setIsLoading] = React.useState(true);
  const [currentUser, setCurrentUser] = React.useState<User | null>(null);
  const [isCreateDialogOpen, setIsCreateDialogOpen] = React.useState(false);
  const [isCreating, setIsCreating] = React.useState(false);
  const [newUserEmail, setNewUserEmail] = React.useState("");
  const [newUserPassword, setNewUserPassword] = React.useState("");
  const [passwordCopied, setPasswordCopied] = React.useState(false);

  // Генерация сложного пароля
  const generatePassword = () => {
    const length = 16;
    const charset = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*";
    let password = "";
    // Гарантируем наличие хотя бы одной буквы, цифры и спецсимвола
    password += "abcdefghijklmnopqrstuvwxyz"[Math.floor(Math.random() * 26)];
    password += "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[Math.floor(Math.random() * 26)];
    password += "0123456789"[Math.floor(Math.random() * 10)];
    password += "!@#$%^&*"[Math.floor(Math.random() * 8)];
    
    // Заполняем остаток случайными символами
    for (let i = password.length; i < length; i++) {
      password += charset[Math.floor(Math.random() * charset.length)];
    }
    
    // Перемешиваем символы
    return password.split('').sort(() => Math.random() - 0.5).join('');
  };

  // Генерация пароля при открытии диалога
  React.useEffect(() => {
    if (isCreateDialogOpen) {
      setNewUserPassword(generatePassword());
      setPasswordCopied(false);
      setNewUserEmail(""); // Очищаем email при открытии
    }
  }, [isCreateDialogOpen]);

  const handleCopyPassword = () => {
    navigator.clipboard.writeText(newUserPassword);
    setPasswordCopied(true);
    setTimeout(() => setPasswordCopied(false), 2000);
  };

  const handleRegeneratePassword = () => {
    setNewUserPassword(generatePassword());
    setPasswordCopied(false);
  };

  // Проверка аутентификации и прав администратора
  React.useEffect(() => {
    const check = async () => {
      const isAuth = await checkAuth()
      if (!isAuth) {
        router.push("/")
        return
      }

      try {
        const user = await api.auth.getMe()
        setCurrentUser(user)
        if (!user.is_admin) {
          toast({
            title: t('admin.accessDenied'),
            description: t('admin.accessDeniedDescription'),
            variant: "destructive",
          })
          router.push("/dashboard")
          return
        }
      } catch {
        router.push("/")
      }
    }
    check()
  }, [router, toast, t])

  // Загрузка пользователей
  React.useEffect(() => {
    const loadUsers = async () => {
      if (!currentUser?.is_admin) return

      setIsLoading(true)
      try {
        const data = await api.users.getAll()
        setUsers(data.users)
      } catch (error: any) {
        toast({
          title: t('admin.loadError'),
          description: error.message || t('admin.loadErrorDescription'),
          variant: "destructive",
        })
      } finally {
        setIsLoading(false)
      }
    }

    if (currentUser?.is_admin) {
      loadUsers()
    }
  }, [currentUser, toast, t])

  const handleBlockUser = async (userId: number) => {
    try {
      await api.users.block(userId)
      toast({
        title: t('common.success'),
        description: t('admin.blockSuccess'),
      })
      // Перезагружаем список
      const data = await api.users.getAll()
      setUsers(data.users)
    } catch (error: any) {
      toast({
        title: t('common.error'),
        description: error.message || t('admin.blockError'),
        variant: "destructive",
      })
    }
  }

  const handleUnblockUser = async (userId: number) => {
    try {
      await api.users.unblock(userId)
      toast({
        title: t('common.success'),
        description: t('admin.unblockSuccess'),
      })
      // Перезагружаем список
      const data = await api.users.getAll()
      setUsers(data.users)
    } catch (error: any) {
      toast({
        title: t('common.error'),
        description: error.message || t('admin.unblockError'),
        variant: "destructive",
      })
    }
  }

  const handleCreateUser = async () => {
    if (!newUserEmail.trim() || !newUserPassword.trim()) {
      toast({
        title: t('common.error'),
        description: "Заполните все поля",
        variant: "destructive",
      })
      return
    }

    if (newUserPassword.length < 6) {
      toast({
        title: t('common.error'),
        description: t('admin.passwordMinLength'),
        variant: "destructive",
      })
      return
    }

    setIsCreating(true)
    try {
      await api.users.create({
        email: newUserEmail.trim(),
        password: newUserPassword,
      })
      toast({
        title: t('common.success'),
        description: t('admin.userCreated'),
      })
      setIsCreateDialogOpen(false)
      setNewUserEmail("")
      setNewUserPassword("")
      // Перезагружаем список
      const data = await api.users.getAll()
      setUsers(data.users)
    } catch (error: any) {
      toast({
        title: t('common.error'),
        description: error.message || t('admin.userCreateError'),
        variant: "destructive",
      })
    } finally {
      setIsCreating(false)
    }
  }

   return (
     <div className="space-y-8">
       <div className="flex items-center justify-between">
         <div>
           <h1 className="text-3xl font-bold">{t('admin.title')}</h1>
           <p className="text-muted-foreground">{t('admin.description')}</p>
         </div>

         <div className="flex items-center gap-2">
           <Button onClick={() => router.push('/admin/analysis')} variant="outline">
             <AlertCircle className="mr-2 h-4 w-4" />
             {t('adminAnalysis.title')}
           </Button>
           <Button onClick={() => setIsCreateDialogOpen(true)}>
             <UserPlus className="mr-2 h-4 w-4" />
             {t('admin.addUser')}
           </Button>
         </div>
       </div>

      <Card>
        <CardHeader>
          <CardTitle>{t('admin.users')}</CardTitle>
          <CardDescription>{t('admin.usersDescription')}</CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t('admin.id')}</TableHead>
                <TableHead>{t('admin.email')}</TableHead>
                <TableHead>{t('admin.status')}</TableHead>
                <TableHead>{t('admin.admin')}</TableHead>
                <TableHead>
                  <span className="sr-only">{t('admin.actions')}</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {isLoading ? (
                <TableRow>
                  <TableCell colSpan={5} className="text-center py-8">
                    {t('admin.loading')}
                  </TableCell>
                </TableRow>
              ) : users.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={5} className="text-center py-8 text-muted-foreground">
                    {t('admin.noUsers')}
                  </TableCell>
                </TableRow>
              ) : (
                users.map((user) => (
                  <TableRow key={user.id}>
                    <TableCell className="font-medium">#{user.id}</TableCell>
                    <TableCell className="text-muted-foreground">
                      {user.email}
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={user.is_active ? "outline" : "destructive"}
                        className={user.is_active ? "border-green-500 text-green-600" : ""}
                      >
                        {user.is_active ? t('admin.active') : t('admin.blocked')}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      {user.is_admin && (
                        <Badge variant="outline" className="border-blue-500 text-blue-600">
                          {t('common.admin')}
                        </Badge>
                      )}
                    </TableCell>
                    <TableCell>
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild={true}>
                          <Button
                            aria-haspopup="true"
                            size="icon"
                            variant="ghost"
                            disabled={user.id === currentUser?.id}
                          >
                            <MoreHorizontal className="h-4 w-4" />
                            <span className="sr-only">{t('admin.actions')}</span>
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          <DropdownMenuLabel>{t('admin.actions')}</DropdownMenuLabel>
                          <DropdownMenuItem
                            onClick={() => user.is_active ? handleBlockUser(user.id) : handleUnblockUser(user.id)}
                          >
                            {user.is_active ? (
                              <>
                                <Ban className="mr-2 h-4 w-4" /> {t('admin.block')}
                              </>
                            ) : (
                              <>
                                <CheckCircle className="mr-2 h-4 w-4" /> {t('admin.unblock')}
                              </>
                            )}
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* Диалог создания пользователя */}
      <Dialog open={isCreateDialogOpen} onOpenChange={setIsCreateDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t('admin.createUser')}</DialogTitle>
            <DialogDescription>
              {t('admin.createUserDescription')}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <Label htmlFor="new-user-email">{t('admin.email')}</Label>
              <Input
                id="new-user-email"
                type="email"
                placeholder="user@example.com"
                value={newUserEmail}
                onChange={(e) => setNewUserEmail(e.target.value)}
                disabled={isCreating}
              />
            </div>
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label htmlFor="new-user-password">{t('admin.password')}</Label>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={handleRegeneratePassword}
                  disabled={isCreating}
                  className="h-7 text-xs"
                >
                  {t('admin.regeneratePassword')}
                </Button>
              </div>
              <div className="flex items-center gap-2">
                <Input
                  id="new-user-password"
                  type="text"
                  value={newUserPassword}
                  readOnly
                  disabled={isCreating}
                  className="font-mono text-sm"
                />
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  onClick={handleCopyPassword}
                  disabled={isCreating}
                >
                  {passwordCopied ? (
                    <Check className="h-4 w-4 text-green-600" />
                  ) : (
                    <Copy className="h-4 w-4" />
                  )}
                </Button>
              </div>
              {passwordCopied && (
                <p className="text-xs text-green-600">{t('admin.passwordCopied')}</p>
              )}
              <p className="text-xs text-muted-foreground">
                {t('admin.passwordMinLength')}
              </p>
            </div>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => {
                setIsCreateDialogOpen(false)
                setNewUserEmail("")
                setNewUserPassword("")
              }}
              disabled={isCreating}
            >
              {t('common.cancel')}
            </Button>
            <Button onClick={handleCreateUser} disabled={isCreating}>
              {isCreating ? t('common.loading') : t('admin.createUser')}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
