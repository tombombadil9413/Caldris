"""Render a campaign portrait from original painted faces and seeded textile colors."""
from base64 import b64encode
from pathlib import Path
import struct
import zlib

SIZE = 160
ART = Path(__file__).parent / "art/portraits"


def render(index, rng):
    pixels = bytearray(zlib.decompress((ART / f"{index:02d}.rgbz").read_bytes()))
    dye = [rng.uniform(.68,1.38) for _ in range(3)]
    # Dye the garment, tapering the mask away from the face. Keep the source lighting.
    for y in range(SIZE//2, SIZE):
        for x in range(SIZE):
            weight = max(0., min(1., (y/SIZE - .96 + .5*abs(2*x/SIZE - 1))*7))
            start = 3*(y*SIZE+x)
            for channel in range(3):
                value = pixels[start+channel] * (1+weight*(dye[channel]-1))
                pixels[start+channel] = min(255,round(value))
    def chunk(tag, data):
        return struct.pack(">I",len(data)) + tag + data + struct.pack(">I",zlib.crc32(tag+data))
    rows = b"".join(b"\0"+pixels[i:i+3*SIZE] for i in range(0,len(pixels),3*SIZE))
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",struct.pack(">2I5B",SIZE,SIZE,8,2,0,0,0))
           + chunk(b"IDAT",zlib.compress(rows,7)) + chunk(b"IEND",b""))
    return b64encode(png).decode("ascii")
