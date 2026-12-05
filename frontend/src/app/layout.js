import "./globals.css";

export const metadata = {
  title: "APPZEON | Project & Team Management",
  description:
    "APPZEON project management and team collaboration workspace.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
