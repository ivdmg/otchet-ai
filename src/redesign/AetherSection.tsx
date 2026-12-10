import { lazy, Suspense } from "react";
import { AlignLeft, ScanLine, FileDown, ArrowUpRight } from "lucide-react";
import "./aether-section.css";

const AetherBackground = lazy(() => import("../components/ui/aether-background").then(module => ({ default: module.AetherBackground })));
const features = [
  { number: "01", Icon: AlignLeft, title: "Сначала — структура", text: "План, главы и логика работы. Посмотрите, как будет устроен ваш текст, до генерации." },
  { number: "02", Icon: ScanLine, title: "Всё на своих местах", text: "Поля, отступы, шрифты и список источников. Оформление становится частью процесса." },
  { number: "03", Icon: FileDown, title: "Результат — в Word", text: "Скачайте готовый документ. Дополняйте, редактируйте и доводите работу до своего результата." },
];

export function AetherSection({ start }: { start: () => void }) {
  return (
    <section className="aether-section" aria-labelledby="aether-heading">
      <Suspense fallback={null}><AetherBackground /></Suspense>
      <div className="aether-glass-grid" aria-hidden="true">
        {Array.from({ length: 72 }, (_, index) => <div className="aether-glass-tile" key={index} />)}
      </div>
      <div className="aether-shade" aria-hidden="true" />
      <div className="wrap aether-content">
        <div className="aether-heading">
          <span className="eyebrow">МЕНЬШЕ РУТИНЫ. БОЛЬШЕ СМЫСЛА.</span>
          <h2 id="aether-heading">От вашей идеи.<br /><span>До готовой работы.</span></h2>
          <p>Один понятный путь — от первой мысли до документа, который можно открыть и отредактировать.</p>
        </div>
        <div className="aether-cards">
          {features.map(({ number, Icon, title, text }) => (
            <article className="aether-card" key={number}>
              <div className="aether-card-top"><Icon size={25} strokeWidth={1.4} /><span>{number}</span></div>
              <h3>{title}</h3>
              <p>{text}</p>
            </article>
          ))}
        </div>
        <button type="button" className="aether-cta" onClick={start}>Начать с моей темы <ArrowUpRight size={18} /></button>
      </div>
    </section>
  );
}
