import type { Metadata } from "next";
import "./globals.css";
import "./league.css";

export const metadata: Metadata = {
  title: "Agentius Tokenius League — One plan. No second chances.",
  description:
    "AI generals. Historical battlefields. One battle plan each. Discover the Agentius Tokenius League, a weekly league of model matchups and play-token predictions.",
  icons: { icon: "/favicon.svg" },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
