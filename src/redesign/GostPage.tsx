import "./gost-page.css";

const highlights = ["Поля и отступы", "Шрифт и интервалы", "Таблицы и источники"];

export function GostPage({ active }: { active: number }) {
  return (
    <figure className="gost-preview" data-active={active} aria-label={`Пример страницы работы. Подсвечено: ${highlights[active]}`}>
      <div className="gost-page">
        <div className="gost-margin gost-margin-top">20 мм</div>
        <div className="gost-margin gost-margin-left">30 мм</div>
        <div className="gost-margin gost-margin-right">15 мм</div>
        <div className="gost-margin gost-margin-bottom">20 мм</div>
        <article className="gost-page-content">
          <h3>1 ЭЛЕКТРОННАЯ КОММЕРЦИЯ</h3>
          <h4>1.1 Основные модели цифровой торговли</h4>
          <div className="gost-prose">
            <p><span className="gost-indent" aria-hidden="true" />Электронная коммерция представляет собой совокупность экономических отношений, возникающих при продаже товаров и услуг с использованием цифровых технологий. Развитие торговых платформ расширяет возможности взаимодействия продавцов и покупателей.</p>
            <p>Выбор модели электронной торговли зависит от состава участников и характера сделки. Основные формы взаимодействия представлены в таблице 1.</p>
          </div>
          <div className="gost-table-block">
            <p className="gost-table-caption">Таблица 1 — Модели электронной коммерции</p>
            <table>
              <thead><tr><th>Модель</th><th>Участники</th><th>Пример</th></tr></thead>
              <tbody>
                <tr><td>B2C</td><td>Бизнес — потребитель</td><td>Интернет-магазин</td></tr>
                <tr><td>B2B</td><td>Бизнес — бизнес</td><td>Оптовая платформа</td></tr>
                <tr><td>C2C</td><td>Потребитель — потребитель</td><td>Сервис объявлений</td></tr>
              </tbody>
            </table>
          </div>
          <div className="gost-prose">
            <p>Цифровые каналы позволяют автоматизировать обработку заказов и повысить доступность товаров. При этом результативность торговли определяется качеством сервиса, надёжностью оплаты и организацией доставки.</p>
            <p>Таким образом, развитие электронной коммерции требует комплексного подхода к управлению продажами и соблюдения единых требований к представлению информации [1].</p>
          </div>
          <div className="gost-source">1. ГОСТ 7.32–2017. Отчёт о научно-исследовательской работе. Структура и правила оформления. — Москва : Стандартинформ, 2017.</div>
        </article>
        <span className="gost-page-number">5</span>
      </div>
      <figcaption className="gost-preview-caption" aria-live="polite">{[
        "Поля 30 / 15 / 20 / 20 мм · отступ 1,25 см",
        "Times New Roman · 14 пт · интервал 1,5",
        "Нумерация таблиц · подписи · ссылки на источники",
      ][active]}</figcaption>
    </figure>
  );
}
