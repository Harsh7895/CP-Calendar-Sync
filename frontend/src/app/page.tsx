// Public landing page ("/"); mirrors the mockup in Plan.txt.
import Link from "next/link";
import { Card } from "@/components/Card";

export default function LandingPage() {
  return (
    <main className="min-h-screen flex items-center justify-center px-4">
      <Card className="max-w-md w-full text-center space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">CP Calendar Sync</h1>
          <p className="text-slate-500 mt-1 text-sm">
            Automatically sync competitive programming contests to your Google Calendar.
          </p>
        </div>

        <Link
          href="/login"
          className="block w-full py-2.5 rounded-lg bg-brand-600 text-white font-medium hover:bg-brand-700 transition-colors"
        >
          Continue with Google
        </Link>

        <div className="text-left border-t border-slate-100 pt-4">
          <p className="text-xs font-semibold text-slate-400 uppercase tracking-wide mb-2">
            Contest Platforms
          </p>
          <ul className="text-sm text-slate-600 space-y-1">
            <li>☑ Codeforces</li>
            <li>☑ LeetCode</li>
            <li>☐ AtCoder <span className="text-slate-400">(coming soon)</span></li>
            <li>☐ CodeChef <span className="text-slate-400">(coming soon)</span></li>
          </ul>
        </div>
      </Card>
    </main>
  );
}
