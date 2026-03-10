"use client"

import * as React from "react"
import { Ban, Check, CheckCircle, Copy, Key, LogIn, MoreHorizontal, Shield, Trash2, UserPlus } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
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
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { useToast } from "@/hooks/use-toast"
import { api, User, UserGroup } from "@/lib/api"
import { cn } from "@/lib/utils"

type AdminUserFilter = "all" | "active" | "blocked" | "admins" | "onboarding_pending"

interface AdminUsersWorkspaceProps {
  users: User[]
  currentUser: User | null
  isLoading: boolean
  error: string | null
  createRequestVersion: number
  onReload: () => Promise<void>
  onSummaryRefresh: () => Promise<void>
  onImpersonate: (user: User) => Promise<void>
  t: (key: string) => string
}

function generatePassword() {
  const groups = [
    "abcdefghijklmnopqrstuvwxyz",
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "0123456789",
    "!@#$%^&*",
  ]
  const allChars = groups.join("")
  const randomIndex = (max: number) => crypto.getRandomValues(new Uint32Array(1))[0] % max
  const passwordChars = groups.map((group) => group[randomIndex(group.length)])

  for (let index = passwordChars.length; index < 16; index += 1) {
    passwordChars.push(allChars[randomIndex(allChars.length)])
  }

  for (let index = passwordChars.length - 1; index > 0; index -= 1) {
    const swapIndex = randomIndex(index + 1)
    const current = passwordChars[index]
    passwordChars[index] = passwordChars[swapIndex]
    passwordChars[swapIndex] = current
  }

  return passwordChars.join("")
}

function copyText(value: string) {
  return navigator.clipboard.writeText(value)
}

function getUserGroupBadgeClass(group: UserGroup) {
  switch (group) {
    case "admin":
      return "border-blue-500 text-blue-700"
    case "moderator":
      return "border-amber-500 text-amber-700"
    case "subscription":
      return "border-emerald-500 text-emerald-700"
    case "free":
    default:
      return "border-slate-400 text-slate-700"
  }
}

function getUserGroupLabel(group: UserGroup, t: (key: string) => string) {
  switch (group) {
    case "admin":
      return t("admin.groupAdmin")
    case "moderator":
      return t("admin.groupModerator")
    case "subscription":
      return t("admin.groupSubscription")
    case "free":
    default:
      return t("admin.groupFree")
  }
}

function UserActionsMenu({
  user,
  onBlock,
  onChangePassword,
  onChangeGroup,
  onDelete,
  onImpersonate,
  canManageUsers,
  canChangeGroups,
  canImpersonate,
  t,
}: {
  user: User
  onBlock: () => void
  onChangePassword: () => void
  onChangeGroup: () => void
  onDelete: () => void
  onImpersonate: () => void
  canManageUsers: boolean
  canChangeGroups: boolean
  canImpersonate: boolean
  t: (key: string) => string
}) {
  const [open, setOpen] = React.useState(false)
  const hasActions = canManageUsers || canChangeGroups || canImpersonate

  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger asChild={true}>
        <Button aria-haspopup="true" size="icon" variant="ghost" disabled={!hasActions}>
          <MoreHorizontal className="h-4 w-4" />
          <span className="sr-only">{t("admin.actions")}</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" onCloseAutoFocus={(event) => event.preventDefault()}>
        <DropdownMenuLabel>{t("admin.actions")}</DropdownMenuLabel>
        {canChangeGroups ? (
          <DropdownMenuItem onSelect={(event) => { event.preventDefault(); setOpen(false); setTimeout(onChangeGroup, 100) }}>
            <Shield className="mr-2 h-4 w-4" /> {t("admin.changeGroup")}
          </DropdownMenuItem>
        ) : null}
        {canImpersonate ? (
          <DropdownMenuItem onSelect={(event) => { event.preventDefault(); setOpen(false); setTimeout(onImpersonate, 100) }}>
            <LogIn className="mr-2 h-4 w-4" /> {t("admin.impersonateUser")}
          </DropdownMenuItem>
        ) : null}
        {canManageUsers ? (
          <>
            {canImpersonate ? <DropdownMenuSeparator /> : null}
            <DropdownMenuItem onSelect={(event) => { event.preventDefault(); setOpen(false); onBlock() }}>
              {user.is_active ? <><Ban className="mr-2 h-4 w-4" /> {t("admin.block")}</> : <><CheckCircle className="mr-2 h-4 w-4" /> {t("admin.unblock")}</>}
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={(event) => { event.preventDefault(); setOpen(false); setTimeout(onChangePassword, 100) }}>
              <Key className="mr-2 h-4 w-4" /> {t("admin.changePassword")}
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={(event) => { event.preventDefault(); setOpen(false); setTimeout(onDelete, 100) }} className="text-destructive focus:text-destructive">
              <Trash2 className="mr-2 h-4 w-4" /> {t("admin.deleteUser")}
            </DropdownMenuItem>
          </>
        ) : null}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

export function AdminUsersWorkspace({
  users,
  currentUser,
  isLoading,
  error,
  createRequestVersion,
  onReload,
  onSummaryRefresh,
  onImpersonate,
  t,
}: AdminUsersWorkspaceProps) {
  const { toast } = useToast()
  const [activeFilter, setActiveFilter] = React.useState<AdminUserFilter>("all")
  const [isCreateDialogOpen, setIsCreateDialogOpen] = React.useState(false)
  const [isCreating, setIsCreating] = React.useState(false)
  const [newUserEmail, setNewUserEmail] = React.useState("")
  const [newUserPassword, setNewUserPassword] = React.useState("")
  const [passwordCopied, setPasswordCopied] = React.useState(false)
  const [isChangePasswordDialogOpen, setIsChangePasswordDialogOpen] = React.useState(false)
  const [selectedUserId, setSelectedUserId] = React.useState<number | null>(null)
  const [selectedUserEmail, setSelectedUserEmail] = React.useState("")
  const [changePasswordValue, setChangePasswordValue] = React.useState("")
  const [changePasswordCopied, setChangePasswordCopied] = React.useState(false)
  const [isChangingPassword, setIsChangingPassword] = React.useState(false)
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = React.useState(false)
  const [userToDelete, setUserToDelete] = React.useState<{ id: number; email: string } | null>(null)
  const [isDeleting, setIsDeleting] = React.useState(false)
  const [isChangeGroupDialogOpen, setIsChangeGroupDialogOpen] = React.useState(false)
  const [userToChangeGroup, setUserToChangeGroup] = React.useState<User | null>(null)
  const [selectedGroup, setSelectedGroup] = React.useState<UserGroup | "">("")
  const [isChangingGroup, setIsChangingGroup] = React.useState(false)

  React.useEffect(() => {
    if (createRequestVersion > 0) {
      setIsCreateDialogOpen(true)
    }
  }, [createRequestVersion])

  React.useEffect(() => {
    if (isCreateDialogOpen) {
      setNewUserPassword(generatePassword())
      setPasswordCopied(false)
      setNewUserEmail("")
    }
  }, [isCreateDialogOpen])

  React.useEffect(() => {
    if (isChangePasswordDialogOpen && selectedUserId) {
      setChangePasswordValue(generatePassword())
      setChangePasswordCopied(false)
    }
  }, [isChangePasswordDialogOpen, selectedUserId])

  React.useEffect(() => {
    if (isChangeGroupDialogOpen && userToChangeGroup) {
      setSelectedGroup(userToChangeGroup.user_group)
    }
  }, [isChangeGroupDialogOpen, userToChangeGroup])

  const refreshAfterMutation = React.useCallback(async () => {
    await onReload()
    await onSummaryRefresh()
  }, [onReload, onSummaryRefresh])

  const filterConfig = React.useMemo(() => ([
    { key: "all" as const, label: t("admin.filterAll"), count: users.length },
    { key: "active" as const, label: t("admin.filterActive"), count: users.filter((user) => user.is_active).length },
    { key: "blocked" as const, label: t("admin.filterBlocked"), count: users.filter((user) => !user.is_active).length },
    { key: "admins" as const, label: t("admin.filterAdmins"), count: users.filter((user) => user.user_group === "admin").length },
    { key: "onboarding_pending" as const, label: t("admin.filterOnboardingPending"), count: users.filter((user) => !user.onboarding_completed).length },
  ]), [t, users])

  const filteredUsers = React.useMemo(() => {
    switch (activeFilter) {
      case "active":
        return users.filter((user) => user.is_active)
      case "blocked":
        return users.filter((user) => !user.is_active)
      case "admins":
        return users.filter((user) => user.user_group === "admin")
      case "onboarding_pending":
        return users.filter((user) => !user.onboarding_completed)
      default:
        return users
    }
  }, [activeFilter, users])

  const handleCopyPassword = async (value: string, setCopied: (value: boolean) => void) => {
    await copyText(value)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const handleBlockToggle = async (user: User) => {
    try {
      if (user.is_active) {
        await api.users.block(user.id)
        toast({ title: t("common.success"), description: t("admin.blockSuccess") })
      } else {
        await api.users.unblock(user.id)
        toast({ title: t("common.success"), description: t("admin.unblockSuccess") })
      }
      await refreshAfterMutation()
    } catch (issue: any) {
      toast({ title: t("common.error"), description: issue.message || t(user.is_active ? "admin.blockError" : "admin.unblockError"), variant: "destructive" })
    }
  }

  const handleCreateUser = async () => {
    if (!newUserEmail.trim() || !newUserPassword.trim()) {
      toast({ title: t("common.error"), description: t("admin.createUserDescription"), variant: "destructive" })
      return
    }
    if (newUserPassword.length < 6) {
      toast({ title: t("common.error"), description: t("admin.passwordMinLength"), variant: "destructive" })
      return
    }
    setIsCreating(true)
    try {
      await api.users.create({ email: newUserEmail.trim(), password: newUserPassword })
      toast({ title: t("common.success"), description: t("admin.userCreated") })
      setIsCreateDialogOpen(false)
      await refreshAfterMutation()
    } catch (issue: any) {
      toast({ title: t("common.error"), description: issue.message || t("admin.userCreateError"), variant: "destructive" })
    } finally {
      setIsCreating(false)
    }
  }

  const handleChangePassword = async () => {
    if (!selectedUserId || !changePasswordValue.trim()) {
      toast({ title: t("common.error"), description: t("admin.passwordMinLength"), variant: "destructive" })
      return
    }
    if (changePasswordValue.length < 6) {
      toast({ title: t("common.error"), description: t("admin.passwordMinLength"), variant: "destructive" })
      return
    }
    setIsChangingPassword(true)
    try {
      await api.users.updatePassword(selectedUserId, changePasswordValue)
      toast({ title: t("common.success"), description: `${t("admin.changePassword")} · ${selectedUserEmail}` })
      setIsChangePasswordDialogOpen(false)
    } catch (issue: any) {
      toast({ title: t("common.error"), description: issue.message || t("admin.changePassword"), variant: "destructive" })
    } finally {
      setIsChangingPassword(false)
    }
  }

  const handleDeleteUser = async () => {
    if (!userToDelete) {
      return
    }
    setIsDeleting(true)
    try {
      await api.users.delete(userToDelete.id)
      toast({ title: t("common.success"), description: `${t("admin.deleteUser")} · ${userToDelete.email}` })
      setIsDeleteDialogOpen(false)
      setUserToDelete(null)
      await refreshAfterMutation()
    } catch (issue: any) {
      toast({ title: t("common.error"), description: issue.message || t("admin.deleteUser"), variant: "destructive" })
    } finally {
      setIsDeleting(false)
    }
  }

  const handleChangeGroup = async () => {
    if (!userToChangeGroup || !selectedGroup) {
      toast({ title: t("common.error"), description: t("admin.selectGroup"), variant: "destructive" })
      return
    }

    setIsChangingGroup(true)
    try {
      await api.users.updateGroup(userToChangeGroup.id, selectedGroup)
      toast({ title: t("common.success"), description: t("admin.changeGroupSuccess") })
      setIsChangeGroupDialogOpen(false)
      setUserToChangeGroup(null)
      setSelectedGroup("")
      await refreshAfterMutation()
    } catch (issue: any) {
      toast({ title: t("common.error"), description: issue.message || t("admin.changeGroupError"), variant: "destructive" })
    } finally {
      setIsChangingGroup(false)
    }
  }

  const canManageUsers = Boolean(currentUser?.can_manage_users)
  const canChangeGroups = Boolean(currentUser?.can_change_user_groups)
  const canStartImpersonation = Boolean(currentUser?.is_superadmin && !currentUser?.is_impersonating)
  const groupOptions: UserGroup[] = ["admin", "moderator", "subscription", "free"]

  return (
    <Card className="border-border/70 bg-card/80">
      <CardHeader className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <CardTitle>{t("admin.users")}</CardTitle>
          <CardDescription>
            {t("admin.usersDescription")} {canStartImpersonation ? t("admin.impersonationGuardHint") : ""}
          </CardDescription>
        </div>
        {canManageUsers ? (
          <Button onClick={() => setIsCreateDialogOpen(true)}>
            <UserPlus className="mr-2 h-4 w-4" />
            {t("admin.createUser")}
          </Button>
        ) : (
          <div className="text-sm text-muted-foreground">{t("admin.permissionsViewOnly")}</div>
        )}
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="flex flex-wrap gap-2">
          {filterConfig.map((filter) => (
            <Button key={filter.key} variant={activeFilter === filter.key ? "default" : "outline"} size="sm" onClick={() => setActiveFilter(filter.key)}>
              {filter.label} <span className="ml-2 text-xs opacity-80">{filter.count}</span>
            </Button>
          ))}
        </div>

        {isLoading ? <div className="h-56 animate-pulse rounded-lg bg-muted/40" /> : null}

        {!isLoading && error ? (
          <div className="rounded-lg border border-dashed p-4">
            <div className="text-sm font-medium">{t("admin.usersUnavailable")}</div>
            <div className="mt-1 text-sm text-muted-foreground">{t("admin.usersUnavailableDescription")}</div>
            <Button variant="outline" className="mt-4" onClick={onReload}>{t("admin.retryUsers")}</Button>
          </div>
        ) : null}

        {!isLoading && !error ? (
          filteredUsers.length === 0 ? (
            <div className="rounded-lg border border-dashed p-6 text-sm text-muted-foreground">{t("admin.noUsersForFilter")}</div>
          ) : (
            <>
              <div className="hidden md:block">
                <Table>
                  <TableHeader>
                      <TableRow>
                        <TableHead>{t("admin.id")}</TableHead>
                        <TableHead>{t("admin.email")}</TableHead>
                        <TableHead>{t("admin.status")}</TableHead>
                        <TableHead>{t("admin.group")}</TableHead>
                        <TableHead><span className="sr-only">{t("admin.actions")}</span></TableHead>
                      </TableRow>
                  </TableHeader>
                  <TableBody>
                    {filteredUsers.map((user) => (
                      <TableRow key={user.id}>
                        <TableCell className="font-medium">#{user.id}</TableCell>
                        <TableCell>{user.email}</TableCell>
                        <TableCell>
                          <Badge variant={user.is_active ? "outline" : "destructive"} className={cn(user.is_active ? "border-emerald-500 text-emerald-700" : undefined)}>
                            {user.is_active ? t("admin.active") : t("admin.blocked")}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          <div className="flex flex-wrap gap-2">
                            <Badge variant="outline" className={getUserGroupBadgeClass(user.user_group)}>
                              {getUserGroupLabel(user.user_group, t)}
                            </Badge>
                            {user.is_superadmin ? <Badge variant="outline">{t("admin.superadmin")}</Badge> : null}
                          </div>
                        </TableCell>
                        <TableCell>
                          <UserActionsMenu
                            user={user}
                            onBlock={() => handleBlockToggle(user)}
                            onChangePassword={() => { setSelectedUserId(user.id); setSelectedUserEmail(user.email); setIsChangePasswordDialogOpen(true) }}
                            onChangeGroup={() => { setUserToChangeGroup(user); setIsChangeGroupDialogOpen(true) }}
                            onImpersonate={() => { void onImpersonate(user) }}
                            onDelete={() => { setUserToDelete({ id: user.id, email: user.email }); setIsDeleteDialogOpen(true) }}
                            canManageUsers={canManageUsers && user.id !== currentUser?.id}
                            canChangeGroups={canChangeGroups && user.id !== currentUser?.id}
                    canImpersonate={canStartImpersonation && user.is_active && user.id !== currentUser?.id}
                            t={t}
                          />
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
              <div className="grid gap-3 md:hidden">
                {filteredUsers.map((user) => (
                  <div key={user.id} className="rounded-lg border border-border/70 p-4">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <div className="font-medium">#{user.id} · {user.email}</div>
                        <div className="mt-2 flex flex-wrap gap-2">
                          <Badge variant={user.is_active ? "outline" : "destructive"} className={cn(user.is_active ? "border-emerald-500 text-emerald-700" : undefined)}>{user.is_active ? t("admin.active") : t("admin.blocked")}</Badge>
                          <Badge variant="outline" className={getUserGroupBadgeClass(user.user_group)}>{getUserGroupLabel(user.user_group, t)}</Badge>
                          {user.is_superadmin ? <Badge variant="outline">{t("admin.superadmin")}</Badge> : null}
                          {!user.onboarding_completed ? <Badge variant="outline">{t("admin.filterOnboardingPending")}</Badge> : null}
                        </div>
                      </div>
                      <UserActionsMenu
                        user={user}
                        onBlock={() => handleBlockToggle(user)}
                        onChangePassword={() => { setSelectedUserId(user.id); setSelectedUserEmail(user.email); setIsChangePasswordDialogOpen(true) }}
                        onChangeGroup={() => { setUserToChangeGroup(user); setIsChangeGroupDialogOpen(true) }}
                        onImpersonate={() => { void onImpersonate(user) }}
                        onDelete={() => { setUserToDelete({ id: user.id, email: user.email }); setIsDeleteDialogOpen(true) }}
                        canManageUsers={canManageUsers && user.id !== currentUser?.id}
                        canChangeGroups={canChangeGroups && user.id !== currentUser?.id}
                        canImpersonate={canStartImpersonation && user.is_active && user.id !== currentUser?.id}
                        t={t}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </>
          )
        ) : null}

        <Dialog open={isCreateDialogOpen} onOpenChange={setIsCreateDialogOpen}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{t("admin.createUser")}</DialogTitle>
              <DialogDescription>{t("admin.createUserDescription")}</DialogDescription>
            </DialogHeader>
            <div className="space-y-4 py-4">
              <div className="space-y-2">
                <Label htmlFor="new-user-email">{t("admin.email")}</Label>
                <Input id="new-user-email" name="email" type="email" autoComplete="email" spellCheck={false} placeholder="user@example.com" value={newUserEmail} onChange={(event) => setNewUserEmail(event.target.value)} disabled={isCreating} />
              </div>
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label htmlFor="new-user-password">{t("admin.password")}</Label>
                  <Button type="button" variant="ghost" size="sm" onClick={() => { setNewUserPassword(generatePassword()); setPasswordCopied(false) }} disabled={isCreating} className="h-7 text-xs">{t("admin.regeneratePassword")}</Button>
                </div>
                <div className="flex items-center gap-2">
                  <Input id="new-user-password" name="generated-password" type="text" autoComplete="off" value={newUserPassword} readOnly={true} disabled={isCreating} className="font-mono text-sm" />
                  <Button type="button" variant="outline" size="icon" aria-label={t("admin.copyPassword")} onClick={() => handleCopyPassword(newUserPassword, setPasswordCopied)} disabled={isCreating}>{passwordCopied ? <Check className="h-4 w-4 text-emerald-700" /> : <Copy className="h-4 w-4" />}</Button>
                </div>
                {passwordCopied ? <p className="text-xs text-emerald-700">{t("admin.passwordCopied")}</p> : null}
                <p className="text-xs text-muted-foreground">{t("admin.passwordMinLength")}</p>
              </div>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={() => setIsCreateDialogOpen(false)} disabled={isCreating}>{t("common.cancel")}</Button>
              <Button onClick={handleCreateUser} disabled={isCreating}>{isCreating ? t("common.loading") : t("admin.createUser")}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        <Dialog open={isChangePasswordDialogOpen} onOpenChange={(open) => { setIsChangePasswordDialogOpen(open); if (!open) { setSelectedUserId(null); setSelectedUserEmail(""); setChangePasswordValue(""); setChangePasswordCopied(false) } }}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{t("admin.changePassword")}</DialogTitle>
              <DialogDescription>{t("admin.changePasswordDescription")} {selectedUserEmail}</DialogDescription>
            </DialogHeader>
            <div className="space-y-4 py-4">
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label htmlFor="change-password">{t("admin.newPassword")}</Label>
                  <Button type="button" variant="ghost" size="sm" onClick={() => { setChangePasswordValue(generatePassword()); setChangePasswordCopied(false) }} disabled={isChangingPassword} className="h-7 text-xs">{t("admin.regeneratePassword")}</Button>
                </div>
                <div className="flex items-center gap-2">
                  <Input id="change-password" name="new-password" type="text" autoComplete="new-password" spellCheck={false} value={changePasswordValue} onChange={(event) => setChangePasswordValue(event.target.value)} disabled={isChangingPassword} className="font-mono text-sm" />
                  <Button type="button" variant="outline" size="icon" aria-label={t("admin.copyPassword")} onClick={() => handleCopyPassword(changePasswordValue, setChangePasswordCopied)} disabled={isChangingPassword}>{changePasswordCopied ? <Check className="h-4 w-4 text-emerald-700" /> : <Copy className="h-4 w-4" />}</Button>
                </div>
                {changePasswordCopied ? <p className="text-xs text-emerald-700">{t("admin.passwordCopied")}</p> : null}
                <p className="text-xs text-muted-foreground">{t("admin.passwordMinLength")}</p>
              </div>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={() => setIsChangePasswordDialogOpen(false)} disabled={isChangingPassword}>{t("common.cancel")}</Button>
              <Button onClick={handleChangePassword} disabled={isChangingPassword}>{isChangingPassword ? t("common.loading") : t("admin.changePassword")}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        <Dialog open={isDeleteDialogOpen} onOpenChange={(open) => { setIsDeleteDialogOpen(open); if (!open) { setUserToDelete(null) } }}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{t("admin.deleteUser")}</DialogTitle>
              <DialogDescription>{userToDelete ? `${userToDelete.email}. ${t("admin.deleteUserDescription")}` : t("admin.deleteUserDescription")}</DialogDescription>
            </DialogHeader>
            <DialogFooter>
              <Button variant="outline" onClick={() => setIsDeleteDialogOpen(false)} disabled={isDeleting}>{t("common.cancel")}</Button>
              <Button variant="destructive" onClick={handleDeleteUser} disabled={isDeleting}>{isDeleting ? t("common.loading") : t("common.delete")}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        <Dialog open={isChangeGroupDialogOpen} onOpenChange={(open) => { setIsChangeGroupDialogOpen(open); if (!open) { setUserToChangeGroup(null); setSelectedGroup("") } }}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{t("admin.changeGroup")}</DialogTitle>
              <DialogDescription>
                {userToChangeGroup ? `${userToChangeGroup.email}. ${t("admin.changeGroupDescription")}` : t("admin.changeGroupDescription")}
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-4 py-4">
              <div className="space-y-2">
                <Label htmlFor="user-group">{t("admin.group")}</Label>
                <Select value={selectedGroup} onValueChange={(value) => setSelectedGroup(value as UserGroup)} disabled={isChangingGroup}>
                  <SelectTrigger id="user-group">
                    <SelectValue placeholder={t("admin.selectGroup")} />
                  </SelectTrigger>
                  <SelectContent>
                    {groupOptions.map((group) => (
                      <SelectItem key={group} value={group}>{getUserGroupLabel(group, t)}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={() => setIsChangeGroupDialogOpen(false)} disabled={isChangingGroup}>{t("common.cancel")}</Button>
              <Button onClick={handleChangeGroup} disabled={isChangingGroup}>{isChangingGroup ? t("common.loading") : t("admin.changeGroup")}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </CardContent>
    </Card>
  )
}
