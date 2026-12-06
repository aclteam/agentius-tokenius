import { NextResponse } from "next/server";

export function redirectTo(request: Request, path: string, message?: string) {
  const url = new URL(path, request.url);
  if (message) url.searchParams.set("message", message);
  return NextResponse.redirect(url, 303);
}

export function sameOrigin(request: Request) {
  return request.headers.get("origin") === new URL(request.url).origin;
}

export function field(form: FormData, name: string, max = 200) {
  const value = form.get(name);
  if (typeof value !== "string" || value.length > max) throw new Error(`Invalid ${name}`);
  return value.trim();
}
