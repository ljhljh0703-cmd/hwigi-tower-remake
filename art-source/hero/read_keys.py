"""Read the artwork from flat, native RGBA Aseprite combat keys."""
import struct
import zlib

from PIL import Image


def read_keys(file, names, layer_names, size):
    raw = file.read_bytes()
    length, magic, count, width, height, depth = struct.unpack_from("<I5H", raw)
    if (length, magic, count, width, height, depth) != (len(raw), 0xA5E0, len(names), *size, 32):
        raise ValueError("Expected the original RGBA canvas and one frame per combat key")
    layers, tags, history, result = [], {}, [], {}
    offset = 128
    for index, name in enumerate(names):
        frame_size, frame_magic, old_count = struct.unpack_from("<IHH", raw, offset)
        new_count, = struct.unpack_from("<I", raw, offset + 12)
        if frame_magic != 0xF1FA or frame_size < 16 or offset + frame_size > length:
            raise ValueError("Invalid frame header")
        cursor, frame_end = offset + 16, offset + frame_size
        cels = {}
        for _ in range(new_count or old_count):
            chunk_size, chunk_type = struct.unpack_from("<IH", raw, cursor)
            if chunk_size < 6 or cursor + chunk_size > frame_end:
                raise ValueError("Invalid chunk size")
            data = raw[cursor + 6:cursor + chunk_size]
            cursor += chunk_size
            if chunk_type == 0x2004:
                flags, kind, level, _, _, blend, alpha = struct.unpack_from("<6HB", data)
                if kind or level or blend:
                    raise ValueError("Keep the eight material layers at the root in Normal blending mode")
                name_len, = struct.unpack_from("<H", data, 16)
                layers.append((data[18:18 + name_len].decode(), flags & 1, alpha))
            elif chunk_type == 0x2018:
                tag_count, = struct.unpack_from("<H", data)
                tag_pos = 10
                for _ in range(tag_count):
                    first, last = struct.unpack_from("<HH", data, tag_pos)
                    name_len, = struct.unpack_from("<H", data, tag_pos + 17)
                    tag = data[tag_pos + 19:tag_pos + 19 + name_len].decode()
                    if first == last:
                        tags[first] = tag
                    tag_pos += 19 + name_len
            elif chunk_type == 0x2005:
                layer, x, y, alpha, kind, z_index = struct.unpack_from("<HhhBHh", data)
                if z_index or layer in cels:
                    raise ValueError("Keep one cel per layer with its normal stacking order")
                if kind == 1:
                    linked, = struct.unpack_from("<H", data, 16)
                    image = history[linked][layer][0]
                elif kind in (0, 2):
                    dimensions = struct.unpack_from("<HH", data, 16)
                    pixels = zlib.decompress(data[20:]) if kind == 2 else data[20:]
                    image = Image.frombytes("RGBA", dimensions, pixels)
                else:
                    raise ValueError("Use RGBA pixel cels for combat keys")
                cels[layer] = (image, x, y, alpha)
        if [layer[0] for layer in layers] != layer_names:
            raise ValueError("Keep the eight named material layers in their documented order")
        history.append(cels)
        frame = {}
        for li, (material, visible, opacity) in enumerate(layers):
            canvas = Image.new("RGBA", size)
            if visible and li in cels:
                image, x, y, alpha = cels[li]
                if alpha < 255 or opacity < 255:
                    image = image.copy()
                    image.putalpha(image.getchannel("A").point(lambda a: round(a * alpha * opacity / 65025)))
                canvas.alpha_composite(image, (x, y))
            frame[material] = canvas
        result[name] = frame
        offset = frame_end
    if [tags.get(i) for i in range(count)] != names:
        raise ValueError("Keep one single-frame tag for every named combat key")
    return result
