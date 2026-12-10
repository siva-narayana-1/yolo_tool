// Light, distinct colors for segmentation masks
export const PRESET_COLORS = [
  '#ff8a8a', // 0: Light Red
  '#8ab8ff', // 1: Light Blue
  '#6ee7b7', // 2: Mint
  '#ffd166', // 3: Light Amber
  '#c4a7ff', // 4: Lavender
  '#ff9ed2', // 5: Light Pink
  '#67e8f9', // 6: Light Cyan
  '#ffb07a', // 7: Peach
  '#bef264', // 8: Light Lime
  '#5eead4', // 9: Light Teal
  '#e0a3ff', // 10: Light Purple
  '#ff9aae', // 11: Light Rose
  '#a5b4fc', // 12: Periwinkle
  '#f5a8ff', // 13: Light Fuchsia
  '#7dd3fc', // 14: Sky Blue
  '#86efac', // 15: Light Green
  '#fde047', // 16: Light Yellow
  '#fda4af', // 17: Blush
  '#cbd5e1', // 18: Light Slate
  '#d9f99d', // 19: Pale Lime
];

function hslToHex(h, s, l) {
  const a = s * Math.min(l, 1 - l);
  const channel = (n) => {
    const k = (n + h / 30) % 12;
    const value = l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1));
    return Math.round(value * 255).toString(16).padStart(2, '0');
  };
  return `#${channel(0)}${channel(8)}${channel(4)}`;
}

/**
 * Automatically assigns a visually distinct, light color for a class index.
 * Uses curated palette for first items, then golden ratio HSL distribution.
 */
export function getColorForIndex(index) {
  if (index >= 0 && index < PRESET_COLORS.length) {
    return PRESET_COLORS[index];
  }
  // Golden ratio hue calculation ensures maximally distributed distinguishable colors
  const goldenRatio = 0.618033988749895;
  const hue = Math.round(((index * goldenRatio) % 1) * 360);
  // Must be 6-digit hex: the canvas appends an alpha suffix for the mask fill.
  return hslToHex(hue, 0.9, 0.75);
}

/**
 * Returns hotkey string for index (1..9, 0, then empty)
 */
export function getHotkeyForIndex(index) {
  if (index >= 0 && index < 9) return String(index + 1);
  if (index === 9) return '0';
  return '';
}

/**
 * Converts raw string list of class names into formatted class objects with auto colors & hotkeys
 */
export function formatClassesFromNames(namesList, existingClasses = []) {
  const existingMap = new Map();
  if (Array.isArray(existingClasses)) {
    existingClasses.forEach(c => {
      if (c && c.name) existingMap.set(c.name.toLowerCase().trim(), c.color);
    });
  }

  return namesList
    .map(name => name.trim())
    .filter(name => name.length > 0)
    .map((name, index) => {
      const lower = name.toLowerCase();
      // Keep existing color if known, otherwise auto-assign
      const color = existingMap.has(lower) ? existingMap.get(lower) : getColorForIndex(index);
      return {
        id: index,
        name: name,
        color: color,
        hotkey: getHotkeyForIndex(index)
      };
    });
}
