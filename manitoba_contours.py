"""Render the Manitoba public vector contour tiles as transparent XYZ images."""
import gzip
from PIL import Image, ImageDraw, ImageFont

def varint(data, pos):
    value = 0
    for shift in range(0, 70, 7):
        n = data[pos]
        pos += 1
        value |= (n & 127) << shift
        if n < 128:
            return value, pos
    raise ValueError("Invalid protobuf varint")

def fields(data):
    pos = 0
    while pos < len(data):
        key, pos = varint(data, pos)
        wire = key & 7
        if wire == 0:
            v, pos = varint(data, pos)
        elif wire == 2:
            n, pos = varint(data, pos)
            v = data[pos:pos+n]
            if len(v) != n:
                raise ValueError("Truncated protobuf")
            pos += n
        elif wire in (1, 5):
            n = 8 if wire == 1 else 4
            v = data[pos:pos+n]
            pos += n
        else:
            raise ValueError("Unsupported protobuf wire type")
        yield key >> 3, v

def packed(data):
    pos = 0
    while pos < len(data):
        v, pos = varint(data, pos)
        yield v

def paths(data):
    values = iter(packed(data))
    x = y = 0
    line = []
    for command in values:
        kind, count = command & 7, command >> 3
        if kind not in (1, 2, 7) or not count:
            raise ValueError("Invalid vector tile geometry")
        for _ in range(count):
            if kind == 7:
                if line:
                    line.append(line[0])
                continue
            dx, dy = next(values), next(values)
            x += (dx >> 1) ^ -(dx & 1)
            y += (dy >> 1) ^ -(dy & 1)
            if kind == 1 and line:
                yield line
                line = []
            line.append((x, y))
    if line:
        yield line

def decode(data):
    if data[:2] == b'\x1f\x8b':
        data = gzip.decompress(data)
    for key, layer in fields(data):
        if key != 3:
            continue
        items = list(fields(layer))
        name = next(v.decode() for k,v in items if k == 1)
        if name not in ("Contours_Joins", "Contours_Joins/label"):
            continue
        extent = next((v for k,v in items if k == 5), 4096)
        keys = [v.decode() for k,v in items if k == 3]
        vals = []
        for k,v in items:
            if k == 4:
                value = list(fields(v))
                vals.append(next((x.decode() for t,x in value if t == 1), ""))
        for k,v in items:
            if k != 2:
                continue
            f = dict(fields(v))
            if 4 not in f:
                continue
            tags = list(packed(f.get(2,b"")))
            attrs = {keys[a]:vals[b] for a,b in zip(tags[::2],tags[1::2])}
            yield name, extent, f.get(3), attrs, list(paths(f[4]))

def render(data, size=256):
    image = Image.new("RGBA", (size,size))
    d = ImageDraw.Draw(image)
    labels = []
    for name, extent, kind, attrs, lines in decode(data):
        for line in lines:
            points = [(x*size/extent,y*size/extent) for x,y in line]
            if name == "Contours_Joins" and kind == 2 and len(points)>1:
                d.line(points, fill="#CD8966", width=2)
            elif name == "Contours_Joins/label" and kind == 1 and attrs.get("_name"):
                labels.extend((p,attrs["_name"]) for p in points if 0<=p[0]<size and 0<=p[1]<size)
    font = ImageFont.load_default()
    for p, label in labels:
        d.text(p,label,anchor="mm",font=font,fill="black",stroke_width=1,stroke_fill="white")
    return image
