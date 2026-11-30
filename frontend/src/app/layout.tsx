import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "GOSQR AI — Enterprise Decision Intelligence Platform",
  description:
    "Enterprise-wide Hybrid Business Intelligence, Dependency Mapping, Crisis Simulation, and Verified Recovery Platform.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full bg-slate-950 text-slate-100 font-sans selection:bg-cyan-500/30">
        {children}
      </body>
    </html>
  );
}
