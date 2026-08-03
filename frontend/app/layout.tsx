import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";
import { Nav } from "./components/Nav";

const jetbrainsMono = localFont({
  src: "./fonts/JetBrainsMono.woff2",
  variable: "--font-jetbrains",
  display: "swap",
});

export const metadata: Metadata = {
  title: "PR Review Agent — Console",
  description: "Reviews, cost, and human-in-the-loop queue for the PR review agent.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={jetbrainsMono.variable}>
      <body>
        <div className="mx-auto max-w-5xl px-6 py-8">
          <Nav />
          <main className="mt-8">{children}</main>
        </div>
      </body>
    </html>
  );
}
