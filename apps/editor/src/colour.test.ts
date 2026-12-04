import { describe, expect, it } from 'vitest';
import { hexToRgba, rgbaToHex } from './colour';

describe('colour conversions', () => {
  it('round trips an opaque base colour', () => {
    expect(hexToRgba('#ff8040')).toEqual([1, 128 / 255, 64 / 255, 1]);
    expect(rgbaToHex([1, 128 / 255, 64 / 255, 1])).toBe('#ff8040');
  });
});
