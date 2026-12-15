import { NextResponse, type NextRequest } from "next/server";

/**
 * Coarse route protection: dashboard areas require a session cookie. The backend still
 * authorizes every API call by role and ownership; this only avoids rendering private shells.
 */
export function proxy(req: NextRequest) {
  const hasSession = Boolean(req.cookies.get("sb_session")?.value);
  if (!hasSession) {
    const url = req.nextUrl.clone();
    url.pathname = "/login";
    url.search = `?next=${encodeURIComponent(req.nextUrl.pathname + req.nextUrl.search)}`;
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/student/:path*", "/provider/:path*", "/admin/:path*", "/change-password"],
};
