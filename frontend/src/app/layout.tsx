import "@fontsource-variable/geist";
import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {
  title: "Home Expense Calculator",
  description:
    "A clearer picture of your household expenses, salaries and payments.",
};
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
