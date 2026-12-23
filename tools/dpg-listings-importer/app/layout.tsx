import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DPG Listings Importer",
  description: "Extract DPG property listings and import them into a MyHome WordPress XML export and GitHub repository.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
