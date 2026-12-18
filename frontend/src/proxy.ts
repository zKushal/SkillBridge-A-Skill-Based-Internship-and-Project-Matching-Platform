import { NextResponse, type NextRequest } from "next/server";

/**
 * Coarse route protection: dashboard areas require a session cookie, and when
 * APP_PANEL_MODE is set ("admin" or "user"), panel routes are isolated by port.
 */
export function proxy(req: NextRequest) {
  const mode = process.env.APP_PANEL_MODE;
  const { pathname } = req.nextUrl;

  if (mode === "admin") {
    if (pathname === "/") {
      return NextResponse.redirect(new URL("/admin", req.url));
    }
    if (!pathname.startsWith("/admin") && pathname !== "/login") {
      return NextResponse.redirect(new URL("/admin", req.url));
    }
  } else if (mode === "user") {
    if (pathname.startsWith("/admin")) {
      return NextResponse.redirect(new URL("/", req.url));
    }
  }

  const isProtected =
    pathname.startsWith("/student") ||
    pathname.startsWith("/provider") ||
    pathname.startsWith("/admin") ||
    pathname === "/change-password";

  if (isProtected) {
    const hasSession = Boolean(req.cookies.get("sb_session")?.value);
    if (!hasSession) {
      const url = req.nextUrl.clone();
      url.pathname = "/login";
      url.search = `?next=${encodeURIComponent(req.nextUrl.pathname + req.nextUrl.search)}`;
      return NextResponse.redirect(url);
    }
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|api|favicon.ico).*)"],
};
