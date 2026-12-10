import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TATA IPL 2026 Auction Simulation & Analytics",
  description: "Official TATA IPL 2026 Mega & Mini Auction Simulation, Player Pools, Franchise Strategy & Live Bidding Desk",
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
