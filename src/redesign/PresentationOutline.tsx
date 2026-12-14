import { ArrowLeft, ArrowRight, Loader2 } from 'lucide-react';
import { ChromeButton } from './Chrome';

export type SlidePlan = { title: string; subtitle: string; purpose?: string };
export type ImageStyle = 'realistic' | 'cartoon' | 'graphic';
export const IMAGE_STYLES: { id: ImageStyle; label: string; description: string }[] = [
  { id: 'realistic', label: 'Реалистичный', description: 'Фотографии и естественный свет' },
  { id: 'cartoon', label: 'Мультяшный', description: 'Персонажи и мягкие иллюстрации' },
  { id: 'graphic', label: 'Графический', description: 'Лаконичная графика и геометрия' },
];

export function PresentationOutline({ slides, count, loading, onChange }: {
  slides: SlidePlan[]; count: number; loading: boolean; onChange: (slides: SlidePlan[]) => void;
}) {
  const items = slides.length ? slides : Array.from({ length: count }, () => ({ title: '', subtitle: '' }));
  const edit = (index: number, patch: Partial<SlidePlan>) => onChange(slides.map((slide, i) => i === index ? { ...slide, ...patch } : slide));
  const move = (index: number, direction: number) => {
    const next = [...slides];
    [next[index], next[index + direction]] = [next[index + direction], next[index]];
    onChange(next);
  };
  return <div className="presentation-outline">
    <p className="quiet-note">{count} слайдов: первый — тема и подзаголовок, последний — выводы. Изображения появятся только там, где их предусматривает выбранный шаблон.</p>
    {items.map((slide, index) => <section className="chapter-block slide-plan-block" key={index}>
      <div className="chapter-heading">
        <span className="chapter-number">{String(index + 1).padStart(2, '0')}</span>
        <div className="outline-input-wrap"><input
          aria-label={`Название слайда ${index + 1}`} maxLength={120} minLength={3}
          className={loading ? 'outline-input-loading' : ''}
          value={loading ? '' : slide.title} placeholder={loading ? 'Составляем слайд…' : 'Заголовок слайда'}
          onChange={event => edit(index, { title: event.target.value })}
        />{loading && <Loader2 className="spin outline-input-spinner" size={16} />}</div>
        <div className="chapter-actions">
          <ChromeButton type="button" className="icon-button" aria-label={`Поднять слайд ${index + 1}`} disabled={!slides.length || index <= 1 || index === slides.length - 1} onClick={() => move(index, -1)}><ArrowLeft className="rotate-up" size={15} /></ChromeButton>
          <ChromeButton type="button" className="icon-button" aria-label={`Опустить слайд ${index + 1}`} disabled={!slides.length || index === 0 || index >= slides.length - 2} onClick={() => move(index, 1)}><ArrowRight className="rotate-up" size={15} /></ChromeButton>
        </div>
      </div>
      <div className="slide-plan-description"><label htmlFor={`slide-summary-${index}`}>{index === 0 ? 'Подзаголовок темы' : 'Что раскрываем на слайде'}</label><textarea
        id={`slide-summary-${index}`} rows={2} maxLength={180} value={loading ? '' : slide.subtitle}
        placeholder={loading ? 'Подбираем содержание…' : 'Ключевая мысль и содержание слайда'}
        onChange={event => edit(index, { subtitle: event.target.value })}
      /></div>
    </section>)}
  </div>;
}
