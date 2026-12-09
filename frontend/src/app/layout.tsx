import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TATA IPL 2026 Auction Simulation & Analytics",
  description: "Production TATA IPL 2026 Auction Platform powered by Next.js, FastAPI, Supabase PostgreSQL, Redis & Celery",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#060d1b] text-slate-100 antialiased">
        {children}
      </body>
    </html>
  );
}
