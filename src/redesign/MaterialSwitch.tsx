import React from 'react';
export function MaterialSwitch({checked,disabled,onChange}:{checked:boolean;disabled?:boolean;onChange:(value:boolean)=>void}){
  return <label className="materials-toggle">
    <span><b>Таблицы, формулы и код</b><small>+10% к стоимости. Таблицы — в нескольких разделах работы. Формулы и код добавляются, только если они уместны для темы. Всё входит в выбранный объём.</small></span>
    <input type="checkbox" role="switch" aria-label="Добавить таблицы, формулы и код" checked={checked} disabled={disabled} onChange={e=>onChange(e.target.checked)}/>
  </label>;
}
