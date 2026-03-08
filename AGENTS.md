# Agent Guidelines

This file contains guidelines for agentic coding tools working on this codebase.

## Language Rule

**Always respond and reason in Russian language.** All communication with the user, explanations, and reasoning should be in Russian. Code comments and documentation should also be in Russian unless the codebase uses English comments in specific sections.

 ## Commands

 ### Development
 - `npm run dev` - Start Next.js dev server with turbopack (port 9002)
 - `npm run build` - Production build
 - `npm run start` - Start production server

 ### Code Quality
 - `npm run lint` - Run ESLint
 - `npm run typecheck` - Run TypeScript type checking

 ### AI/Genkit
 - `npm run genkit:dev` - Start Genkit dev server
 - `npm run genkit:watch` - Start Genkit in watch mode

  ### Backend
  - `./start_all.sh` - Start ALL services (PostgreSQL, Redis, Backend, Celery) from project root
  - `./stop_all.sh` - Stop all services
  - `./start_backend.sh` - Start FastAPI server (port 8000) from project root
  - `cd backend && python run.py` - Start FastAPI server (port 8000)
  - `cd backend && celery -A app.celery_app worker --loglevel=info` - Start Celery worker for async tasks
  - `cd backend && alembic upgrade head` - Apply database migrations
  - `cd backend && alembic revision --autogenerate -m "description"` - Create migration

  **Important:** Celery worker is required for Wildberries data synchronization. See [SETUP.md](SETUP.md) for Redis installation and Celery setup.

  ### Testing
  - `python backend/tests/integration/health_check.py` - Check health of all services
  - `python backend/tests/integration/run_all_tests.py` - Run smoke integration checks
  - `python backend/tests/integration/test_login.py` - Test login functionality
  - `python backend/tests/integration/test_database.py` - Test database connection and user existence

  See [backend/tests/integration/README.md](backend/tests/integration/README.md) for more details about testing.

  **Important:** Run `python backend/tests/integration/health_check.py` before starting development to ensure all services are running!

 ## Tech Stack

 - **Frontend:** Next.js 15 (App Router), React 19, TypeScript 5
 - **Styling:** Tailwind CSS with CSS variables, shadcn/ui components
 - **Icons:** Lucide React
 - **State:** React hooks, Context API (LanguageContext)
 - **Forms:** React Hook Form + Zod validation
 - **API:** Custom fetch wrapper with token-based auth
 - **AI:** Firebase Genkit (Google GenAI)
 - **Backend:** FastAPI, SQLAlchemy, Alembic
 - **Database:** PostgreSQL
 - **Queue:** Redis + Celery (for async tasks like WB data sync)
 - **Wildberries API v5:** 19 типов операций классифицированы (sale, return, logistics_delivery, reimbursement, pvz_reimbursement, storage, penalty, etc.)

## Code Style

### Imports & File Structure

**Client Components:** Start with `"use client"` directive
```tsx
"use client"

import { Button } from "@/components/ui/button"
import { useToast } from "@/hooks/use-toast"
```

**Path Aliases:** Use `@/*` for src directory
```tsx
import { api } from "@/lib/api"
import { SidebarNav } from '@/components/common/SidebarNav'
```

**Import Order:**
1. React/Next.js imports
2. Third-party packages
3. Internal imports (components, hooks, lib, contexts)

### Components

**Functional Components:**
```tsx
export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'default' | 'destructive'
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, ...props }, ref) => {
    return (
      <button
        ref={ref}
        className={cn(buttonVariants({ variant, className }))}
        {...props}
      />
    )
  }
)
Button.displayName = "Button"

export { Button }
```

**Variant Pattern (shadcn/ui):**
- Use `class-variance-authority` (cva) for component variants
- Use `cn()` utility from `@/lib/utils` for merging Tailwind classes
- Export both component and variants

### Naming Conventions

- **Components:** PascalCase (`Button`, `SidebarNav`)
- **Files:** kebab-case (`sidebar-nav.tsx`, `use-toast.ts`)
- **Functions/Variables:** camelCase (`handleSignIn`, `isLoading`)
- **Hooks:** `use` prefix (`useLanguage`, `useToast`)
- **Types/Interfaces:** PascalCase, descriptive (`User`, `LoginResponse`)
- **API Endpoints:** kebab-case in URL paths (`/api/auth/login`)

### TypeScript

**Strict Mode:** Enabled in tsconfig.json

**Type Definitions:**
```tsx
interface User {
  id: number
  email: string
  is_admin: boolean
}

type Language = 'ru' | 'en'
```

**Error Handling:**
```tsx
try {
  await api.auth.login(email, password)
} catch (error: any) {
  toast({
    title: "Error",
    description: error.message || "Something went wrong",
    variant: "destructive",
  })
}
```

**State Management:**
```tsx
const [isLoading, setIsLoading] = React.useState(false)
const [user, setUser] = React.useState<User | null>(null)

// Always provide types when not inferrable
const handleUpdate = (id: number, data: Partial<User>) => { ... }
```

### API Integration

**API Client:** Located in `@/lib/api.ts`

**Pattern:**
```tsx
import { api } from "@/lib/api"

const data = await api.auth.getMe()
const users = await api.users.getAll()
```

**Authentication:**
- Token stored in localStorage
- Use `checkAuth()` from `@/lib/auth` for auth checks
- API wrapper automatically adds Bearer token
- Protected routes: `/dashboard`, `/unit-economics`, `/settings`, `/admin`

### Internationalization

**Translation Pattern:**
```tsx
import { useLanguage } from "@/contexts/LanguageContext"

const { t, language } = useLanguage()
<h1>{t('nav.dashboard')}</h1>
```

**Translation Keys:** Use dot notation (`'nav.dashboard'`, `'settings.title'`)

### Styling

**Tailwind:**
- Use utility classes from Tailwind
- Prefer `cn()` for conditional classes
- Use CSS variables for theme colors (defined in `globals.css`)
- Dark mode: Use `dark:` prefix, handled by next-themes

**Component Variants:**
```tsx
<Button variant="outline" size="sm">
  Click me
</Button>
```

### Page Structure (App Router)

**Client Pages:** `"use client"` at top
```tsx
// src/app/dashboard/page.tsx
"use client"

export default function DashboardPage() { ... }
```

**API Routes:**
```tsx
// src/app/api/users/route.ts
import { NextResponse } from 'next/server'

export async function GET() {
  return NextResponse.json({ users: [] })
}
```

**Layouts:** Wrap children with providers
```tsx
// src/app/(app)/layout.tsx
"use client"

import { SidebarProvider } from "@/components/ui/sidebar"

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <SidebarProvider>
      {/* ... */}
      {children}
    </SidebarProvider>
  )
}
```

## Project-Specific Patterns

### Forms
- Use React Hook Form with Zod schemas
- Form components from `@/components/ui/form`

### Toast Notifications
- Use `useToast()` hook from `@/hooks/use-toast`
- Toast components in `@/components/ui/toast` and `@/components/ui/toaster`

### Sidebar Layout
- Protected routes use `@/components/ui/sidebar`
- Sidebar navigation in `@/components/common/SidebarNav`
- Layout in `src/app/(app)/layout.tsx`

### Backend Integration
- Backend runs on port 8000 (configurable via `NEXT_PUBLIC_API_URL`)
- REST API with token-based auth
- CORS enabled

### Wildberries Data Sync
- **Sync Task:** `sync_wb_full_history` task for full history sync
- **Sync Worker:** Celery worker must be running for WB data sync
- **Classification:** Operations auto-classified into 19 types via `classify_operation()` in `app/utils/wb_parser.py`
- **Data Sources:** WB API v5 `/api/v5/supplier/reportDetailByPeriod`
- **Key Fields:** `payment_reason`, `document_type`, `srid`, `operation_type`
- **Docs:** See `docs/WB_CLASSIFICATION.md` for operation types details

## Important Notes

1. **Next.js Config:** TypeScript build errors and ESLint errors are ignored during builds (see `next.config.ts`). This is intentional for development speed.
2. **No Tests:** Project has no test framework configured.
3. **Russian/English:** UI supports both languages via i18n system.
4. **Admin Routes:** Check `user.is_admin` before showing admin features.
5. **Docker:** Output mode is 'standalone' for Docker deployment.
6. **WB Classification:** All operations from Wildberries API are classified into 19 types (sale, return, logistics_delivery, reimbursement, etc.) for proper financial accounting. See `docs/WB_CLASSIFICATION.md` for details.

## Before Making Changes

1. Check if similar components exist in `@/components/ui/` (shadcn/ui)
2. Use existing hooks from `@/hooks/`
3. Follow the API client pattern in `@/lib/api.ts`
4. Add translation keys to `LanguageContext` for user-facing text
5. Run `npm run typecheck` after changes
6. Run `npm run lint` to verify code style
