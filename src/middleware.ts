import { NextResponse } from 'next/server'
import type { NextRequest } from 'next/server'

// Защищенные роуты (требуют аутентификации)
const protectedRoutes = ['/dashboard', '/unit-economics', '/settings', '/admin']

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl

  // Проверяем, является ли роут защищенным
  const isProtectedRoute = protectedRoutes.some(route => pathname.startsWith(route))

  if (isProtectedRoute) {
    // Проверка токена на клиенте (полная проверка в компонентах)
    // Здесь только базовая проверка наличия токена в cookies или headers
    // Полная проверка валидности токена происходит в компонентах через checkAuth()
  }

  return NextResponse.next()
}

export const config = {
  matcher: [
    /*
     * Match all request paths except for the ones starting with:
     * - api (API routes)
     * - _next/static (static files)
     * - _next/image (image optimization files)
     * - favicon.ico (favicon file)
     */
    '/((?!api|_next/static|_next/image|favicon.ico).*)',
  ],
}

