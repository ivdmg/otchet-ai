export type Job = {
  id: string;
  kind: string;
  status: string;
  stage: string;
  current_section: string;
  completed_units: number;
  total_units: number;
  percent: number;
  error: string;
  retry_at: number;
};
export type Order = {
  payment_mode?: string;
  id: string;
  method: string;
  state: string;
  amount_kopecks: number;
  checkout_url: string | null;
  refunds: { id: string; state: string; error: string }[];
};
export type Document = {
  created?: number;
  id: string;
  topic: string;
  doc_type: string;
  state: string;
  plan: { sections: string[] } | null;
  approved_plan: { sections: string[] } | null;
  jobs: Job[];
  order: Order | null;
  download_url: string | null;
};
export type Catalog = {
  payment_mode?: string;
  price_kopecks: number;
  bonus_hundredths: number;
  retention_days: number;
  max_sections: number;
};
export type Referral = {
  link: string;
  registered: number;
  qualified: number;
  available: number;
  pending: number;
  held: number;
  reserved: number;
  debt: number;
  remaining_to_standard: number;
  standard_price_hundredths: number;
  maturation_days: number;
  history: {
    operation_id: string;
    kind: string;
    amount: number;
    created: number;
  }[];
};
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    public retryAfter = 0,
  ) {
    super(code);
  }
}
export class PrototypeApi {
  csrf = "";
  constructor(public expired: () => void) {}
  async request<T>(
    path: string,
    method = "GET",
    body?: unknown,
    signal?: AbortSignal,
  ): Promise<T> {
    if (import.meta.env.VITE_DEMO_MODE === "true") {
      throw new ApiError(503, "demo_mode");
    }
    const response = await fetch(`/api/v1${path}`, {
      method,
      credentials: "include",
      signal: AbortSignal.any([
        signal || new AbortController().signal,
        AbortSignal.timeout(20000),
      ]),
      headers: {
        ...(this.csrf ? { "X-CSRF-Token": this.csrf } : {}),
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      if (response.status === 401 && path != "/auth/login" && path != "/auth/me") this.expired();
      throw new ApiError(
        response.status,
        typeof data.detail === "string" ? data.detail :
          path.startsWith("/auth/") && Array.isArray(data.detail) && data.detail.some((field: { loc?: string[] }) => field.loc?.includes("email"))
            ? "invalid_email" : "validation_error",
        Number(data.retry_after || response.headers.get("Retry-After") || 0),
      );
    }
    return response.json();
  }
  async download(id: string) {
    const r = await fetch(
      `/api/v1/documents/${encodeURIComponent(id)}/download`,
      {
        credentials: "include",
        signal: AbortSignal.timeout(20000),
      },
    );
    if (!r.ok) {
      if (r.status === 401) this.expired();
      throw new ApiError(r.status, "download_unavailable");
    }
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = `gostdoc-${id}.docx`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
}
export const money = (n: number) =>
  new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(n / 100);
export const statuses: Record<string, string> = {
  planning: "Составляем AI-план",
  plan_ready: "План готов к правкам",
  approved: "План утверждён",
  ordered: "Заказ создан",
  generating: "Генерация",
  checking_payment: "Проверяем оплату на сервере",
  queued: "В очереди",
  running: "AI работает",
  retry: "Ожидание повторной попытки AI",
  completed: "Готово",
  failed: "Технический сбой",
  simulated_refund: "Генерация не завершена. Тестовый заказ отменён, деньги не списывались.",
  simulated_partial_refund: "Частичный тестовый возврат, без денежного списания",
  pdf: "Конвертируем и проверяем PDF",
  draft: "Черновик",
  test_failed: "Генерация не завершилась. Денежного списания не было.",
  cancelled: "Отменено",
  payment_attention: "Оплата не определена — нужна сверка оператора",
  refund_pending: "Возврат обрабатывается",
  refund_attention: "Возврат требует помощи оператора",
  refunded: "Денежный возврат подтверждён",
  partially_refunded: "Частичный денежный возврат",
  bonus_released: "Бонусный резерв возвращён",
  expired: "Срок хранения истёк",
  archived: "Черновик архивирован",
  docx: "Сохраняем DOCX",
  pptx: "Собираем PowerPoint",
  images: "Генерируем изображения",
  slides: "Подготавливаем слайды",
  validation: "Проверяем оформление",
  bibliography: "Источники",
  intro: "Введение",
  conclusion: "Заключение",
};
export function errorText(e: unknown) {
  if (e instanceof ApiError) {
    const map: Record<string, string> = {
      demo_mode: "Это демо интерфейса. Генерация, вход и оплата здесь недоступны.",
      groq_key_missing:
        "На backend не настроен GROQ_API_KEY. Настоящий AI-план пока недоступен.",
      openrouter_key_missing: "На сервере не настроен ключ OpenRouter. AI-генерация пока недоступна.",
      deepseek_key_missing:
        "На backend не настроен ключ DeepSeek. Впишите его в .env (DEEPSEEK_API_KEY) и перезапустите сервер.",
      image_key_missing: "На сервере не настроен ключ генерации изображений. Настройки презентации сохранены.",
      image_credits_required: "Генерация презентаций временно недоступна. План и готовые материалы сохранены. Новые платные запросы не отправлены.",
      image_access_denied: "Сервис изображений временно недоступен. План и готовые материалы сохранены.",
      image_preflight_unavailable: "Сервер не смог связаться с сервисом изображений, поэтому генерация не запущена. План сохранён — попробуйте ещё раз через несколько минут.",
      image_auth: "Сервис изображений не принял ключ. Проверьте подключение провайдера.",
      image_unavailable: "Сервис изображений временно недоступен. Готовые результаты сохранены.",
      image_timeout: "Генератор изображений не ответил вовремя. Проверьте статус перед повтором.",
      ai_credits_required: "На балансе AI-провайдера недостаточно средств. Генерация остановлена.",
      ai_rate_limit: "AI-сервис временно ограничил запросы. Можно повторить позже; настройки сохранены.",
      ai_daily_limit: "Дневная квота AI-сервиса исчерпана. Вернитесь позже — настройки сохранены.",
      retry_not_due: "Подождите окончания паузы перед повторной попыткой.",
      retry_unavailable: "Этот запуск больше нельзя продолжить. Проверьте статус заказа или используйте сохранённый план.",
      plan_regeneration_used: "Бесплатная перегенерация этого плана уже использована. Его можно редактировать вручную.",
      plan_not_editable: "План сейчас нельзя изменить. Дождитесь ответа сервиса или проверьте статус заказа.",
      initial_plan_only: "План уже запрашивался. Откройте его, повторите неудачную попытку или создайте новый черновик.",
      too_many_unpaid_drafts: "У вас уже есть два незавершённых плана. Продолжите один из них в «Моих работах» или удалите ненужный черновик.",
      personal_storage_limit: "Локальный стенд достиг лимита сохранённых работ. Новая работа пока не создана.",
      saved_plan_unavailable: "Сохранённый план недоступен или срок его хранения истёк. Создайте новую работу с прежними параметрами.",
      artifact_integrity_error: "Не удалось проверить файл. Попробуйте скачать его ещё раз или проверьте статус работы.",
      delivery_not_ready: "Файлы ещё не готовы. Проверьте статус работы.",
      delivery_expired: "Срок выдачи файлов истёк. В библиотеке осталась запись о работе.",
      ai_timeout: "AI-сервис не ответил вовремя. Настройки и готовые разделы сохранены.",
      ai_unavailable: "AI-сервис временно недоступен. Можно повторить попытку позже.",
      page_count_mismatch: "Объём PDF не совпал с заказанным. Работа не выдана как готовая; платёж возвращён или бонусный резерв освобождён.",
      volume_too_small_for_structure: "Для двух глав нужно минимум 7 страниц, для трёх — 8, включая титульник и содержание.",
      yukassa_test_credentials_required:
        "На backend не настроены тестовые реквизиты ЮKassa.",
      closed_prototype:
        "Локальный сервер не прошёл private gate. Проверьте существующий .env и перезапустите npm run dev.",
      ai_access_denied: "AI-провайдер отклонил доступ (HTTP 403). Проверьте разрешения модели и сетевой доступ; заказ не завершён.",
      ai_auth: "AI-провайдер не принял авторизацию. Проверьте серверную настройку ключа.",
      stale_approval: "План изменился. Закройте окно и подтвердите актуальный план.",
      plan_hourly_limit: "Доступно до трёх AI-планов в час. Ручное редактирование бесплатно.",
      plan_daily_limit: "Дневной лимит AI-планов исчерпан. Ручное редактирование бесплатно.",
      daily_ai_budget_reserved: "Исчерпан локальный дневной бюджет приложения. Это отдельный лимит от квоты API-ключа. Новый заказ не создан, оплата не проводилась.",
      input_token_limit: "Требования или план превышают допустимый объём AI-входа. Сократите их.",
      invalid_credentials: "Неверный email или пароль.",
      email_verification_required:
        "Подтвердите email токеном из локального mail sink.",
      insufficient_bonus_or_debt:
        "Не хватает доступных бонусов или есть бонусный долг. Можно оплатить рублями.",
      invalid_email: "Введите адрес в формате name@example.org. Некоторые тестовые домены не принимаются.",
      admin_required: "Эта страница доступна только администратору.",
      validation_error:
        "Проверьте поля: тема 8–400 символов, пароль 12–128. Для презентации нужно 10–30 слайдов с заполненными заголовками; для текста — 2–3 главы с уникальными параграфами.",
      email_exists: "Этот email уже зарегистрирован.",
      invalid_or_expired_token: "Токен истёк или уже использован.",
      download_unavailable:
        "Файл недоступен: проверьте вход, владельца и срок хранения.",
    };
    return (
      map[e.code] ||
      (e.status === 401
        ? "Сессия истекла. Войдите снова; форма сохранена."
        : e.status === 409
          ? "Состояние изменилось на сервере. Обновите работу перед повтором."
          : e.status === 404
            ? "Работа не найдена или недоступна этому аккаунту. Вернитесь в «Мои работы»."
          : e.status === 429
            ? "Лимит запросов. Сделайте паузу перед повтором."
            : "Не удалось выполнить действие. Настройки сохранены; попробуйте ещё раз или вернитесь к параметрам.")
    );
  }
  return "Не удалось связаться с сервером. Проверьте сеть. Существующий заказ не нужно оплачивать повторно.";
}
