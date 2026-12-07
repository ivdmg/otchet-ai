import { useCallback, useEffect, useState } from "react";
import { Activity, ChevronLeft, ChevronRight, RefreshCw } from "lucide-react";
import { errorText, money, type PrototypeApi } from "./prototypeApi";

type Hour = { time: number; requests: number; errors: number };
type Overview = {
  users: number;
  active_users_24h: number;
  orders: number;
  verified_test_revenue_kopecks: number;
  simulated_orders: number;
  reported_tokens: number;
  models: { model: string; tokens: number; jobs: number }[];
  daily_tokens: number;
  reserved_execution_tokens: number;
  reserved_admission_tokens: number;
  provider_spend_usd: number | null;
  provider_key_remaining_usd: number | null;
  jobs: Record<string, number>;
  completed_p95_seconds: number | null;
  recent_failures: { reason: string; count: number }[];
  queue_depth: number;
  oldest_queue_seconds: number;
};
type AccountPage = {
  page: number; pages: number; total: number;
  items: {
    email: string; created: number; verified: boolean; admin: boolean;
    documents: number; last_document: number | null; orders: number;
  }[];
};

const number = (value: number) => value.toLocaleString("ru-RU");
const date = (value: number) => new Date(value * 1000).toLocaleString("ru-RU");
const hour = (value: number) => new Date(value * 1000).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
const dollars = (value: number | null) => value === null ? "Нет данных" : "$" + value.toFixed(2);

const jobLabels: Record<string, string> = {
  queued: "В очереди", running: "В работе", retry: "Ждут повтора",
  paused: "На паузе", completed: "Готовы", failed: "Сбой", cancelled: "Отменены",
};

const periods = { hour: "Час", day: "День", week: "Неделя", month: "Месяц" };
type Period = keyof typeof periods;

function useAdminData<T>(api: PrototypeApi, path: string, revision: number) {
  const [result, setResult] = useState<{ path: string; revision: number; data?: T; error?: string }>();
  useEffect(() => {
    const controller = new AbortController();
    api.request<T>(path, "GET", undefined, controller.signal)
      .then(data => { if (!controller.signal.aborted) setResult({ path, revision, data }); })
      .catch(cause => {
        if (!controller.signal.aborted) setResult({ path, revision, error: errorText(cause) });
      });
    return () => controller.abort();
  }, [api, path, revision]);
  return result?.path === path && result.revision === revision ? result : undefined;
}

function TrafficChart({ api, revision }: { api: PrototypeApi; revision: number }) {
  const [period, setPeriod] = useState<Period>("day");
  const result = useAdminData<{ points: Hour[] }>(api, "/admin/traffic?period=" + period, revision);
  const points = result?.data?.points ?? [];
  const maximum = Math.max(1, ...points.map(point => point.requests));
  const label = (value: number) => period === "hour" || period === "day" ? hour(value)
    : new Date(value * 1000).toLocaleDateString("ru-RU", { day: "numeric", month: "short", timeZone: "UTC" });
  return <section className="admin-card admin-traffic">
    <h2>Запросы API</h2>
    {result?.error && <p role="alert">{result.error}</p>}
    {!result && <p role="status">Загружаем график…</p>}
    {points.length > 0 && <>
      <p>{number(points.reduce((sum, point) => sum + point.requests, 0))} запросов · {number(points.reduce((sum, point) => sum + point.errors, 0))} ошибок 5xx</p>
      <div className="admin-bars" style={{ gridTemplateColumns: `repeat(${points.length},minmax(0,1fr))` }} aria-hidden="true">
        {points.map(point => <div key={point.time} className="admin-bar-slot"
          title={`${label(point.time)} · запросов ${point.requests} · ошибок 5xx ${point.errors}`}>
          <div className="admin-bar" style={{ height: `${point.requests / maximum * 100}%` }}>
            {point.errors > 0 && <span style={{ height: `${point.errors / point.requests * 100}%` }}/>}
          </div>
        </div>)}
      </div>
      <div className="admin-axis"><span>{label(points[0].time)}</span><span>{label(points[points.length-1].time)}</span></div>
    </>}
    <div className="admin-periods" role="group" aria-label="Период запросов">
      {(Object.keys(periods) as Period[]).map(key => <button key={key} type="button"
        aria-pressed={key === period} onClick={() => setPeriod(key)}>{periods[key]}</button>)}
    </div>
    {points.length > 0 && <details><summary>Значения по интервалам</summary>
      <ul>{points.map(point => <li key={point.time}>{label(point.time)} — {point.requests} запросов, {point.errors} ошибок 5xx</li>)}</ul>
    </details>}
  </section>;
}

function Accounts({ api, revision }: { api: PrototypeApi; revision: number }) {
  const [page, setPage] = useState(1);
  const result = useAdminData<AccountPage>(api, "/admin/accounts?page=" + page, revision);
  const data = result?.data;
  return <section className="admin-card">
    <h2>Аккаунты</h2>
    {result?.error && <p role="alert">{result.error}</p>}
    {!result && <p role="status">Загружаем аккаунты…</p>}
    {data && <>
      <div className="admin-table-scroll"><table className="admin-table">
        <thead><tr><th scope="col">Аккаунт</th><th scope="col">Регистрация</th><th scope="col">Работы</th><th scope="col">Заказы</th><th scope="col">Последняя работа</th></tr></thead>
        <tbody>{data.items.map(user => <tr key={user.email}>
          <th scope="row">{user.email}<small>{user.admin ? "Администратор" : user.verified ? "Подтверждён" : "Почта не подтверждена"}</small></th>
          <td>{date(user.created)}</td><td>{user.documents}</td><td>{user.orders}</td><td>{user.last_document ? date(user.last_document) : "—"}</td>
        </tr>)}</tbody>
      </table></div>
      <nav className="admin-pagination" aria-label="Страницы аккаунтов">
        <button type="button" className="button button-outline" aria-label="Предыдущая страница" disabled={data.page <= 1} onClick={() => setPage(data.page-1)}><ChevronLeft size={16}/></button>
        <span aria-live="polite">{data.page} / {data.pages} · всего {number(data.total)}</span>
        <button type="button" className="button button-outline" aria-label="Следующая страница" disabled={data.page >= data.pages} onClick={() => setPage(data.page+1)}><ChevronRight size={16}/></button>
      </nav>
    </>}
  </section>;
}

export function AdminOverview({ api }: { api: PrototypeApi }) {
  const [revision, setRevision] = useState(0);
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const refresh = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError("");
    try { setData(await api.request<Overview>("/admin/overview", "GET", undefined, signal)); }
    catch (cause) {
      if (!signal?.aborted) {
        setData(null);
        setError(errorText(cause));
      }
    }
    finally { if (!signal?.aborted) setLoading(false); }
  }, [api]);
  useEffect(() => {
    const controller = new AbortController();
    void refresh(controller.signal);
    return () => controller.abort();
  }, [refresh]);
  return <div className="admin-overview">
    <div className="page-heading admin-heading">
      <div><div className="eyebrow">СОСТОЯНИЕ СЕРВИСА</div><h1>Админ-панель</h1></div>
      <button className="button button-outline" disabled={loading} onClick={() => {setRevision(value => value+1);void refresh();}}><RefreshCw size={16}/> Обновить</button>
    </div>
    {error && <p role="alert" className="form-error">{error}</p>}
    {loading && !data && <p role="status">Загружаем показатели…</p>}
    {data && <>
      <div className="admin-grid">
        <section className="admin-card"><h2>Пользователи</h2><strong>{number(data.users)}</strong><p>Создавали работы за сутки · {number(data.active_users_24h)}</p></section>
        <section className="admin-card"><h2>Заказы</h2><strong>{number(data.orders)}</strong><p>Мок-заказов · {number(data.simulated_orders)}</p></section>
        <section className="admin-card"><h2>Очередь</h2><strong>{number(data.queue_depth)}</strong><p>Планы и работы в очереди, работе или повторе. Старейшая ожидающая задача · {Math.floor(data.oldest_queue_seconds / 60)} мин.</p></section>
        <section className="admin-card"><h2>Токены по ответам AI</h2><strong>{number(data.reported_tokens)}</strong><p>Дневной лимит приложения · {number(data.daily_tokens)}</p><p>Остаток для новых задач · {number(Math.max(0, data.daily_tokens - data.reserved_admission_tokens))}</p><p>Остаток для выполнения · {number(Math.max(0, data.daily_tokens - data.reserved_execution_tokens))}</p></section>
        <section className="admin-card"><h2>Расходы AI</h2><strong>{dollars(data.provider_spend_usd)}</strong><p>Остаток лимита ключа · {dollars(data.provider_key_remaining_usd)}</p><p>Данные текущего ключа OpenRouter. Баланс аккаунта и стоимость отдельных работ здесь не учитываются.</p></section>
        <section className="admin-card"><h2>Выручка</h2><strong>0 ₽</strong><p>Режим песочницы. Оборот тестового шлюза после возвратов · {money(data.verified_test_revenue_kopecks)} ₽.</p></section>
      </div>
      <div className="admin-details">
        <TrafficChart api={api} revision={revision}/>
        <section className="admin-card"><h2><Activity size={18}/> Генерация работ</h2>
          <dl className="admin-status">{Object.entries(jobLabels).map(([key, label]) => <div key={key}><dt>{label}</dt><dd>{number(data.jobs[key] ?? 0)}</dd></div>)}</dl>
          <p>Время выдачи для 95% завершённых работ за сутки · {data.completed_p95_seconds === null ? "нет данных" : `${Math.ceil(data.completed_p95_seconds / 60)} мин.`}</p>
          {data.recent_failures.length > 0 && <>
            <h3>Сбои и паузы за сутки</h3>
            <ul className="admin-models">{data.recent_failures.map(({reason,count}) => <li key={reason}>{reason} · {number(count)}</li>)}</ul>
          </>}
          <h3>Расход по моделям</h3>
          {data.models.length ? <ul className="admin-models">{data.models.map((model) => <li key={model.model}>{model.model} · {number(model.tokens)} токенов · {number(model.jobs)} задач</li>)}</ul> : <p>Пока нет задач.</p>}
        </section>
      </div>
      <Accounts api={api} revision={revision}/>
    </>}
  </div>;
}
