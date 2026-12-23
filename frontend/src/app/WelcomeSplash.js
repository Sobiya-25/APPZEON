"use client";

import { useEffect, useState } from "react";
import styles from "./WelcomeSplash.module.css";

export default function WelcomeSplash() {
  const [visible, setVisible] = useState(true);

  useEffect(() => {
    const reducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)"
    ).matches;

    const timer = setTimeout(
      () => setVisible(false),
      reducedMotion ? 200 : 2000
    );

    return () => clearTimeout(timer);
  }, []);

  if (!visible) return null;

  return (
    <div className={styles.splash} role="status">
      <div className={styles.content}>
        <h1>Welcome to <span>Taskora.</span></h1>

        <div className={styles.loader}>
          <div className={styles.progress} />
        </div>
      </div>
    </div>
  );
}