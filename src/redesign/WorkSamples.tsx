import { useLayoutEffect, useRef, useState } from "react";

import GlassFolder, { ART_PRESETS } from "../components/ui/glass-folder-cards";
import "./work-samples.css";

const folderArtwork = {
  ...ART_PRESETS.aurora,
  colors: ["#a8a6a3", "#777572", "#434240", "#171717", "#252525", "#575757", "#92918f"],
};

const folders = [
  {
    label: "Курсовые работы",
    countLabel: "3 работы",
    files: [
      { id: "coursework", title: "Искусственный интеллект в банковской сфере" },
      { id: "marketing", title: "Маркетинг в социальных сетях" },
      { id: "aviation", title: "Цифровые технологии в гражданской авиации" },
    ],
  },
  {
    label: "Рефераты",
    countLabel: "2 работы",
    files: [
      { id: "abstract", title: "Цифровая культура современного общества" },
      { id: "ecology", title: "Экология современного города" },
    ],
  },
  {
    label: "Дипломные работы",
    countLabel: "1 работа",
    files: [{ id: "thesis", title: "Развитие электронной коммерции" }],
  },
];

export function WorkSamples() {
  const firstSlot = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(280);

  useLayoutEffect(() => {
    const slot = firstSlot.current;
    if (!slot) return;

    const resize = () => setWidth(Math.min(340, slot.clientWidth));
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(slot);
    return () => observer.disconnect();
  }, []);

  return (
    <section className="work-samples wrap" id="examples" aria-labelledby="examples-heading">
      <div className="samples-heading">
        <h2 id="examples-heading">Примеры оформления.</h2>
      </div>
      <div className="sample-folders">
        {folders.map(({ label, countLabel, files }, index) => (
          <div className="sample-folder-slot" key={label} ref={index === 0 ? firstSlot : undefined}>
            <GlassFolder
              label={label}
              meta={countLabel}
              tone="light"
              art={folderArtwork}
              action="none"
              labelPlacement="bottom-left"
              width={width}
              appearDelay={index * 100}
              files={files.map(({ id, title }) => ({
                name: title,
                meta: "PDF",
                href: `${import.meta.env.BASE_URL}samples/${id}-example.pdf`,
              }))}
            />
          </div>
        ))}
      </div>
    </section>
  );
}
