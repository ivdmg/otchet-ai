import { useEffect, useRef, type CSSProperties } from "react";

import "./document-stack.css";

const pages = [
  {
    title: "Титульный лист",
    description: "Вуз, тема работы, автор и руководитель.",
    heading: "Дипломная работа",
    text: ["Развитие электронной коммерции", "Дисциплина: менеджмент", "Москва — 2026"],
  },
  {
    title: "Содержание",
    description: "Главы и подразделы с номерами страниц.",
    heading: "Содержание",
    text: ["Введение ........................ 3", "Направления развития электронной торговли ............. 4", "Заключение и источники ............ 5"],
  },
  {
    title: "Введение",
    description: "Актуальность темы, цель и задачи работы.",
    heading: "Введение",
    text: ["Электронная коммерция объединяет цифровые каналы продаж, управление ассортиментом и логистические процессы."],
  },
  {
    title: "Основная часть",
    description: "Главы с анализом, таблицами и выводами.",
    heading: "Электронная торговля",
    text: ["Каталог: полнота описаний товаров.", "Оформление заказа: понятные условия доставки.", "Поддержка: своевременные ответы покупателю."],
  },
  {
    title: "Заключение",
    description: "Итоги исследования и ответы на задачи.",
    heading: "Заключение",
    text: ["Рассмотренная тема требует последовательного анализа теоретических положений и практических примеров.", "Выводы должны опираться на проверенные источники."],
  },
  {
    title: "Список источников",
    description: "Книги, статьи и другие материалы работы.",
    heading: "Источники по оформлению",
    text: ["1. ГОСТ 7.32–2017. Структура и правила оформления отчёта о НИР.", "2. ГОСТ Р 7.0.5–2008. Библиографическая ссылка."],
  },
];

export function DocumentStack() {
  const trackRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const track = trackRef.current;
    const scene = sceneRef.current;
    if (!track || !scene) return;

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const rows = Array.from(scene.querySelectorAll(".document-stack-layer"));
    let frame = 0;
    let previous = -1;

    const update = () => {
      frame = 0;
      if (reducedMotion.matches) {
        rows[previous]?.removeAttribute("data-active");
        previous = -1;
        return;
      }

      const travel = Math.max(1, track.offsetHeight - scene.offsetHeight);
      const stickyTop = Number.parseFloat(getComputedStyle(scene).top) || 0;
      const progress = Math.min(1, Math.max(0, (stickyTop - track.getBoundingClientRect().top) / travel));
      const spread = Math.min(1, progress / 0.30);
      scene.style.setProperty("--spread", String(spread * (2 - spread)));

      const next = Math.min(rows.length - 1, Math.floor(Math.max(0, progress - 0.18) / 0.82 * rows.length));
      if (next !== previous) {
        rows[previous]?.removeAttribute("data-active");
        rows[next].setAttribute("data-active", "");
        previous = next;
      }
    };
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };

    update();
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    reducedMotion.addEventListener("change", schedule);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      reducedMotion.removeEventListener("change", schedule);
    };
  }, []);

  return (
    <section className="document-stack" aria-labelledby="document-stack-heading">
      <header className="document-stack-heading wrap">
        <h2 id="document-stack-heading">Из чего состоит работа</h2>
        <a href={`${import.meta.env.BASE_URL}samples/thesis-example.pdf`} target="_blank" rel="noopener noreferrer">
          Прочитать образец в PDF ↗
        </a>
      </header>
      <div className="document-stack-track" ref={trackRef}>
        <div className="document-stack-scene" ref={sceneRef}>
          <ol className="document-stack-pages wrap">
            {pages.map(({ title, description, heading, text }, index) => (
              <li className="document-stack-layer" key={title} style={{ "--index": index } as CSSProperties}>
                <div className="document-stack-paper" data-cover={index === 0 || undefined} aria-hidden="true">
                  <div className="document-stack-print">
                    <strong>{heading}</strong>
                    {text.map((paragraph) => <p key={paragraph}>{paragraph}</p>)}
                  </div>
                  <small>{index + 1}</small>
                </div>
                <div className="document-stack-caption">
                  <h3>{title}</h3>
                  <p>{description}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}
