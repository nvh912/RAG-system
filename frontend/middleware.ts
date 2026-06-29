// middleware.ts  ← ngang hàng với app/
import { NextResponse } from "next/server"
import type { NextRequest } from "next/server"

export function middleware(request: NextRequest) {
  const token = request.cookies.get("token")?.value
  const isLoginPage = request.nextUrl.pathname === "/login"

  // Chưa login + vào /chat → đẩy về /login
  if (!token && !isLoginPage) {
    return NextResponse.redirect(new URL("/login", request.url))
  }

  // Đã login + vào /login → đẩy về /chat
  if (token && isLoginPage) {
    return NextResponse.redirect(new URL("/chat", request.url))
  }

  return NextResponse.next()
}

// Áp dụng middleware cho những route này
export const config = {
  matcher: ["/chat/:path*", "/login"],
}