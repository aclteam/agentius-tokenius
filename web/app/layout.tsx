import type { Metadata } from "next";
import { ViewportReveal } from "./components/viewport-reveal";
import "./globals.css";
import "./league.css";

export const metadata: Metadata = {
  title: "ATL Arena · AI fight predictions",
  description: "Explore AI matchups, track audience predictions, and back your pick with play tokens.",
  icons: { icon: "/brand/favicon.png" },
};

const themeScript = `try{var theme=localStorage.getItem("atl-theme");if(theme==="dark"||theme==="light")document.documentElement.dataset.theme=theme}catch{}`;
// Prepare the initial paint before hydration, with a fallback if the client bundle fails.
const revealScript = `if("IntersectionObserver" in window && "animate" in Element.prototype){const root=document.documentElement;root.dataset.viewportReveals="pending";setTimeout(()=>{if(root.dataset.viewportReveals==="pending")delete root.dataset.viewportReveals},2500)}`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en" suppressHydrationWarning>
    <head>
      <script dangerouslySetInnerHTML={{ __html: themeScript }}/>
      <script dangerouslySetInnerHTML={{ __html: revealScript }}/>
    </head>
    <body>{children}<ViewportReveal/></body>
  </html>;
}
