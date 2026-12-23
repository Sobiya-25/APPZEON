import "./globals.css";
import WelcomeSplash from "./WelcomeSplash";

export const metadata = {
  title: "Taskora | Project & Team Management",
  description:
    "Taskora project management and team collaboration workspace.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>
        <WelcomeSplash />
        {children}
      </body>
    </html>
  );
}