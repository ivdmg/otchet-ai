import { lazy, Suspense } from "react";
import "./mascot-section.css";

const FrogMascot = lazy(() => import("../components/ui/ai-agent-mascot"));

export function MascotSection() {
  return (
    <section className="mascot-section" aria-labelledby="mascot-heading">
      <div className="wrap mascot-section-inner">
        <div className="mascot-section-copy">
          <span className="eyebrow">ВАШ МАЛЕНЬКИЙ ПОМОЩНИК</span>
          <h2 id="mascot-heading">Всегда рядом.<br /><em>Всегда во внимании.</em></h2>
          <p>Знакомьтесь, наш маскот. Подвигайте курсором — он уже за вами наблюдает.</p>
        </div>
        <div className="mascot-section-stage">
          <div className="mascot-section-halo" aria-hidden="true" />
          <Suspense fallback={<div className="mascot-section-placeholder" aria-label="Маскот загружается" />}>
            <FrogMascot size={340} name="Ква" followPointer />
          </Suspense>
          <span className="mascot-section-hint">Подвигайте курсором</span>
        </div>
      </div>
    </section>
  );
}
