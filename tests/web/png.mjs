/* 截图比对用的 PNG 小工具（工单-001）：读、写、两张图比一比，只用 Node 自带的 zlib。
   只认 Chrome 截图那种 PNG：8 位、RGB 或 RGBA、不隔行。 */
import { deflateSync, inflateSync } from 'node:zlib';

const SIGNATURE = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);

/** PNG → { width, height, data }，data 是一个个 RGBA 像素。 */
export function decode(buffer) {
  if (!buffer.subarray(0, 8).equals(SIGNATURE)) throw new Error('不是 PNG');
  let width, height, channels;
  const idat = [];
  for (let at = 8; at < buffer.length;) {
    const length = buffer.readUInt32BE(at), type = buffer.toString('latin1', at + 4, at + 8), body = buffer.subarray(at + 8, at + 8 + length);
    if (type === 'IHDR') {
      width = body.readUInt32BE(0);
      height = body.readUInt32BE(4);
      const [depth, colorType, , , interlace] = body.subarray(8, 13);
      channels = { 2: 3, 6: 4 }[colorType];
      if (depth !== 8 || !channels || interlace) throw new Error(`不认识的 PNG：位深 ${depth}，颜色类型 ${colorType}，隔行 ${interlace}`);
    }
    if (type === 'IDAT') idat.push(body);
    at += 12 + length;
  }
  const raw = inflateSync(Buffer.concat(idat)), stride = width * channels, rows = Buffer.alloc(stride * height);
  for (let y = 0; y < height; y++) {
    const filter = raw[y * (stride + 1)], line = raw.subarray(y * (stride + 1) + 1, (y + 1) * (stride + 1));
    for (let x = 0; x < stride; x++) {
      const left = x >= channels ? rows[y * stride + x - channels] : 0, up = y ? rows[(y - 1) * stride + x] : 0;
      const upLeft = y && x >= channels ? rows[(y - 1) * stride + x - channels] : 0;
      rows[y * stride + x] = (line[x] + [0, left, up, (left + up) >> 1, paeth(left, up, upLeft)][filter]) & 255;
    }
  }
  if (channels === 4) return { width, height, data: rows };
  const data = Buffer.alloc(width * height * 4, 255);
  for (let i = 0; i < width * height; i++) rows.copy(data, i * 4, i * 3, i * 3 + 3);
  return { width, height, data };
}

function paeth(a, b, c) {
  const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c);
  return pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
}

/** { width, height, data（RGBA） } → PNG。 */
export function encode({ width, height, data }) {
  const raw = Buffer.alloc((width * 4 + 1) * height);
  for (let y = 0; y < height; y++) data.copy(raw, y * (width * 4 + 1) + 1, y * width * 4, (y + 1) * width * 4);
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header.set([8, 6, 0, 0, 0], 8);
  return Buffer.concat([SIGNATURE, chunk('IHDR', header), chunk('IDAT', deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]);
}

function chunk(type, body) {
  const head = Buffer.alloc(8);
  head.writeUInt32BE(body.length, 0);
  head.write(type, 4, 'latin1');
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(Buffer.concat([head.subarray(4), body])), 0);
  return Buffer.concat([head, body, crc]);
}

const CRC_TABLE = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
function crc32(bytes) {
  let c = 0xffffffff;
  for (const b of bytes) c = CRC_TABLE[(c ^ b) & 255] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

/** 一个像素的某个颜色通道差多少才算「变了」：字体边缘的细微差别吸收掉，改一个颜色就拦得住。 */
export const CHANNEL_TOLERANCE = 48;

/** 比两张图：changed 是变了的像素数；diff 是一张差异图（原图淡成灰色，变了的地方涂红）。尺寸不同时 changed 为 Infinity、没有 diff。 */
export function compare(expected, actual) {
  if (expected.width !== actual.width || expected.height !== actual.height) return { changed: Infinity, diff: null };
  const data = Buffer.alloc(actual.data.length);
  let changed = 0;
  for (let i = 0; i < data.length; i += 4) {
    const moved = [0, 1, 2, 3].some((c) => Math.abs(expected.data[i + c] - actual.data[i + c]) > CHANNEL_TOLERANCE);
    if (moved) changed++;
    const grey = 200 + ((actual.data[i] + actual.data[i + 1] + actual.data[i + 2]) / 3 / 255) * 55;
    data.set(moved ? [230, 30, 30, 255] : [grey, grey, grey, 255], i);
  }
  return { changed, diff: { width: actual.width, height: actual.height, data } };
}
