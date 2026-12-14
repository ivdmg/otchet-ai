import { useRef, useState } from 'react';
import * as Dialog from '@radix-ui/react-dialog';
import { ArrowLeft, ArrowRight, Check, ImageIcon, LayoutTemplate, Type, X } from 'lucide-react';
import { ChromeButton } from './Chrome';
import templateCatalog from '../../public/presentation-templates/catalog.json';

export type PresentationTemplate = {
  id: string;
  name: string;
  description: string;
  tags: string[];
  preview_count: number;
  colors: string[];
  fonts?: string[];
  image_frames?: number;
  preview_format?: 'png' | 'svg' | 'jpg' | 'webp';
  preview_width?: number;
  preview_height?: number;
  hidden?: boolean;
};

/** Every deck is built from a real uploaded PPTX; monochrome is the neutral default. */
export const DEFAULT_PRESENTATION_TEMPLATE = 'native-mono';
const catalog = (templateCatalog as PresentationTemplate[]).filter(item => !item.hidden);
export const presentationTemplates = catalog;
const fallback: PresentationTemplate = catalog[0] || {
  id: DEFAULT_PRESENTATION_TEMPLATE, name: 'Монохром', description: 'Белый фон, строгая геометрия.',
  tags: [], colors: ['000000', '3F3F3F', 'FFFFFF'], preview_count: 0,
};
const selectedTemplate = (value?: string) => catalog.find(item => item.id === value) || catalog.find(item => item.id === DEFAULT_PRESENTATION_TEMPLATE) || fallback;
const previewUrl = (item: PresentationTemplate, page: number) => `/presentation-templates/${item.id}-${page}.${item.preview_format || 'webp'}`;
export const normalizePresentationTemplateId = (value?: string) => selectedTemplate(value).id;
const palette = (item: PresentationTemplate) => item.colors.slice(0, 3).map(color => color.startsWith('#') ? color : '#' + color);
const plural = (n: number, one: string, few: string, many: string) => {
  const mod100 = Math.abs(n) % 100, mod10 = mod100 % 10;
  if (mod100 > 10 && mod100 < 20) return many;
  if (mod10 > 1 && mod10 < 5) return few;
  if (mod10 === 1) return one;
  return many;
};
const layouts = (n: number) => `${n} ${plural(n, 'макет', 'макета', 'макетов')}`;
const frames = (n: number) => `${n} ${plural(n, 'кадр', 'кадра', 'кадров')}`;
const meta = (item: PresentationTemplate) => [
  layouts(item.preview_count),
  item.image_frames ? `${frames(item.image_frames)} для изображений` : 'без обязательных фото',
  item.fonts?.length ? item.fonts.slice(0, 2).join(' · ') : '',
].filter(Boolean);

export function PresentationTemplates({ value, onChange, disabled = false }: {
  value: string; onChange: (id: string) => void; disabled?: boolean;
}) {
  const railRef = useRef<HTMLDivElement>(null);
  const launchRef = useRef<HTMLElement | null>(null);
  const [preview, setPreview] = useState<PresentationTemplate | null>(null);
  const [position, setPosition] = useState({ first: true, last: false });
  const selected = selectedTemplate(value);
  const select = (item: PresentationTemplate) => {
    if (!disabled && selected.id !== item.id) onChange(item.id);
  };
  const updatePosition = () => {
    const rail = railRef.current;
    if (rail) setPosition({ first: rail.scrollLeft <= 2, last: rail.scrollLeft + rail.clientWidth >= rail.scrollWidth - 2 });
  };
  const shift = (direction: number) => {
    const rail = railRef.current;
    rail?.scrollBy({ left: direction * (rail.clientWidth * .85), behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' });
  };
  const open = (item: PresentationTemplate, source: HTMLElement) => {
    if (!item.preview_count) { select(item); return; }
    launchRef.current = source;
    setPreview(item);
  };
  return <section className="presentation-template-picker" aria-labelledby="presentation-template-label">
    <div className="template-picker-heading">
      <div><h3 id="presentation-template-label">Дизайн презентации</h3><p>Откройте шаблон и пролистайте макеты. Сетка, шрифты и палитра сохранятся, а текст и изображения подставим по вашей теме.</p></div>
      <div className="template-carousel-controls" aria-label="Листать шаблоны">
        <ChromeButton type="button" className="icon-button" aria-label="Предыдущие шаблоны" disabled={position.first} onClick={() => shift(-1)}><ArrowLeft size={17} aria-hidden="true" /></ChromeButton>
        <ChromeButton type="button" className="icon-button" aria-label="Следующие шаблоны" disabled={position.last} onClick={() => shift(1)}><ArrowRight size={17} aria-hidden="true" /></ChromeButton>
      </div>
    </div>
    <div className="template-carousel" ref={railRef} onScroll={updatePosition} role="list" aria-label="Шаблоны презентации">
      {catalog.map(item => <article key={item.id} role="listitem" className={`template-card${selected.id === item.id ? ' is-selected' : ''}`}>
        <button type="button" className="template-open" onClick={event => open(item, event.currentTarget)}
          aria-label={`Открыть все макеты шаблона «${item.name}»`}>
          {item.preview_count ? <img src={previewUrl(item, 1)} alt={`Титульный макет шаблона «${item.name}»`} loading="lazy" width={item.preview_width || 1280} height={item.preview_height || 720} /> :
            <span className="template-auto-cover"><LayoutTemplate size={24} aria-hidden="true" /><strong>{item.name}</strong></span>}
          {selected.id === item.id && <span className="template-card-badge"><Check size={12} aria-hidden="true" />Выбран</span>}
          <span className="template-card-copy">
            <span className="template-card-title"><strong>{item.name}</strong><span className="template-palette" aria-hidden="true">{palette(item).map((color, i) => <i key={i} style={{ backgroundColor: color }} />)}</span></span>
            <span className="template-card-description">{item.description}</span>
            <span className="template-card-meta">{meta(item).map((line, i) => i === 1 && item.image_frames
              ? <span key={line} className="template-card-meta-item"><ImageIcon size={11} aria-hidden="true" />{line}</span>
              : <span key={line} className="template-card-meta-item">{i === 2 ? <Type size={11} aria-hidden="true" /> : null}{line}</span>)}</span>
          </span>
        </button>
        <ChromeButton type="button" className="template-select" aria-label={`Выбрать шаблон «${item.name}»`} aria-pressed={selected.id === item.id} disabled={disabled} onClick={() => select(item)}>
          <Check size={15} aria-hidden="true" />
        </ChromeButton>
      </article>)}
    </div>
    <p className="template-selection-status" role="status"><Check size={13} aria-hidden="true" />Выбран шаблон «{selected.name}»<span> · {layouts(selected.preview_count)} · {catalog.length} {plural(catalog.length, 'шаблон', 'шаблона', 'шаблонов')}</span></p>
    <Dialog.Root open={!!preview} onOpenChange={isOpen => !isOpen && setPreview(null)}>
      <Dialog.Portal>
        <Dialog.Overlay className="dialog-overlay template-dialog-overlay" />
        <Dialog.Content className="dialog-content template-dialog"
          onCloseAutoFocus={event => { event.preventDefault(); launchRef.current?.focus(); }}>
          {preview && <>
            <header className="template-dialog-header">
              <div className="template-dialog-heading">
                <div className="template-dialog-title"><span className="template-dialog-eyebrow">МАКЕТЫ ШАБЛОНА</span><Dialog.Title>{preview.name}</Dialog.Title></div>
                <div className="template-dialog-action"><ChromeButton type="button" className={`button template-dialog-select ${selected.id === preview.id ? 'button-outline' : 'button-primary'}`} disabled={disabled} aria-pressed={selected.id === preview.id} onClick={() => select(preview)}><Check size={16} aria-hidden="true" />{selected.id === preview.id ? 'Шаблон выбран' : 'Выбрать шаблон'}</ChromeButton></div>
                <Dialog.Close className="icon-button" aria-label="Закрыть предпросмотр"><X size={21} aria-hidden="true" /></Dialog.Close>
              </div>
              <Dialog.Description className="template-dialog-description">{preview.description}</Dialog.Description>
              <div className="template-dialog-facts">
                <span className="template-palette" aria-hidden="true">{palette(preview).map((color, i) => <i key={i} style={{ backgroundColor: color }} />)}</span>
                <span>{layouts(preview.preview_count)}</span>
                <span>{preview.image_frames ? `${frames(preview.image_frames)} для изображений` : 'текстовые макеты без обязательных фото'}</span>
                {preview.fonts?.length ? <span>{preview.fonts.slice(0, 3).join(' · ')}</span> : null}
              </div>
              <p className="template-dialog-note">Текст и изображения подставим по вашей теме. Расположение блоков, маски, векторные элементы и палитра останутся из шаблона.</p>
            </header>
            <div className="template-slide-scroll" role="region" aria-label={`Все макеты шаблона «${preview.name}»`} tabIndex={0}>
              <ol className="template-slide-list">
                {Array.from({ length: preview.preview_count }, (_, index) => index + 1).map(number => <li key={`${preview.id}-${number}`} className="template-preview-slide">
                  <div className="template-slide-caption"><span>Макет {String(number).padStart(2, '0')}</span><span>{number} / {preview.preview_count}</span></div>
                  <img src={previewUrl(preview, number)} alt={`Макет ${number} шаблона «${preview.name}»`} width={preview.preview_width || 1280} height={preview.preview_height || 720} loading={number > 2 ? 'lazy' : 'eager'} decoding="async" />
                </li>)}
              </ol>
            </div>
          </>}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  </section>;
}
