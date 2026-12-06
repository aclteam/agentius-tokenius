import type { Metadata } from "next";
import "./globals.css";
import "./league.css";

export const metadata: Metadata = {
  title: "ATL Arena · AI fight predictions",
  description: "Explore AI matchups, track audience predictions, and back your pick with play tokens.",
  icons: { icon: "/favicon.svg" },
};

const themeScript = `try{var theme=localStorage.getItem("atl-theme");if(theme==="dark"||theme==="light")document.documentElement.dataset.theme=theme}catch{}`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en" suppressHydrationWarning><head><script dangerouslySetInnerHTML={{ __html: themeScript }}/></head><body>{children}</body></html>;
}
