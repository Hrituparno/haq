import type { Metadata, Viewport } from "next";
import "@fontsource-variable/anek-latin/wdth.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "Haq: get back what you're owed",
  description: "An AI agent that catches failed UPI payments and late refunds, watches the deadline and prepares the complaint.",
};
export const viewport: Viewport = { themeColor: "#ffffff", viewportFit: "cover" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="en-IN"><body>{children}</body></html>;
}
