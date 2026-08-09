// Stateless redirect straight into the backend's Google OAuth flow.
"use client";

import { useEffect } from "react";
import { api } from "@/lib/api";

export default function LoginPage() {
  useEffect(() => {
    window.location.href = api.googleLoginUrl();
  }, []);

  return (
    <main className="min-h-screen flex items-center justify-center">
      <p className="text-slate-500 text-sm">Redirecting to Google&hellip;</p>
    </main>
  );
}
