import { useRef, useState } from 'react';
import * as Dialog from '@radix-ui/react-dialog';
import { ArrowLeft, ArrowRight, Check, LayoutTemplate, X } from 'lucide-react';
import { ChromeButton } from './Chrome';
import templateCatalog from '../../public/presentation-templates/catalog.json';

export type PresentationTemplate = {
  id: string;
  name: string;
  description: string;
  tags: string[];
  preview_count: number;
  colors: string[];
  preview_format?: 'png' | 'svg' | 'jpg' | 'webp';
  preview_width?: number;
  preview_height?: number;
};
const automatic: PresentationTemplate = {
  id: 'auto', name: 'Без шаблона',
  description: 'Свободная композиция с выразительной типографикой и оформлением по теме.',
  tags: [], colors: ['18222B', 'EDE8DD', 'A65535'], preview_count: 0,
};
const catalog = templateCatalog as PresentationTemplate[];
const templates = catalog.some(item => item.id === 'auto') ? catalog : [automatic, ...catalog];
const previewUrl = (item: PresentationTemplate, page: number) => `/presentation-templates/${item.id}-${page}.${item.preview_format || 'svg'}`;
export const normalizePresentationTemplateId = (value?: string) => templates.some(item => item.id === value) ? value! : 'auto';

export function PresentationTemplates({ value, onChange, disabled = false }: {
  value: string; onChange: (id: string) => void; disabled?: boolean;
}) {
  const railRef = useRef<HTMLDivElement>(null);
  const launchRef = useRef<HTMLElement | null>(null);
  const [preview, setPreview] = useState<PresentationTemplate | null>(null);
  const [position, setPosition] = useState({ first: true, last: false });
  const selected = templates.find(item => item.id === normalizePresentationTemplateId(value)) || automatic;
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
      <div><h3 id="presentation-template-label">Дизайн презентации</h3><p>Откройте шаблон и пролистайте слайды вниз. Можно оставить свободное оформление.</p></div>
      <div className="template-carousel-controls" aria-label="Листать шаблоны">
        <ChromeButton type="button" className="icon-button" aria-label="Предыдущие шаблоны" disabled={position.first} onClick={() => shift(-1)}><ArrowLeft size={17} aria-hidden="true" /></ChromeButton>
        <ChromeButton type="button" className="icon-button" aria-label="Следующие шаблоны" disabled={position.last} onClick={() => shift(1)}><ArrowRight size={17} aria-hidden="true" /></ChromeButton>
      </div>
    </div>
    <div className="template-carousel" ref={railRef} onScroll={updatePosition} role="list" aria-label="Шаблоны презентации">
      {templates.map(item => <article key={item.id} role="listitem" className={`template-card${selected.id === item.id ? ' is-selected' : ''}`}>
        <button type="button" className="template-open" onClick={event => open(item, event.currentTarget)}
          disabled={disabled && !item.preview_count}
          aria-label={item.preview_count ? `Открыть слайды шаблона «${item.name}»` : 'Выбрать свободное оформление без шаблона'}>
          {item.preview_count ? <img src={previewUrl(item, 1)} alt={`Титульный слайд шаблона «${item.name}»`} loading="lazy" width={item.preview_width || 960} height={item.preview_height || 540} /> :
            <span className="template-auto-cover"><LayoutTemplate size={24} aria-hidden="true" /><strong>Ваша тема.<br />Свободная композиция.</strong><span>БЕЗ ШАБЛОНА</span></span>}
          <span className="template-card-copy"><span className="template-card-title"><strong>{item.name}</strong><span className="template-palette" aria-hidden="true">{item.colors.slice(0, 3).map((color, i) => <i key={i} style={{ backgroundColor: color.startsWith('#') ? color : '#' + color }} />)}</span></span><span className="template-card-description">{item.description}</span></span>
        </button>
        <ChromeButton type="button" className="template-select" aria-label={item.id === 'auto' ? 'Выбрать оформление без шаблона' : `Выбрать шаблон «${item.name}»`} aria-pressed={selected.id === item.id} disabled={disabled} onClick={() => select(item)}>
          <Check size={15} aria-hidden="true" />
        </ChromeButton>
      </article>)}
    </div>
    <p className="template-selection-status" role="status"><Check size={13} aria-hidden="true" />{selected.id === 'auto' ? 'Свободное оформление без шаблона' : `Выбран шаблон «${selected.name}»`}<span> · {templates.filter(item => item.id !== 'auto').length} шаблонов</span></p>
    <Dialog.Root open={!!preview} onOpenChange={isOpen => !isOpen && setPreview(null)}>
      <Dialog.Portal>
        <Dialog.Overlay className="dialog-overlay template-dialog-overlay" />
        <Dialog.Content className="dialog-content template-dialog"
          onCloseAutoFocus={event => { event.preventDefault(); launchRef.current?.focus(); }}>
          {preview && <>
            <header className="template-dialog-header">
              <div className="template-dialog-heading">
                <div className="template-dialog-title"><span className="template-dialog-eyebrow">СЛАЙДЫ ШАБЛОНА</span><Dialog.Title>{preview.name}</Dialog.Title></div>
                <div className="template-dialog-action"><ChromeButton type="button" className={`button template-dialog-select ${selected.id === preview.id ? 'button-outline' : 'button-primary'}`} disabled={disabled} aria-pressed={selected.id === preview.id} onClick={() => select(preview)}><Check size={16} aria-hidden="true" />{selected.id === preview.id ? 'Шаблон выбран' : 'Выбрать шаблон'}</ChromeButton></div>
                <Dialog.Close className="icon-button" aria-label="Закрыть предпросмотр"><X size={21} aria-hidden="true" /></Dialog.Close>
              </div>
              <Dialog.Description className="template-dialog-description">{preview.description} {preview.tags.join(' · ')}</Dialog.Description>
              <p className="template-dialog-note">Содержание заменится текстом и изображениями по вашей теме. Оформление и расположение блоков сохранятся.</p>
            </header>
            <div className="template-slide-scroll" role="region" aria-label={`Все слайды шаблона «${preview.name}»`} tabIndex={0}>
              <ol className="template-slide-list">
                {Array.from({ length: preview.preview_count }, (_, index) => index + 1).map(number => <li key={`${preview.id}-${number}`} className="template-preview-slide">
                  <div className="template-slide-caption"><span>Слайд {String(number).padStart(2, '0')}</span><span>{number} / {preview.preview_count}</span></div>
                  <img src={previewUrl(preview, number)} alt={`Слайд ${number} шаблона «${preview.name}»`} width={preview.preview_width || 960} height={preview.preview_height || 540} loading={number > 2 ? 'lazy' : 'eager'} decoding="async" />
                </li>)}
              </ol>
            </div>
          </>}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  </section>;
}
