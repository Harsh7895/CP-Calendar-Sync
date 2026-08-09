// Platform picker + live contest preview + manual "Sync Contests" trigger.
"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Nav } from "@/components/Nav";
import { Card } from "@/components/Card";
import { Button } from "@/components/Button";
import { Checkbox } from "@/components/Checkbox";
import { api, Contest, Me, UserPlatform } from "@/lib/api";

function formatDateTime(iso: string) {
  return new Date(iso).toLocaleString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatDuration(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  return `${hours > 0 ? `${hours}h ` : ""}${minutes}m`;
}

export default function DashboardPage() {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [userPlatforms, setUserPlatforms] = useState<UserPlatform[]>([]);
  const [selected, setSelected] = useState<Record<string, boolean>>({});
  const [preview, setPreview] = useState<Contest[]>([]);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .me()
      .then(setMe)
      .catch(() => router.replace("/"));
    api
      .myPlatforms()
      .then((rows) => {
        setUserPlatforms(rows);
        const initial: Record<string, boolean> = {};
        rows.forEach((r) => (initial[r.platform.key] = r.enabled));
        if (rows.length === 0) {
          initial["codeforces"] = true;
          initial["leetcode"] = true;
        }
        setSelected(initial);
      })
      .catch(() => {});
  }, [router]);

  async function handlePreview() {
    setError(null);
    setLoadingPreview(true);
    try {
      const keys = Object.entries(selected)
        .filter(([, enabled]) => enabled)
        .map(([key]) => key);
      const res = await api.previewContests(keys);
      setPreview(res.contests);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load contest preview");
    } finally {
      setLoadingPreview(false);
    }
  }

  async function handleSync() {
    setError(null);
    setSyncing(true);
    setSyncMessage(null);
    try {
      await api.updateMyPlatforms(selected);
      const { task_id } = await api.triggerSync();
      setSyncMessage(`Sync started (task ${task_id.slice(0, 8)}...). Check the Calendar tab shortly.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to trigger sync");
    } finally {
      setSyncing(false);
    }
  }

  const platformOptions = userPlatforms.length > 0
    ? userPlatforms.map((up) => up.platform)
    : [
        { id: "codeforces", key: "codeforces", name: "Codeforces", is_active: true },
        { id: "leetcode", key: "leetcode", name: "LeetCode", is_active: true },
        { id: "atcoder", key: "atcoder", name: "AtCoder", is_active: false },
        { id: "codechef", key: "codechef", name: "CodeChef", is_active: false },
      ];

  return (
    <>
      <Nav />
      <main className="max-w-5xl mx-auto px-6 py-8 space-y-6">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">
            {me ? `Welcome, ${me.name ?? me.email}` : "Dashboard"}
          </h1>
          <p className="text-slate-500 text-sm mt-1">
            Pick the platforms you compete on, preview upcoming contests, then sync.
          </p>
        </div>

        <Card>
          <h2 className="font-medium text-slate-900 mb-3">Contest Platforms</h2>
          <div className="grid grid-cols-2 gap-3 mb-4">
            {platformOptions.map((p) => (
              <Checkbox
                key={p.key}
                label={p.is_active ? p.name : `${p.name} (coming soon)`}
                checked={!!selected[p.key]}
                disabled={!p.is_active}
                onChange={(e) => setSelected((s) => ({ ...s, [p.key]: e.target.checked }))}
              />
            ))}
          </div>
          <div className="flex gap-3">
            <Button variant="secondary" onClick={handlePreview} disabled={loadingPreview}>
              {loadingPreview ? "Loading..." : "Preview Contests"}
            </Button>
            <Button onClick={handleSync} disabled={syncing}>
              {syncing ? "Syncing..." : "Sync Contests"}
            </Button>
          </div>
          {syncMessage && <p className="text-sm text-green-600 mt-3">{syncMessage}</p>}
          {error && <p className="text-sm text-red-600 mt-3">{error}</p>}
        </Card>

        {preview.length > 0 && (
          <Card>
            <h2 className="font-medium text-slate-900 mb-3">Upcoming Contests ({preview.length})</h2>
            <ul className="divide-y divide-slate-100">
              {preview.map((c) => (
                <li key={`${c.external_id}-${c.start_time}`} className="py-3 flex justify-between items-center">
                  <div>
                    <p className="text-sm font-medium text-slate-900">{c.name}</p>
                    <p className="text-xs text-slate-500">
                      {formatDateTime(c.start_time)} &middot; Duration: {formatDuration(c.duration_seconds)}
                    </p>
                  </div>
                  {c.url && (
                    <a
                      href={c.url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-xs text-brand-600 hover:underline"
                    >
                      Open
                    </a>
                  )}
                </li>
              ))}
            </ul>
          </Card>
        )}
      </main>
    </>
  );
}
