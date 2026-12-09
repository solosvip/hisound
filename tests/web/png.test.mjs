/* 截图比对的 PNG 小工具（tests/web/png.mjs）：读得对、写得出、比得准。 */
import assert from 'node:assert/strict';
import { describe, test } from 'node:test';
import { deflateSync } from 'node:zlib';
import { CHANNEL_TOLERANCE, compare, decode, encode } from './png.mjs';

/** 一张 w×h 的图，每个像素的颜色由 (x, y) 算出来，各处都不一样。 */
function picture(w, h) {
  const data = Buffer.alloc(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) data.set([x * 40 % 256, y * 70 % 256, (x * y * 13) % 256, 255], (y * w + x) * 4);
  return { width: w, height: h, data };
}

/** 照 PNG 的规矩，每一行用 filters 里轮到的那种过滤方式写成 RGB（不带透明）的 PNG：Chrome 截图会混着用这五种。 */
function rgbPng({ width, height, data }, filters) {
  const stride = width * 3, rows = Buffer.alloc(stride * height), raw = Buffer.alloc((stride + 1) * height);
  for (let i = 0; i < width * height; i++) data.copy(rows, i * 3, i * 4, i * 4 + 3);
  const at = (x, y) => (x >= 0 && y >= 0 ? rows[y * stride + x] : 0);
  const paeth = (a, b, c) => {
    const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c);
    return pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
  };
  for (let y = 0; y < height; y++) {
    const f = filters[y % filters.length];
    raw[y * (stride + 1)] = f;
    for (let x = 0; x < stride; x++) {
      const left = at(x - 3, y), up = at(x, y - 1), upLeft = at(x - 3, y - 1);
      raw[y * (stride + 1) + 1 + x] = (rows[y * stride + x] - [0, left, up, (left + up) >> 1, paeth(left, up, upLeft)][f]) & 255;
    }
  }
  const png = encode({ width, height, data });                    // 借它的文件头和结尾，换掉中间的图像数据和颜色类型
  const idatAt = png.indexOf('IDAT') - 4, ihdr = png.subarray(0, idatAt);
  ihdr[8 + 8 + 9] = 2;                                             // 颜色类型 2：RGB（CRC 不对没关系，decode 不查）
  const body = deflateSync(raw), head = Buffer.alloc(8);
  head.writeUInt32BE(body.length, 0);
  head.write('IDAT', 4, 'latin1');
  return Buffer.concat([ihdr, head, body, Buffer.alloc(4), png.subarray(png.length - 12)]);
}

describe('PNG：读和写', () => {
  test('写出去再读回来，一个像素都不差', () => {
    const img = picture(7, 5);
    assert.deepEqual(decode(encode(img)), img);
  });

  test('读得懂 Chrome 截图用的五种行过滤方式（RGB 的图读成不透明的 RGBA）', () => {
    const img = picture(9, 10);
    assert.deepEqual(decode(rgbPng(img, [0, 1, 2, 3, 4])), img);
  });

  test('不是 PNG 的东西说清楚', () => {
    assert.throws(() => decode(Buffer.from('hello')), /不是 PNG/);
  });
});

describe('PNG：两张图比一比', () => {
  test('一样的图没有变化', () => {
    assert.equal(compare(picture(6, 6), picture(6, 6)).changed, 0);
  });

  test('改了一块颜色就数得出来，差异图上那块是红的', () => {
    const before = picture(6, 6), after = picture(6, 6);
    for (const i of [0, 1, 7]) after.data.set([255 - after.data[i * 4], 0, 0, 255], i * 4);
    const { changed, diff } = compare(before, after);
    assert.equal(changed, 3);
    assert.deepEqual([...diff.data.subarray(28, 32)], [230, 30, 30, 255]);
    assert.notDeepEqual([...diff.data.subarray(8, 12)], [230, 30, 30, 255], '没变的地方不涂红');
  });

  test('字体边缘那种细微差别（不超过容差）不算变', () => {
    const before = picture(4, 4), after = picture(4, 4);
    after.data[0] = Math.min(255, after.data[0] + CHANNEL_TOLERANCE);
    assert.equal(compare(before, after).changed, 0);
  });

  test('尺寸不一样直接算全变了', () => {
    assert.equal(compare(picture(4, 4), picture(4, 5)).changed, Infinity);
  });
});
