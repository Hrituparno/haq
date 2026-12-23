import type { Metadata, Viewport } from "next";
import "@fontsource/baloo-2/latin-600.css";
import "@fontsource/baloo-2/latin-ext-600.css";
import "@fontsource/baloo-2/devanagari-600.css";
import "@fontsource/mukta/latin-400.css";
import "@fontsource/mukta/latin-600.css";
import "@fontsource/mukta/latin-ext-400.css";
import "@fontsource/mukta/latin-ext-600.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "Haq: get back what you're owed",
  description: "An AI agent that catches failed UPI payments and late refunds, watches the deadline and prepares the complaint.",
};
export const viewport: Viewport = { themeColor: "#0b4a3a", viewportFit: "cover" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="en-IN"><body>{children}</body></html>;
}
