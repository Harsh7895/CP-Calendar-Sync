// Sync preferences form; mirrors UserSettings on the backend field-for-field.
"use client";

import { useEffect, useState } from "react";
import { Nav } from "@/components/Nav";
import { Card } from "@/components/Card";
import { Button } from "@/components/Button";
import { Checkbox } from "@/components/Checkbox";
import { api, GoogleCalendarListItem, UserSettings } from "@/lib/api";

const CONTEST_TYPES = ["rated", "unrated", "educational"];
const REMINDER_OPTIONS = [10, 30, 60];

export default function SettingsPage() {
  const [settings, setSettings] = useState<UserSettings | null>(null);
  const [calendars, setCalendars] = useState<GoogleCalendarListItem[]>([]);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getSettings().then(setSettings).catch(() => {});
    api.listGoogleCalendars().then(setCalendars).catch(() => {});
  }, []);

  if (!settings) {
    return (
      <>
        <Nav />
        <main className="max-w-3xl mx-auto px-6 py-8">
          <p className="text-slate-500 text-sm">Loading settings&hellip;</p>
        </main>
      </>
    );
  }

  function update<K extends keyof UserSettings>(key: K, value: UserSettings[K]) {
    setSettings((prev) => (prev ? { ...prev, [key]: value } : prev));
  }

  function toggleReminder(minutes: number) {
    if (!settings) return;
    const has = settings.reminder_minutes.includes(minutes);
    update(
      "reminder_minutes",
      has ? settings.reminder_minutes.filter((m) => m !== minutes) : [...settings.reminder_minutes, minutes]
    );
  }

  function toggleContestType(type: string) {
    if (!settings) return;
    const has = settings.contest_types_enabled.includes(type);
    update(
      "contest_types_enabled",
      has ? settings.contest_types_enabled.filter((t) => t !== type) : [...settings.contest_types_enabled, type]
    );
  }

  async function handleSave() {
    if (!settings) return;
    setSaving(true);
    setSaved(false);
    setError(null);
    try {
      const updated = await api.updateSettings(settings);
      setSettings(updated);
      setSaved(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save settings");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <Nav />
      <main className="max-w-3xl mx-auto px-6 py-8 space-y-6">
        <h1 className="text-xl font-semibold text-slate-900">Settings</h1>

        <Card className="space-y-4">
          <h2 className="font-medium text-slate-900">Contest Types</h2>
          <div className="grid grid-cols-3 gap-3">
            {CONTEST_TYPES.map((type) => (
              <Checkbox
                key={type}
                label={type[0].toUpperCase() + type.slice(1)}
                checked={settings.contest_types_enabled.includes(type)}
                onChange={() => toggleContestType(type)}
              />
            ))}
          </div>
        </Card>

        <Card className="space-y-4">
          <h2 className="font-medium text-slate-900">Calendar</h2>
          <select
            className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm"
            value={settings.target_calendar_id}
            onChange={(e) => {
              const cal = calendars.find((c) => c.id === e.target.value);
              update("target_calendar_id", e.target.value);
              update("target_calendar_name", cal?.summary ?? null);
            }}
          >
            <option value="primary">Primary</option>
            {calendars.map((c) => (
              <option key={c.id} value={c.id}>
                {c.summary}
              </option>
            ))}
          </select>
        </Card>

        <Card className="space-y-4">
          <h2 className="font-medium text-slate-900">Reminders</h2>
          <div className="grid grid-cols-3 gap-3">
            {REMINDER_OPTIONS.map((m) => (
              <Checkbox
                key={m}
                label={`${m} minutes before`}
                checked={settings.reminder_minutes.includes(m)}
                onChange={() => toggleReminder(m)}
              />
            ))}
          </div>
        </Card>

        <Card className="space-y-4">
          <h2 className="font-medium text-slate-900">Prep &amp; Review Blocks</h2>
          <p className="text-xs text-slate-500">
            Automatically add focus blocks before/after each contest. Leave blank to disable.
          </p>
          <div className="grid grid-cols-2 gap-4">
            <label className="text-sm text-slate-700">
              Prep block (minutes before)
              <input
                type="number"
                min={0}
                className="mt-1 w-full border border-slate-300 rounded-lg px-3 py-2 text-sm"
                value={settings.prep_block_minutes ?? ""}
                onChange={(e) =>
                  update("prep_block_minutes", e.target.value === "" ? null : Number(e.target.value))
                }
              />
            </label>
            <label className="text-sm text-slate-700">
              Review block (minutes after)
              <input
                type="number"
                min={0}
                className="mt-1 w-full border border-slate-300 rounded-lg px-3 py-2 text-sm"
                value={settings.review_block_minutes ?? ""}
                onChange={(e) =>
                  update("review_block_minutes", e.target.value === "" ? null : Number(e.target.value))
                }
              />
            </label>
          </div>
        </Card>

        <Card className="space-y-4">
          <h2 className="font-medium text-slate-900">Automation</h2>
          <Checkbox
            label="Automatically sync new contests"
            checked={settings.auto_sync_enabled}
            onChange={(e) => update("auto_sync_enabled", e.target.checked)}
          />
          <Checkbox
            label="Only sync contests occurring in the future"
            checked={settings.sync_only_future}
            onChange={(e) => update("sync_only_future", e.target.checked)}
          />
          <label className="block text-sm text-slate-700">
            Minimum duration (minutes)
            <input
              type="number"
              min={0}
              className="mt-1 w-full border border-slate-300 rounded-lg px-3 py-2 text-sm"
              value={settings.min_duration_minutes}
              onChange={(e) => update("min_duration_minutes", Number(e.target.value))}
            />
          </label>
        </Card>

        <div className="flex items-center gap-3">
          <Button onClick={handleSave} disabled={saving}>
            {saving ? "Saving..." : "Save Settings"}
          </Button>
          {saved && <span className="text-sm text-green-600">Saved.</span>}
          {error && <span className="text-sm text-red-600">{error}</span>}
        </div>
      </main>
    </>
  );
}
