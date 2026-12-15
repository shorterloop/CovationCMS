"""A small PDF writer in pure Python, for the Website health report. No libraries.

    doc = PDF()                      # A4 portrait, points (1/72 inch), origin at the top left
    doc.text(x, y, 'Hello', size=12, bold=True, color=(0.2, 0.2, 0.3))
    y = doc.para(x, y, long_text, width=400, size=10)       # wraps, returns the y under it, adds pages as needed
    doc.rect(x, y, w, h, fill=(0.9, 0.9, 0.95)); doc.line(x1, y1, x2, y2)
    doc.bars(x, y, w, [('SEO', 82), ('Mobile', None)], max_value=100)
    data = doc.output()              # bytes of a valid PDF 1.4 file

Fonts are the PDF's built-in Helvetica and Helvetica-Bold (WinAnsiEncoding): nothing is embedded. Text is measured
with Helvetica's real character widths, so wrapping is exact for Latin text. Characters outside Windows-1252 print as "?".
"""
import zlib

A4 = (595.28, 841.89)

# Advance widths (1/1000 em) of Helvetica and Helvetica-Bold for character codes 32..126 (Adobe AFM files).
_HELV = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556,
         556, 556, 278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
         667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278, 556,
         556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
_HELV_B = [278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556,
           556, 556, 333, 333, 584, 584, 584, 611, 975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
           667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556, 333, 556, 611, 556, 611, 556, 333, 611,
           611, 278, 278, 556, 278, 889, 611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584]


def _enc(text):
    """Text as Windows-1252 bytes (what WinAnsiEncoding reads)."""
    text = str(text).replace('\u2011', '-').replace('\u00a0', ' ')
    return text.encode('cp1252', errors='replace')


def width(text, size, bold=False):
    table = _HELV_B if bold else _HELV
    total = 0
    for b in _enc(text):
        total += table[b - 32] if 32 <= b <= 126 else 556
    return total * size / 1000


def _esc(b):
    return b.replace(b'\\', b'\\\\').replace(b'(', b'\\(').replace(b')', b'\\)').replace(b'\r', b'').replace(b'\n', b' ')


def wrap(text, size, max_width, bold=False):
    """Lines of text that each fit max_width; words longer than a line are cut."""
    out = []
    for para in str(text).split('\n'):
        line = ''
        for word in para.split(' '):
            cand = (line + ' ' + word) if line else word
            if width(cand, size, bold) <= max_width:
                line = cand
                continue
            if line:
                out.append(line)
            while width(word, size, bold) > max_width and len(word) > 1:      # a very long address
                cut = len(word)
                while cut > 1 and width(word[:cut], size, bold) > max_width:
                    cut -= 1
                out.append(word[:cut])
                word = word[cut:]
            line = word
        out.append(line)
    return out


class PDF:
    def __init__(self, size=A4, margin=48, footer='', title='Website health report'):
        self.title = title
        self.w, self.h = size
        self.margin = margin
        self.footer = footer
        self.pages = []
        self.new_page()

    # ---- pages
    def new_page(self):
        self.ops = []
        self.pages.append(self.ops)
        return self.margin

    def ensure(self, y, need):
        """y if need more points fit on this page, else the top of a new page."""
        if y + need > self.h - self.margin - 18:
            return self.new_page()
        return y

    # ---- drawing (y grows downward, like a screen)
    def _y(self, y):
        return self.h - y

    @staticmethod
    def _rgb(c):
        return ' '.join(f'{max(0.0, min(1.0, v)):.3f}' for v in c)

    def text(self, x, y, s, size=10, bold=False, color=(0.16, 0.18, 0.23)):
        """One line of text; y is the baseline."""
        font = '/F2' if bold else '/F1'
        self.ops.append(b'BT ' + f'{self._rgb(color)} rg {font} {size:.2f} Tf {x:.2f} {self._y(y):.2f} Td '.encode()
                        + b'(' + _esc(_enc(s)) + b') Tj ET')

    def text_right(self, right, y, s, size=10, bold=False, color=(0.16, 0.18, 0.23)):
        self.text(right - width(s, size, bold), y, s, size, bold, color)

    def para(self, x, y, s, width_=None, size=10, bold=False, color=(0.16, 0.18, 0.23), leading=1.35):
        """Wrapped text from y (the top of the first line). Returns the y under the last line; adds pages as needed."""
        width_ = width_ or (self.w - self.margin - x)
        step = size * leading
        for line in wrap(s, size, width_, bold):
            y = self.ensure(y, step)
            self.text(x, y + size, line, size, bold, color)
            y += step
        return y

    def rect(self, x, y, w, h, fill=None, stroke=None, line_width=0.6):
        cmd = f'{x:.2f} {self._y(y + h):.2f} {w:.2f} {h:.2f} re'
        if fill is not None and stroke is not None:
            self.ops.append(f'{self._rgb(fill)} rg {self._rgb(stroke)} RG {line_width:.2f} w {cmd} B'.encode())
        elif fill is not None:
            self.ops.append(f'{self._rgb(fill)} rg {cmd} f'.encode())
        else:
            self.ops.append(f'{self._rgb(stroke or (0, 0, 0))} RG {line_width:.2f} w {cmd} S'.encode())

    def line(self, x1, y1, x2, y2, color=(0.85, 0.85, 0.9), line_width=0.6):
        self.ops.append(f'{self._rgb(color)} RG {line_width:.2f} w {x1:.2f} {self._y(y1):.2f} m {x2:.2f} {self._y(y2):.2f} l S'.encode())

    def bars(self, x, y, w, rows, max_value=100, bar_h=12, gap=10, label_w=120, color=(0.29, 0.32, 0.47),
             track=(0.93, 0.93, 0.96), empty_label='Not measured'):
        """A horizontal bar chart: rows of (label, value or None). Returns the y under it."""
        for label, value in rows:
            y = self.ensure(y, bar_h + gap)
            self.text(x, y + bar_h - 2, label, 9.5)
            bx, bw = x + label_w, w - label_w - 44
            self.rect(bx, y, bw, bar_h, fill=track)
            if value is None:
                self.text(bx + 6, y + bar_h - 3, empty_label, 8.5, color=(0.45, 0.47, 0.55))
            else:
                v = max(0, min(max_value, value))
                if v:
                    self.rect(bx, y, bw * v / max_value, bar_h, fill=color)
                self.text_right(x + w, y + bar_h - 2, f'{value}', 9.5, bold=True)
            y += bar_h + gap
        return y

    # ---- file
    def output(self):
        objs = []                                  # index 0 is object 1

        def add(body):
            objs.append(body)
            return len(objs)

        f1 = add(b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>')
        f2 = add(b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>')
        pages_id = add(None)                       # filled in once the pages are known
        kids = []
        total = len(self.pages)
        for n, ops in enumerate(self.pages, 1):
            if self.footer:
                ops = ops + [b'BT 0.545 0.557 0.612 rg /F1 8 Tf ' + f'{self.margin:.2f} 24 Td '.encode() + b'(' + _esc(_enc(self.footer)) + b') Tj ET']
            label = f'Page {n} of {total}'
            ops = ops + [b'BT 0.545 0.557 0.612 rg /F1 8 Tf ' + f'{self.w - self.margin - width(label, 8):.2f} 24 Td '.encode() + b'(' + _esc(_enc(label)) + b') Tj ET']
            raw = b'\n'.join(ops)
            data = zlib.compress(raw)
            content = add(b'<< /Length ' + str(len(data)).encode() + b' /Filter /FlateDecode >>\nstream\n' + data + b'\nendstream')
            page = add(f'<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {self.w:.2f} {self.h:.2f}] '
                       f'/Resources << /Font << /F1 {f1} 0 R /F2 {f2} 0 R >> >> /Contents {content} 0 R >>'.encode())
            kids.append(page)
        objs[pages_id - 1] = f'<< /Type /Pages /Kids [{" ".join(f"{k} 0 R" for k in kids)}] /Count {len(kids)} >>'.encode()
        catalog = add(f'<< /Type /Catalog /Pages {pages_id} 0 R >>'.encode())
        info = add(b'<< /Producer (Covation Labs CMS) /Title (' + _esc(_enc(self.title)) + b') >>')
        out = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
        offsets = []
        for i, body in enumerate(objs, 1):
            offsets.append(len(out))
            out += f'{i} 0 obj\n'.encode() + body + b'\nendobj\n'
        xref = len(out)
        out += f'xref\n0 {len(objs) + 1}\n0000000000 65535 f \n'.encode()
        for off in offsets:
            out += f'{off:010d} 00000 n \n'.encode()
        out += f'trailer\n<< /Size {len(objs) + 1} /Root {catalog} 0 R /Info {info} 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode()
        return bytes(out)
