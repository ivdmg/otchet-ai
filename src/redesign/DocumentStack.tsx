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

const paragraphs = [
  "Актуальность исследования обусловлена развитием цифровой экономики и изменением способов взаимодействия организаций с потребителями. Электронная коммерция становится важным инструментом повышения эффективности хозяйственной деятельности, расширения рынков сбыта и совершенствования качества обслуживания.",
  "В современных условиях цифровые технологии охватывают все этапы торгового процесса: от поиска информации и выбора товара до оплаты, доставки и последующего сопровождения заказа. Это требует системного изучения организационных и экономических особенностей электронной торговли.",
  "Цель работы заключается в исследовании направлений развития электронной коммерции и определении факторов, влияющих на результативность её применения. Для достижения поставленной цели необходимо рассмотреть теоретические основы, проанализировать существующие подходы и сформулировать практические рекомендации.",
  "Объектом исследования выступает электронная коммерция как форма организации торговой деятельности. Предмет исследования составляют экономические отношения и управленческие инструменты, возникающие в процессе развития цифровых каналов продаж.",
  "Методологическую основу исследования составляют методы сравнительного и системного анализа, обобщения и классификации. Информационная база включает научные публикации, нормативные документы и материалы открытой статистической отчётности.",
  "Практическая значимость работы определяется возможностью использования полученных результатов при совершенствовании деятельности торговых организаций. Структура работы включает введение, две главы, заключение и список использованных источников.",
];

function PaperContent({ index }: { index: number }) {
  if (index === 0) return (
    <div className="document-stack-print print-cover">
      <div className="print-ministry">МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ<br />РОССИЙСКОЙ ФЕДЕРАЦИИ</div>
      <div>Федеральное государственное бюджетное<br />образовательное учреждение высшего образования</div>
      <div className="print-university">РОССИЙСКИЙ ЭКОНОМИЧЕСКИЙ УНИВЕРСИТЕТ</div>
      <div className="print-department">Кафедра экономики и управления</div>
      <div className="print-cover-title"><h4>КУРСОВАЯ РАБОТА</h4><p>по дисциплине «Цифровая экономика»</p><b>на тему: «Развитие электронной коммерции<br />в современных условиях»</b></div>
      <div className="print-author">Выполнил: студент группы ЭК-21<br />Иванов Иван Иванович<br /><br />Научный руководитель:<br />к. э. н., доцент Петрова А. С.</div>
      <div className="print-city">Москва 2026</div>
    </div>
  );
  if (index === 1) return (
    <div className="document-stack-print print-contents">
      <h4>СОДЕРЖАНИЕ</h4>
      {[
        ["ВВЕДЕНИЕ", "3"],
        ["1 ТЕОРЕТИЧЕСКИЕ ОСНОВЫ ЭЛЕКТРОННОЙ КОММЕРЦИИ", "5"],
        ["1.1 Понятие и сущность электронной коммерции", "5"],
        ["1.2 Основные формы и модели электронной торговли", "9"],
        ["2 АНАЛИЗ РАЗВИТИЯ ЭЛЕКТРОННОЙ КОММЕРЦИИ", "14"],
        ["2.1 Современное состояние и тенденции развития", "14"],
        ["2.2 Направления совершенствования цифровых продаж", "20"],
        ["ЗАКЛЮЧЕНИЕ", "26"], ["СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", "28"],
      ].map(([label, page]) => <div className="print-toc-row" key={label}><span>{label}</span><i /><span>{page}</span></div>)}
    </div>
  );
  if (index === 5) return (
    <div className="document-stack-print print-bibliography">
      <h4>СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ</h4>
      {[
        "ГОСТ 7.32–2017. Система стандартов по информации, библиотечному и издательскому делу. Отчёт о научно-исследовательской работе. Структура и правила оформления. — Москва : Стандартинформ, 2017.",
        "ГОСТ Р 7.0.5–2008. Библиографическая ссылка. Общие требования и правила составления. — Москва : Стандартинформ, 2008.",
        "Российская Федерация. Законы. Об информации, информационных технологиях и о защите информации : Федеральный закон № 149-ФЗ от 27 июля 2006 года.",
        "Российская Федерация. Законы. О защите прав потребителей : Закон Российской Федерации № 2300-1 от 7 февраля 1992 года.",
        "Федеральная служба государственной статистики : официальный сайт. — URL: https://rosstat.gov.ru (дата обращения: 10.12.2026).",
        "Министерство экономического развития Российской Федерации : официальный сайт. — URL: https://economy.gov.ru (дата обращения: 10.12.2026).",
      ].map((text, i) => <p key={text}>{i + 1}. {text}</p>)}
    </div>
  );
  const heading = index === 2 ? "ВВЕДЕНИЕ" : index === 4 ? "ЗАКЛЮЧЕНИЕ" : "1 ТЕОРЕТИЧЕСКИЕ ОСНОВЫ ЭЛЕКТРОННОЙ КОММЕРЦИИ";
  return (
    <div className="document-stack-print print-body">
      <h4>{heading}</h4>
      {index === 3 && <h5>1.1 Понятие и сущность электронной коммерции</h5>}
      {paragraphs.slice(0, index === 3 ? 3 : 6).map(text => <p key={text}>{text}</p>)}
      {index === 3 && <>
        <div className="print-table-caption">Таблица 1 — Основные модели электронной коммерции</div>
        <table><thead><tr><th>Модель</th><th>Участники взаимодействия</th><th>Особенности</th></tr></thead><tbody><tr><td>B2C</td><td>Бизнес — потребитель</td><td>Розничная торговля</td></tr><tr><td>B2B</td><td>Бизнес — бизнес</td><td>Корпоративные закупки</td></tr><tr><td>C2C</td><td>Потребитель — потребитель</td><td>Торговые площадки</td></tr></tbody></table>
        <p>{paragraphs[4]}</p>
      </>}
    </div>
  );
}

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
      // Begin unfolding while the scene is entering the viewport, before it sticks.
      const entryLead = Math.min(window.innerHeight * 0.42, 320);
      const spread = Math.min(1, Math.max(0,
        (stickyTop + entryLead - track.getBoundingClientRect().top) / (entryLead + travel * 0.18),
      ));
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
          Посмотреть пример ↗
        </a>
      </header>
      <div className="document-stack-track" ref={trackRef}>
        <div className="document-stack-scene" ref={sceneRef}>
          <ol className="document-stack-pages wrap">
            {pages.map(({ title, description }, index) => (
              <li className="document-stack-layer" key={title} style={{ "--index": index } as CSSProperties}>
                <div className="document-stack-paper" data-cover={index === 0 || undefined} aria-hidden="true">
                  <PaperContent index={index} />
                  {index > 0 && <small>{[0, 2, 3, 5, 26, 28][index]}</small>}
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
