"""测试用的小图：只用标准库现做一张纯色 PNG，不往仓库里放图片文件（公开仓库不放封面）。"""
import struct
import zlib
from pathlib import Path


def make_png(path: Path, rgb: tuple[int, int, int], size: int = 4) -> Path:
    """在 path 写一张 size×size 的纯色 PNG；颜色不同，文件内容就不同。"""
    raw = b''.join(b'\x00' + bytes(rgb) * size for _ in range(size))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))

    header = struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0)            # 宽、高、每通道 8 位、RGB
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
    return path
