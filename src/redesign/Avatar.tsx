import React from "react";

export interface AvatarPreset {
  id: string;
  emoji: string;
  label: string;
  hue: number;
}

/**
 * Curated animal set. Each preset carries its own hue so every avatar is a soft
 * two-stop gradient instead of a flat grey placeholder. Nothing user-generated
 * is stored server-side except a small cropped JPEG data URL.
 */
export const AVATAR_PRESETS: AvatarPreset[] = [
  { id: "fox", emoji: "🦊", label: "Лиса", hue: 24 },
  { id: "panda", emoji: "🐼", label: "Панда", hue: 220 },
  { id: "owl", emoji: "🦉", label: "Сова", hue: 268 },
  { id: "koala", emoji: "🐨", label: "Коала", hue: 198 },
  { id: "hedgehog", emoji: "🦔", label: "Ёжик", hue: 36 },
  { id: "turtle", emoji: "🐢", label: "Черепаха", hue: 146 },
  { id: "penguin", emoji: "🐧", label: "Пингвин", hue: 206 },
  { id: "whale", emoji: "🐳", label: "Кит", hue: 190 },
  { id: "butterfly", emoji: "🦋", label: "Бабочка", hue: 286 },
  { id: "octopus", emoji: "🐙", label: "Осьминог", hue: 344 },
  { id: "otter", emoji: "🦦", label: "Выдра", hue: 32 },
  { id: "bee", emoji: "🐝", label: "Пчела", hue: 46 },
  { id: "deer", emoji: "🦌", label: "Олень", hue: 16 },
  { id: "leopard", emoji: "🐆", label: "Леопард", hue: 40 },
  { id: "parrot", emoji: "🦜", label: "Попугай", hue: 128 },
  { id: "frog", emoji: "🐸", label: "Лягушка", hue: 96 },
  { id: "cat", emoji: "🐱", label: "Кот", hue: 20 },
  { id: "wolf", emoji: "🐺", label: "Волк", hue: 210 },
];

const PRESETS = new Map(AVATAR_PRESETS.map((item) => [item.id, item]));

export function avatarPreset(value = ""): AvatarPreset | null {
  const match = /^preset:([a-z]{2,20})$/.exec(value || "");
  return match ? PRESETS.get(match[1]) ?? null : null;
}

export function isPhotoAvatar(value = "") {
  return (value || "").startsWith("data:image/");
}

export function initials(name = "") {
  return name
    .trim()
    .split(/\s+/)
    .map((part) => part[0])
    .slice(0, 2)
    .join("");
}

/** Circle with a gradient emoji preset, a cropped photo, or the name's initials. */
export function Avatar({
  value = "",
  name = "",
  className = "",
  title,
}: {
  value?: string;
  name?: string;
  className?: string;
  title?: string;
}) {
  const preset = avatarPreset(value);
  if (isPhotoAvatar(value)) {
    return (
      <span className={`avatar has-photo ${className}`.trim()} title={title}>
        <img src={value} alt="" aria-hidden="true" />
      </span>
    );
  }
  if (preset) {
    return (
      <span
        className={`avatar has-emoji ${className}`.trim()}
        style={{ ["--avatar-hue" as string]: preset.hue } as React.CSSProperties}
        title={title || preset.label}
      >
        <span aria-hidden="true">{preset.emoji}</span>
      </span>
    );
  }
  return (
    <span className={`avatar ${className}`.trim()} title={title} aria-hidden="true">
      {initials(name)}
    </span>
  );
}

/**
 * Square centre-crop, then JPEG at a quality that keeps the data URL small enough
 * for the profile body limit. 128 px is plenty for a 34 px circle on a retina screen.
 */
export async function croppedAvatar(file: File, size = 128): Promise<string> {
  if (!file.type.startsWith("image/")) throw new Error("Файл не является изображением");
  if (file.size > 8 * 1024 * 1024) throw new Error("Файл больше 8 МБ");
  const bitmap = await new Promise<HTMLImageElement>((resolve, reject) => {
    const image = new Image();
    const url = URL.createObjectURL(file);
    image.onload = () => {
      URL.revokeObjectURL(url);
      resolve(image);
    };
    image.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("Не удалось прочитать изображение"));
    };
    image.src = url;
  });
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const context = canvas.getContext("2d");
  if (!context) throw new Error("Браузер не поддерживает обработку изображений");
  const side = Math.min(bitmap.width, bitmap.height);
  context.drawImage(
    bitmap,
    (bitmap.width - side) / 2,
    (bitmap.height - side) / 2,
    side,
    side,
    0,
    0,
    size,
    size,
  );
  for (const quality of [0.78, 0.66, 0.52]) {
    const url = canvas.toDataURL("image/jpeg", quality);
    if (url.length <= 16000) return url;
  }
  throw new Error("Не удалось уместить фото, попробуйте другое изображение");
}
