import React from 'react';
export function SpeechSwitch({checked,disabled,price=40,onChange}:{checked:boolean;disabled?:boolean;price?:number;onChange:(value:boolean)=>void}){
  return <label className="materials-toggle">
    <span><b>План рассказа</b><small>+{price} ₽. Отдельный файл Word с готовым текстом выступления по каждому слайду.</small></span>
    <input type="checkbox" role="switch" aria-label="Добавить план рассказа" checked={checked} disabled={disabled} onChange={e=>onChange(e.target.checked)}/>
  </label>;
}
