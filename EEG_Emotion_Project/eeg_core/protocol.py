def decode(p):
    i = 0
    while i < len(p):
        ext = 0
        while i < len(p) and p[i] == 0x55:
            ext += 1
            i += 1
        if i == len(p):
            raise ValueError
        code = p[i]; i += 1
        n = 1
        if code >= 0x80:
            if i == len(p):
                raise ValueError
            n = p[i]; i += 1
        if i+n > len(p):
            raise ValueError
        v = p[i:i+n]; i += n
        if ext == 0 and code == 0x02 and n == 1:
            if v[0] > 200: raise ValueError
            yield 'quality', v[0]
        elif ext == 0 and code == 0x80:
            if n != 2: raise ValueError
            yield 'raw', int.from_bytes(v, 'big', signed=True)




from collections import Counter

class Parser:
    def __init__(self):
        self.buf = bytearray()
        self.errors = Counter(checksum=0, length=0, rows=0)

    def feed(self, data):
        buf = self.buf
        buf.extend(data)
        while len(buf) >= 4:
            if buf[:2] != b'\xaa\xaa':
                del buf[0]
                continue
            n = buf[2]
            if n > 169:
                self.errors['length'] += 1
                del buf[0]
                continue
            if len(buf) < n + 4:
                return
            p, c = bytes(buf[3:3+n]), buf[3+n]
            if (sum(p) + c) % 256 != 255:
                self.errors['checksum'] += 1
                del buf[0]
                continue
            del buf[:n+4]
            try:
                yield from decode(p)
            except ValueError:
                self.errors['rows'] += 1

