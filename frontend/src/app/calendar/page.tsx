// Day-grouped list of synced calendar_events, with per-event "Unsync".
"use client";

import { useEffect, useState } from "react";
import { Nav } from "@/components/Nav";
import { Card } from "@/components/Card";
import { Button } from "@/components/Button";
import { api, CalendarEventItem } from "@/lib/api";

const STATUS_STYLES: Record<string, string> = {
  active: "text-green-700 bg-green-50",
  cancelled: "text-slate-500 bg-slate-100",
  error: "text-red-700 bg-red-50",
};

function formatDateTime(iso: string) {
  return new Date(iso).toLocaleString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function CalendarPage() {
  const [events, setEvents] = useState<CalendarEventItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  function load() {
    setLoading(true);
    api
      .listCalendarEvents()
      .then(setEvents)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load events"))
      .finally(() => setLoading(false));
  }

  useEffect(load, []);

  async function handleUnsync(id: string) {
    try {
      await api.deleteCalendarEvent(id);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to unsync event");
    }
  }

  // Group by date for a day-separated view, mirroring the Plan.txt mockup.
  const grouped = events.reduce<Record<string, CalendarEventItem[]>>((acc, ev) => {
    const day = new Date(ev.contest.start_time).toDateString();
    (acc[day] ??= []).push(ev);
    return acc;
  }, {});

  return (
    <>
      <Nav />
      <main className="max-w-3xl mx-auto px-6 py-8 space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-semibold text-slate-900">Synced Calendar Events</h1>
          <Button variant="secondary" onClick={load}>
            Refresh
          </Button>
        </div>

        {loading && <p className="text-sm text-slate-500">Loading&hellip;</p>}
        {error && <p className="text-sm text-red-600">{error}</p>}
        {!loading && events.length === 0 && (
          <Card>
            <p className="text-sm text-slate-500">
              No synced events yet. Head to the Dashboard and click &ldquo;Sync Contests&rdquo;.
            </p>
          </Card>
        )}

        {Object.entries(grouped).map(([day, dayEvents]) => (
          <div key={day}>
            <p className="text-xs font-semibold text-slate-400 uppercase tracking-wide mb-2">{day}</p>
            <Card className="divide-y divide-slate-100 p-0">
              {dayEvents.map((ev) => (
                <div key={ev.id} className="flex items-center justify-between px-4 py-3">
                  <div>
                    <p className="text-sm font-medium text-slate-900">
                      {ev.event_type !== "contest" ? `${ev.event_type}: ` : ""}
                      {ev.contest.name}
                    </p>
                    <p className="text-xs text-slate-500">{formatDateTime(ev.contest.start_time)}</p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className={`text-xs px-2 py-1 rounded-full ${STATUS_STYLES[ev.status]}`}>
                      {ev.status}
                    </span>
                    {ev.status === "active" && (
                      <Button variant="danger" onClick={() => handleUnsync(ev.id)}>
                        Unsync
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </Card>
          </div>
        ))}
      </main>
    </>
  );
}
