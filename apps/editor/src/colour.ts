export function hexToRgba(hex: string, alpha = 1): [number, number, number, number] {
  const value = hex.replace('#', '');
  if (!/^[0-9a-fA-F]{6}$/.test(value)) throw new Error('Expected a six-digit hex colour');
  const rgb = [0, 2, 4].map((offset) => Number.parseInt(value.slice(offset, offset + 2), 16) / 255);
  return [rgb[0], rgb[1], rgb[2], alpha];
}

export function rgbaToHex([red, green, blue]: [number, number, number, number]): string {
  return `#${[red, green, blue].map((channel) => Math.round(channel * 255).toString(16).padStart(2, '0')).join('')}`;
}
