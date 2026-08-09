// Root layout shared by every route.
import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CP Calendar Sync",
  description: "Automatically sync competitive programming contests to your Google Calendar.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
