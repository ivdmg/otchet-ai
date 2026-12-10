import { lazy, Suspense } from "react";
import "./aether-section.css";

const AetherBackground = lazy(() => import("../components/ui/aether-background").then(module => ({ default: module.AetherBackground })));
const features = [
  { number: "01", title: "Расскажите о задаче", text: "Укажите тему работы и количество страниц." },
  { number: "02", title: "Утвердите план", text: "Нейросеть бесплатно сгенерирует план, вам останется только утвердить." },
  { number: "03", title: "Заберите работу", text: "Скачайте работу в формате Word или PDF.", accent: "Всё оформление будет автоматически настроено по ГОСТу." },
];

export function AetherSection() {
  return (
    <section id="how" className="aether-section" aria-labelledby="aether-heading">
      <Suspense fallback={null}><AetherBackground /></Suspense>
      <div className="aether-shade" aria-hidden="true" />
      <div className="aether-content">
        <div className="aether-heading aether-glass-tile">
          <h2 id="aether-heading">От вашей идеи.<br /><span>До готовой работы.</span></h2>
        </div>
        <div className="aether-antiplagiarism aether-glass-tile" aria-label="Отчёт антиплагиата">
          <div className="antiplagiarism-heading">Отчёт антиплагиата</div>
          <div className="antiplagiarism-report">
            <div className="antiplagiarism-ring">
              <svg viewBox="0 0 120 120" aria-hidden="true">
                <circle className="antiplagiarism-track" cx="60" cy="60" r="48" />
                <circle className="antiplagiarism-progress" cx="60" cy="60" r="48" pathLength="100" strokeDasharray="92 100" />
              </svg>
              <strong>92<span>%</span></strong>
            </div>
            <dl className="antiplagiarism-legend">
              {[
                { label: "Оригинальность", value: "92%", color: "var(--button-bg)" },
                { label: "Цитирования", value: "6%", color: "#527be4" },
                { label: "Заимствования", value: "2%", color: "#e8a51a" },
                { label: "ИИ-контент", value: "0%", color: "#9079b8" },
              ].map(item => (
                <div key={item.label}><dt><i style={{ background: item.color }} aria-hidden="true" />{item.label}</dt><dd>{item.value}</dd></div>
              ))}
            </dl>
          </div>
        </div>
        <div className="aether-cards">
          {features.map(({ number, title, text, accent }) => (
            <article className="aether-card aether-glass-tile" key={number}>
              <div className="aether-card-top"><span>{number}</span></div>
              <h3>{title}</h3>
              <p>{text}</p>
              {accent && <div className="aether-gost-accent">{accent}</div>}
            </article>
          ))}
        </div>

      </div>
    </section>
  );
}
