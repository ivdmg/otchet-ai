import { useEffect, useRef, useState, type CSSProperties } from "react";

import "./platform-stats.css";

const demoMetrics = [
  [32, "Готовых работ"],
  [58, "Пользователей"],
  [864, "Страниц оформлено"],
] as const;

const digitStrip = "01234567890123456789".split("");

export function PlatformStats() {
  const sectionRef = useRef<HTMLElement>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const section = sectionRef.current;
    if (!section) return;
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        setVisible(true);
        observer.disconnect();
      }
    }, { threshold: 0.2 });
    observer.observe(section);
    return () => observer.disconnect();
  }, []);

  return (
    <section className="platform-stats" ref={sectionRef} aria-label="Платформа в цифрах">
      <dl className="platform-stats-list wrap">
        {demoMetrics.map(([count, label], index) => (
          <div className="platform-stat" key={label}>
            <dt>{label}</dt>
            <dd
              className="platform-stat-value"
              aria-label={String(count)}
              style={{ "--metric-delay": `${index * 115}ms` } as CSSProperties}
            >
              {visible ? String(count).split("").map((digit, place) => (
                <span className="platform-stat-digit" aria-hidden="true" key={place}>
                  <span className="platform-stat-reel" style={{
                    "--digit-stop": 10 + Number(digit),
                    "--digit-delay": `${place * 75}ms`,
                  } as CSSProperties}>
                    {digitStrip.map((entry, step) => <span key={step}>{entry}</span>)}
                  </span>
                </span>
              )) : <span aria-hidden="true">{count}</span>}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
