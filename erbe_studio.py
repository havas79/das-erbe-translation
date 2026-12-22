#!/usr/bin/env python3
"""
Das Erbe Studio - translator and asset viewer/editor for "Das Erbe" (1992, DOS).

Translator
    Lists every translatable string of the original ERBE.EXE in two columns, the
    German original on the left and the translation on the right; the selected
    string opens below in two text boxes side by side: the German original
    (read-only, selectable, copyable) and the translation (editable).  Checks each translation against the game's limits (characters the
    game font has, line widths in pixels measured with the game's own font, length
    of strings that must be translated in place) and builds a translated
    ERBE.EXE / ERBE.GAM.  Translations are kept in a `translations.py` table
    (German -> English), the format also used by the Python engine.

Assets
    Shows the GRAFIK/*.LBM images with their palette, exports them as indexed PNG
    and imports edited PNGs back into LBM files (pixels mapped onto the image's
    own 256-colour palette; all other IFF chunks are kept).

Standard library only (tkinter).  Usage:  python3 erbe_studio.py [GAME_FOLDER]
"""
import ast, json, os, re, shutil, struct, sys, zlib
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

HERE = os.path.dirname(os.path.abspath(__file__))
# The only file the Studio writes for itself, kept next to erbe_studio.py; nothing goes
# to the home folder or elsewhere (earlier versions used ~/.erbe_studio.json: moved here).
SETTINGS = os.path.join(HERE, 'erbe_studio_settings.json')
OLD_SETTINGS = os.path.join(os.path.expanduser('~'), '.erbe_studio.json')
sys.dont_write_bytecode = True

# ================================================================== colours (dark)
BG, PANEL, FIELD, FIELD_RO = '#1e1f22', '#2b2d31', '#313338', '#26282c'
FG, DIM, ACCENT, SELECT = '#dcdde1', '#8e9297', '#5865f2', '#404b8c'
OK, WARN, ERR = '#57a773', '#e0a33a', '#e05555'


# ================================================================== IFF PBM (LBM)
def lbm_read(path):
    """-> dict(w, h, pixels: bytes w*h, palette: 768 bytes 0..255, chunks)."""
    d = open(path, 'rb').read()
    if d[:4] != b'FORM' or d[8:12] != b'PBM ':
        raise ValueError('not an IFF PBM file')
    chunks, i = [], 12
    while i + 8 <= len(d):
        t, n = d[i:i + 4], int.from_bytes(d[i + 4:i + 8], 'big')
        chunks.append((t, d[i + 8:i + 8 + n]))
        i += 8 + n + (n & 1)
    ch = dict(chunks)
    b = ch[b'BMHD']
    w, h, comp = int.from_bytes(b[0:2], 'big'), int.from_bytes(b[2:4], 'big'), b[10]
    rowlen = w + (w & 1)
    body, out, p = ch[b'BODY'], bytearray(), 0
    if comp == 1:
        while len(out) < rowlen * h and p < len(body):
            c = body[p]; p += 1
            if c < 128:
                out += body[p:p + c + 1]; p += c + 1
            elif c > 128:
                out += bytes([body[p]]) * (257 - c); p += 1
    else:
        out = bytearray(body)
    out = out[:rowlen * h].ljust(rowlen * h, b'\0')
    pix = b''.join(out[y * rowlen:y * rowlen + w] for y in range(h))
    pal = ch.get(b'CMAP', bytes(768))[:768].ljust(768, b'\0')
    return dict(w=w, h=h, pixels=bytes(pix), palette=bytes(pal), chunks=chunks)


def _byterun1(row):
    out, i, n = bytearray(), 0, len(row)
    while i < n:
        j = i
        while j + 1 < n and row[j + 1] == row[i] and j - i < 127:
            j += 1
        if j - i >= 2:
            out += bytes([257 - (j - i + 1), row[i]]); i = j + 1
        else:
            k, lit = i, bytearray()
            while k < n and len(lit) < 128:
                if k + 2 < n and row[k] == row[k + 1] == row[k + 2]:
                    break
                lit.append(row[k]); k += 1
            out += bytes([len(lit) - 1]) + lit; i = k
    return out


def lbm_write(path, img, pixels, palette=None):
    """Write `pixels` into a copy of the decoded image `img` (keeps every chunk)."""
    w, h = img['w'], img['h']
    body = bytearray()
    for y in range(h):
        row = pixels[y * w:(y + 1) * w] + (b'\0' if w & 1 else b'')
        body += _byterun1(row)
    out = bytearray()
    for t, data in img['chunks']:
        if t == b'BODY':
            data = bytes(body)
        elif t == b'BMHD':
            data = data[:10] + b'\x01' + data[11:]
        elif t == b'CMAP' and palette is not None:
            data = bytes(palette[:768])
        out += t + len(data).to_bytes(4, 'big') + data + (b'\0' if len(data) & 1 else b'')
    tmp = path + '.tmp'
    try:
        with open(tmp, 'wb') as f:
            f.write(b'FORM' + (len(out) + 4).to_bytes(4, 'big') + b'PBM ' + out)
        if lbm_read(tmp)['pixels'] != bytes(pixels):           # verify before replacing
            raise ValueError('the written image does not decode back to the same pixels')
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):                                 # never leave the temporary file
            os.remove(tmp)


# ================================================================== PNG (stdlib)
def png_write(path, w, h, pixels, palette):
    """8-bit indexed PNG with the full 256-colour palette."""
    def chunk(t, data):
        return struct.pack('>I', len(data)) + t + data + struct.pack('>I', zlib.crc32(t + data) & 0xFFFFFFFF)
    raw = b''.join(b'\0' + pixels[y * w:(y + 1) * w] for y in range(h))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 3, 0, 0, 0))
                + chunk(b'PLTE', bytes(palette[:768])) + chunk(b'IDAT', zlib.compress(raw, 9))
                + chunk(b'IEND', b''))


def png_read(path):
    """-> (w, h, kind, data, palette).  kind 'index': data = one palette index per
    pixel; kind 'rgb': data = 3 bytes per pixel.  Supports greyscale, RGB, indexed
    (1/2/4/8 bit), grey+alpha and RGBA at 8 bits, not interlaced."""
    d = open(path, 'rb').read()
    if d[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('not a PNG file')
    i, idat, plte, ihdr = 8, bytearray(), None, None
    while i < len(d):
        n = struct.unpack('>I', d[i:i + 4])[0]; t = d[i + 4:i + 8]; data = d[i + 8:i + 8 + n]
        if t == b'IHDR':
            ihdr = struct.unpack('>IIBBBBB', data)
        elif t == b'PLTE':
            plte = data
        elif t == b'IDAT':
            idat += data
        elif t == b'IEND':
            break
        i += 12 + n
    w, h, depth, ctype, _, _, interlace = ihdr
    if interlace:
        raise ValueError('interlaced PNGs are not supported - save it without interlacing')
    chans = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    if depth != 8 and not (ctype == 3 and depth in (1, 2, 4)):
        raise ValueError('only 8-bit PNGs are supported (this one has %d bits per channel)' % depth)
    bpp = max(1, chans * depth // 8)
    stride = (w * chans * depth + 7) // 8
    raw, out, prev, p = zlib.decompress(bytes(idat)), bytearray(), bytearray(stride), 0
    for _ in range(h):
        ft = raw[p]; line = bytearray(raw[p + 1:p + 1 + stride]); p += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if ft == 1:
                line[x] = (line[x] + a) & 255
            elif ft == 2:
                line[x] = (line[x] + b) & 255
            elif ft == 3:
                line[x] = (line[x] + ((a + b) >> 1)) & 255
            elif ft == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out += line; prev = line
    if ctype == 3:
        if depth < 8:
            per = 8 // depth; mask = (1 << depth) - 1; idx = bytearray()
            for y in range(h):
                row = out[y * stride:(y + 1) * stride]
                for x in range(w):
                    idx.append((row[x // per] >> (8 - depth * (x % per + 1))) & mask)
            out = idx
        return w, h, 'index', bytes(out), plte
    rgb = bytearray()
    if ctype == 0:
        for v in out: rgb += bytes((v, v, v))
    elif ctype == 4:
        for k in range(0, len(out), 2): rgb += bytes((out[k],) * 3)
    elif ctype == 2:
        rgb = out
    else:
        for k in range(0, len(out), 4): rgb += out[k:k + 3]
    return w, h, 'rgb', bytes(rgb), None


def map_to_palette(w, h, kind, data, png_pal, palette):
    """PNG pixels -> indices of `palette`.  Returns (pixels, exact, approximated)."""
    pal = [tuple(palette[i * 3:i * 3 + 3]) for i in range(256)]
    exact_of = {}
    for i, c in enumerate(pal):
        exact_of.setdefault(c, i)
    if kind == 'index':
        cols = [tuple(png_pal[i * 3:i * 3 + 3]) if png_pal and i * 3 + 2 < len(png_pal) else (0, 0, 0)
                for i in range(256)]
        if png_pal and [tuple(png_pal[i * 3:i * 3 + 3]) for i in range(len(png_pal) // 3)] == pal[:len(png_pal) // 3]:
            return bytes(data), w * h, 0                     # same palette: indices as they are
        colours = [cols[v] for v in data]
    else:
        colours = [tuple(data[k:k + 3]) for k in range(0, len(data), 3)]
    cache, out, approx = {}, bytearray(), 0
    for c in colours:
        v = cache.get(c)
        if v is None:
            v = exact_of.get(c)
            if v is None:
                v = min(range(256), key=lambda i: (pal[i][0] - c[0]) ** 2 * 3 + (pal[i][1] - c[1]) ** 2 * 4
                        + (pal[i][2] - c[2]) ** 2 * 2)
                cache[c] = (v, False)
            else:
                cache[c] = (v, True)
            v = cache[c]
        out.append(v[0])
        approx += 0 if v[1] else 1
    return bytes(out), w * h - approx, approx


# ================================================================== the game's text
CREDITS = (0x564C, 0x5691, 0x56F8, 0x574F, 0x57AB)              # title pages, x=80
BTX = (0x4E87, 0x4E9F, 0x4EB9, 0x4ED1, 0x4EEC, 0x4EFC, 0x4F12, 0x4F26, 0x4F42, 0x4F57,
       0x4F65, 0x4F79, 0x4F8B, 0x4F9E, 0x4FAE, 0x4FC5, 0x4FDC, 0x4FF5)
PROMPT_YESNO = 0x5554
BSS_END = 0x7150               # where the translated strings go (after BSS)
FONT_OK = set(range(0x20, 0x7F)) | {0x81, 0x84, 0x8E, 0x94, 0x99, 0x9A}


# ================================================================== bug fixes
# Fixes for bugs of the original program, applied at build time when ticked.  Every
# change checks the original bytes first, so a different EXE version is refused rather
# than damaged.  Code offsets are CS-relative (file offset = header + offset), data
# offsets DS-relative; data changes inside the saved state (DS:089C-20AD) are made in
# ERBE.GAM too.
SAVE_LEN, SAVE_LEN_FIXED = 0x1812, 0x1FA4     # 089C-20AD, or through DS:283F (attic fix)
FIXES = [
    dict(id='new_game', default=True, title='NEW after an ending',
         text='After any ending (won, Lolita, game over), NEW in the start menu fills the screen with '
              'garbage and hangs: NEW loads ERBE.DAT, which the program means to write at start-up but '
              'asks for length 0, so it is never written and nothing resets and the game enters a room that does not exist. '
              'Fix: ERBE.DAT is written with the starting state, so NEW starts a fresh game.',
         saves='ERBE.DAT is written (and rewritten) at every start.'),
    dict(id='attic_door', default=True, title='Attic door after loading',
         text='A game saved in the attic after turning the radiator off can never leave the attic once '
              'loaded: the door\'s "go to" routine is switched off at run time in a table the save does '
              'not include. Fix: saves also include that table (8,100 bytes instead of 6,162).',
         saves='New saves are longer. The original program still loads them; saves made before this '
               'fix keep the bug.'),
    dict(id='launderette', default=True, title='Launderette after loading',
         text='Loading a game saved in the launderette shows garbled graphics in wrong colours: the room '
              'has no pictures of its own and relies on the street\'s still being in memory. Fix: the '
              'launderette names the street\'s picture files, so they are loaded on entering it.',
         saves='Applies to games started or saved with the fixed build; walking in takes a moment longer.'),
    dict(id='certificate_man', default=True, title='The certificate man before he appears',
         text='The empty spot where the man with the environmental certificate will stand can be clicked '
              'from the start ("Examine" talks about a man who is not there). Fix: he starts out hidden '
              '(state 5) until the letter is posted, as the game\'s own rules for hidden objects intend.',
         saves='Applies to new games.'),
]
NOT_FIXABLE = ('Not offered (they would need new program code): the brochure reappearing in the launderette '
               'window, Inge\'s open door shown closed from inside the launderette, and a few pixels of the '
               'hero\'s shoe flickering at the left edge for one frame as he walks to the launderette door. The design quirks (flight booking, railway menu, Write verb, '
               '"fly to Frankfurt?") are left as they are. The Python engine fixes the visual ones too.')


def _check(buf, at, old, what):
    if bytes(buf[at:at + len(old)]) != old:
        raise ValueError('%s: unexpected bytes at file offset %X (not the 1992 ERBE.EXE?)' % (what, at))


def apply_fixes(D, GAM, hdr, dsf, chosen):
    """Patch the EXE image `D` (and ERBE.GAM `GAM`, if given) for the fix ids in `chosen`."""
    def code(off, old, new, what):
        _check(D, hdr + off, old, what); D[hdr + off:hdr + off + len(new)] = new

    def data(off, old, new, what):
        _check(D, dsf + off, old, what); D[dsf + off:dsf + off + len(new)] = new
        if GAM is not None and 0x89C <= off < 0x89C + len(GAM):
            g = off - 0x89C
            if bytes(GAM[g:g + len(old)]) == old:
                GAM[g:g + len(new)] = new
    w = lambda v: struct.pack('<H', v)
    length = SAVE_LEN_FIXED if 'attic_door' in chosen else SAVE_LEN
    if 'attic_door' in chosen:     # start-menu LOAD / NEW and the save panel: mov dx,1812h -> 1FA4h
        for off in (0x2438, 0x244A, 0x25C8):
            code(off, b'\xba' + w(SAVE_LEN), b'\xba' + w(SAVE_LEN_FIXED), 'attic fix')
    if 'new_game' in chosen:       # main: xor ax,ax / xor dx,dx / push ax / push dx  (length 0)
        code(0x55B9, bytes.fromhex('33c033d25052'),   # -> mov ax,len / cwd / push dx / push ax
             b'\xb8' + w(length) + bytes.fromhex('995250'), 'NEW fix')
    if 'launderette' in chosen:    # room 15 background / overlay file pointers = room 12's
        street = struct.unpack_from('<HH', D, dsf + 0x1F9A + 12 * 14)
        data(0x1F9A + 15 * 14, w(0) + w(0), w(street[0]) + w(street[1]), 'launderette fix')
    if 'certificate_man' in chosen:   # object 0x56 state 3 -> 5 (hidden, not clickable)
        data(0x89C + 0x56 * 6 + 2, w(3), w(5), 'certificate man fix')
    return [f['title'] for f in FIXES if f['id'] in chosen]


class Entry:
    def __init__(self, off, raw):
        self.off, self.raw = off, raw
        self.de = raw.decode('cp437')
        self.en = ''
        self.inplace = False   # no pointer to it: translated in place, max len(raw) bytes
        self.kind = ('verb' if off < 0x561 else 'object' if off < 0x830
                     else 'credits' if off in CREDITS else 'btx' if off in BTX else 'message')
        self.problems = []     # (level, text)


class GameText:
    def __init__(self, exe_path):
        D = open(exe_path, 'rb').read()
        if D[:2] != b'MZ':
            raise ValueError('not a DOS program')
        self.exe = D
        self.hdr = struct.unpack_from('<H', D, 8)[0] * 16
        self.dsf = self.hdr + 0x677 * 16
        self.english_build = len(D) - self.dsf > 0x5A40
        d = D[self.dsf:self.dsf + 0x5A40]
        self.d = d
        self.entries = []
        for m in re.finditer(rb'[\x20-\x7e\x80-\xa8\x0a\x0d]{2,}\x00', d):
            o, s = m.start(), m.group()[:-1]
            if not ((0x4B9 <= o < 0x830) or (0x2B38 <= o < 0x57B5)):
                continue
            t = s.decode('cp437')
            if t.strip() in (':', 'HG#') or t.isdigit():
                continue                                     # data, not text
            self.entries.append(Entry(o, s))
        self.by_off = {e.off: e for e in self.entries}
        self._find_refs()

    def ds_word(self, off):
        return struct.unpack_from('<H', self.exe, self.dsf + off)[0]

    def _find_refs(self):
        D, offs = self.exe, set(self.by_off)
        code = D[self.hdr:self.dsf]
        self.code_refs = {}
        for m in re.finditer(rb'\x1e\xb8(..)', code, re.S):
            v = int.from_bytes(m.group(1), 'little')
            if v in offs:
                self.code_refs[self.hdr + m.start() + 2] = v
        for m in re.finditer(rb'\xc7\x06..(..)', code, re.S):
            v = int.from_bytes(m.group(1), 'little')
            if v in offs and v < 0x830:
                self.code_refs[self.hdr + m.start() + 4] = v
        self.data_refs = [a for a in range(0x8AA, 0x1FA0, 0x20) if self.ds_word(a) in offs and self.ds_word(a) < 0x830]
        self.data_refs += [a for a in range(0x1F9E, 0x2080, 0x0E) if self.ds_word(a) in offs and self.ds_word(a) >= 0x2B38]
        # names shown in the inventory list: records 14-29 are the 16 inventory items
        self.inventory_names = {self.ds_word(0xAFA + r * 32 + 0x10) for r in range(14, 30)}
        referenced = set(self.code_refs.values()) | {self.ds_word(a) for a in self.data_refs}
        for e in self.entries:
            e.inplace = e.off not in referenced

    # -------------------------------------------------------------- translations
    def apply_table(self, table):
        stripped = {k.rstrip(' '): v for k, v in table.items()}
        for e in self.entries:
            if e.de in table:
                e.en = table[e.de]
            elif e.de.rstrip(' ') in stripped:
                e.en = stripped[e.de.rstrip(' ')]
            else:
                e.en = ''

    def table(self):
        return {e.de: e.en for e in self.entries if e.en.strip()}

    def final_text(self, e):
        """The bytes that go into the EXE: the German trailing spaces are kept, because
        the command line joins verbs and names with them."""
        tail = e.de[len(e.de.rstrip(' ')):]
        en = e.en.rstrip(' ') + tail if tail else e.en
        return en.replace('\r\n', '\n').encode('cp437')

    # -------------------------------------------------------------- build
    def build(self, out_dir, gam_path, fixes=()):
        D = bytearray(self.exe)
        GAM = bytearray(open(gam_path, 'rb').read()) if gam_path and os.path.exists(gam_path) else None
        fixed = apply_fixes(D, GAM, self.hdr, self.dsf, set(fixes))
        M = {e.off: self.final_text(e) for e in self.entries if e.en.strip() and not e.inplace}
        blob, newoff = bytearray(), {}
        for o in sorted(M):
            newoff[o] = BSS_END + len(blob)
            blob += M[o] + b'\0'
        if BSS_END + len(blob) >= 0xFF00:
            raise ValueError('the translated text is too large for the data segment (%d bytes)' % len(blob))
        for fo, o in self.code_refs.items():
            if o in newoff:
                struct.pack_into('<H', D, fo, newoff[o])
        for a in self.data_refs:
            o = self.ds_word(a)
            if o in newoff:
                struct.pack_into('<H', D, self.dsf + a, newoff[o])
                if GAM is not None and 0x89C <= a < 0x89C + len(GAM):
                    if struct.unpack_from('<H', GAM, a - 0x89C)[0] == o:
                        struct.pack_into('<H', GAM, a - 0x89C, newoff[o])
        for e in self.entries:
            if e.inplace and e.en.strip():
                en = self.final_text(e)
                if len(en) > len(e.raw):
                    raise ValueError('in-place string at DS:%04X is too long' % e.off)
                D[self.dsf + e.off:self.dsf + e.off + len(en) + 1] = en + b'\0'
        if blob:                       # nothing relocated (fixes only): the EXE keeps its layout
            img_end = len(D) - self.dsf
            D += bytes(BSS_END - img_end) + blob
            pad = (-len(D)) % 16
            D += bytes(pad)
            new_ss = 0x677 + (BSS_END + len(blob) + pad) // 16 + 1
            struct.pack_into('<H', D, 2, len(D) % 512)
            struct.pack_into('<H', D, 4, (len(D) + 511) // 512)
            struct.pack_into('<H', D, 0x0A, 0x0008)
            struct.pack_into('<H', D, 0x0E, new_ss)
        size = len(D)
        os.makedirs(out_dir, exist_ok=True)
        open(os.path.join(out_dir, 'ERBE.EXE'), 'wb').write(D)
        if GAM is not None:
            open(os.path.join(out_dir, 'ERBE.GAM'), 'wb').write(GAM)
        return dict(relocated=len(M), inplace=sum(1 for e in self.entries if e.inplace and e.en.strip()),
                    untranslated=sum(1 for e in self.entries if not e.en.strip()), blob=len(blob), size=size,
                    fixes=fixed)


def load_table(path):
    """Read a translations.py (T = {...}) or .json without executing anything."""
    src = open(path, encoding='utf-8').read()
    if path.lower().endswith('.json'):
        return dict(json.loads(src))
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and any(getattr(t, 'id', None) == 'T' for t in node.targets):
            return dict(ast.literal_eval(node.value))
    raise ValueError('no "T = {...}" table in %s' % path)


def save_table(path, gt):
    if path.lower().endswith('.json'):
        json.dump({e.de: e.en for e in gt.entries if e.en.strip()}, open(path, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        return
    names = {'verb': 'verbs / UI', 'object': 'object names', 'credits': 'title credits',
             'btx': 'BTX videotex pages', 'message': 'messages'}
    lines = ['# -*- coding: utf-8 -*-',
             '# German -> English translation table for "Das Erbe" (1992, Umweltbundesamt).',
             '# Written by Das Erbe Studio.  Keys are the strings of ERBE.EXE (CP437 decoded).',
             '', 'T = {']
    last = None
    for e in gt.entries:
        if not e.en.strip():
            continue
        if e.kind != last:
            lines.append('# ---- %s ----' % names[e.kind]); last = e.kind
        lines.append('%r: %r,' % (e.de, e.en))
    lines.append('}')
    open(path, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')


# ================================================================== the game's font
class GameFont:
    def __init__(self, lbm_path):
        img = lbm_read(lbm_path)
        px, w = img['pixels'], img['w']
        self.glyph, self.width = [], []
        for i in range(128):
            x0, y0 = (i % 40) * 8, (i // 40) * 8
            cols = [[px[(y0 + r) * w + x0 + c] == 7 for r in range(8)] for c in range(8)]
            self.glyph.append(cols)
            self.width.append(max((c + 1 for c in range(8) if any(cols[c])), default=0))
        self.width[0] = 7

    def text_width(self, b):
        return sum(self.width[(c - 0x20) & 0x7F] + 1 for c in b if c >= 0x20)


# ================================================================== validation
def check_entry(e, gt, font):
    e.problems = []
    if not e.en.strip():
        return
    bad = sorted({ch for ch in e.en if ch not in '\n\r' and
                  (ch.encode('cp437', 'replace')[0] not in FONT_OK or ch.encode('cp437', 'replace') == b'?' and ch != '?')})
    if bad:
        e.problems.append(('error', 'the game font has no %s' % ' '.join(repr(c) for c in bad)))
        return
    b = gt.final_text(e)
    if e.inplace and len(b) > len(e.raw):
        e.problems.append(('error', 'translated in place: at most %d characters (now %d)' % (len(e.raw), len(b))))
    if font is None:
        return
    lines = b.split(b'\n')
    if e.kind == 'credits':
        if len(lines) > 5:
            e.problems.append(('error', 'title page: at most 5 lines (now %d)' % len(lines)))
        wide = max(font.text_width(l) for l in lines)
        if wide > 240:
            e.problems.append(('error', 'title page: lines at most 240 px wide (longest %d px)' % wide))
    elif e.kind == 'btx' or e.off == PROMPT_YESNO:
        wide = max(font.text_width(l) for l in lines)
        if wide > 320:
            e.problems.append(('error', 'screen line at most 320 px wide (longest %d px)' % wide))
    elif e.kind == 'object' and e.off in gt.inventory_names:
        wide = font.text_width(b.rstrip(b' '))
        if wide > 86:
            e.problems.append(('warn', 'inventory item: the list is 86 px wide (this name: %d px)' % wide))


# ================================================================== GUI helpers
FONT_STEP = 2        # points added to every Tk font (larger, easier-to-read interface)


def bigger_fonts(root, step=FONT_STEP):
    """Enlarge all of Tk's named fonts; returns the line height of the default font."""
    import tkinter.font as tkfont
    for name in ('TkDefaultFont', 'TkTextFont', 'TkFixedFont', 'TkMenuFont', 'TkHeadingFont',
                 'TkCaptionFont', 'TkSmallCaptionFont', 'TkIconFont', 'TkTooltipFont'):
        try:
            f = tkfont.nametofont(name, root=root)
        except tk.TclError:
            continue
        size = f.cget('size')                    # negative = pixels, positive = points
        f.configure(size=size - step if size < 0 else size + step)
    return tkfont.nametofont('TkDefaultFont', root=root).metrics('linespace')


def style_dark(root):
    root.configure(bg=BG)
    line = bigger_fonts(root)
    st = ttk.Style(root)
    st.theme_use('clam')
    st.configure('.', background=BG, foreground=FG, fieldbackground=FIELD, bordercolor=PANEL,
                 lightcolor=PANEL, darkcolor=PANEL, troughcolor=PANEL, focuscolor=ACCENT,
                 selectbackground=SELECT, selectforeground=FG, insertcolor=FG, arrowcolor=FG)
    st.configure('TFrame', background=BG)
    st.configure('Panel.TFrame', background=PANEL)
    st.configure('TLabel', background=BG, foreground=FG)
    st.configure('Panel.TLabel', background=PANEL, foreground=FG)
    st.configure('Dim.TLabel', background=BG, foreground=DIM)
    st.configure('Head.TLabel', background=PANEL, foreground=DIM)
    st.configure('TButton', background=PANEL, foreground=FG, padding=(10, 4), borderwidth=1)
    st.map('TButton', background=[('active', '#3a3d44'), ('pressed', SELECT)],
           foreground=[('disabled', DIM)])
    st.configure('Accent.TButton', background=ACCENT, foreground='white')
    st.map('Accent.TButton', background=[('active', '#4752c4')])
    st.configure('TNotebook', background=BG, borderwidth=0)
    st.configure('TNotebook.Tab', background=PANEL, foreground=DIM, padding=(16, 6))
    st.map('TNotebook.Tab', background=[('selected', BG)], foreground=[('selected', FG)])
    st.configure('TEntry', fieldbackground=FIELD, foreground=FG, insertcolor=FG)
    st.configure('TCombobox', fieldbackground=FIELD, foreground=FG, background=PANEL)
    st.map('TCombobox', fieldbackground=[('readonly', FIELD)], foreground=[('readonly', FG)])
    st.configure('Treeview', background=FIELD_RO, fieldbackground=FIELD_RO, foreground=FG, rowheight=line + 8,
                 borderwidth=0)
    st.map('Treeview', background=[('selected', SELECT)])
    st.configure('Treeview.Heading', background=PANEL, foreground=DIM, relief='flat')
    for sb in ('Vertical.TScrollbar', 'Horizontal.TScrollbar'):
        st.configure(sb, background=PANEL, troughcolor=BG, arrowcolor=DIM, bordercolor=BG,
                     lightcolor=PANEL, darkcolor=PANEL, gripcount=0)
        st.map(sb, background=[('active', '#3a3d44')])
    st.configure('Sash', background=PANEL, sashthickness=6)
    st.configure('TPanedwindow', background=BG)
    st.configure('TCheckbutton', background=BG, foreground=FG)
    root.option_add('*TCombobox*Listbox.background', FIELD)
    root.option_add('*TCombobox*Listbox.foreground', FG)
    root.option_add('*TCombobox*Listbox.selectBackground', SELECT)
    root.option_add('*Menu.background', PANEL)
    root.option_add('*Menu.foreground', FG)
    root.option_add('*Menu.activeBackground', SELECT)
    root.option_add('*Menu.activeForeground', FG)


def text_menu(widget, editable, extra=()):
    """Right-click menu with Cut / Copy / Paste / Select all (+ extra items)."""
    m = tk.Menu(widget, tearoff=0)
    if editable:
        m.add_command(label='Cut', accelerator='Ctrl+X', command=lambda: widget.event_generate('<<Cut>>'))
    m.add_command(label='Copy', accelerator='Ctrl+C', command=lambda: widget.event_generate('<<Copy>>'))
    if editable:
        m.add_command(label='Paste', accelerator='Ctrl+V', command=lambda: widget.event_generate('<<Paste>>'))
    m.add_separator()
    m.add_command(label='Select all', accelerator='Ctrl+A',
                  command=lambda: (widget.tag_add('sel', '1.0', 'end-1c'), widget.focus_set()))
    for label, cmd in extra:
        m.add_separator() if label == '-' else m.add_command(label=label, command=cmd)

    def popup(ev):
        widget.focus_set()
        m.tk_popup(ev.x_root, ev.y_root)
        return 'break'
    widget.bind('<Button-3>', popup)
    widget.bind('<Control-a>', lambda ev: (widget.tag_add('sel', '1.0', 'end-1c'), 'break')[1])
    if not editable:                       # read-only, but selectable and copyable
        def block(ev):
            if ev.state & 4 and ev.keysym.lower() in ('c', 'a', 'insert'):
                return None
            if ev.keysym in ('Left', 'Right', 'Up', 'Down', 'Home', 'End', 'Prior', 'Next',
                             'Shift_L', 'Shift_R', 'Control_L', 'Control_R'):
                return None
            return 'break'
        widget.bind('<Key>', block)
        for seq in ('<<Paste>>', '<<Cut>>', '<<Clear>>', '<<PasteSelection>>'):
            widget.bind(seq, lambda ev: 'break')


def text_box(parent, editable):
    t = tk.Text(parent, wrap='word', height=2, undo=editable, relief='flat', borderwidth=0,
                highlightthickness=1, highlightbackground=PANEL, highlightcolor=ACCENT,
                bg=FIELD if editable else FIELD_RO, fg=FG, insertbackground=FG,
                selectbackground=SELECT, selectforeground=FG, padx=6, pady=4,
                font='TkFixedFont')
    return t


# ================================================================== translator tab
class Translator(ttk.Frame):
    """Every string as a row of a two-column list (German | translation); the
    selected row opens below in two text boxes side by side: the German original
    (read-only, copyable) and the translation (editable).  Changes apply as you type."""

    def __init__(self, master, app):
        ttk.Frame.__init__(self, master)
        self.app = app
        self.gt = None
        self.font = None
        self.table_path = None
        self.dirty = False
        self.current = None
        self._loading = False
        bar = ttk.Frame(self, padding=(8, 8, 8, 4))
        bar.pack(fill='x')
        ttk.Button(bar, text='Open table...', command=self.open_table).pack(side='left')
        ttk.Button(bar, text='Save table', command=self.save_table).pack(side='left', padx=(6, 0))
        ttk.Button(bar, text='Save as...', command=lambda: self.save_table(ask=True)).pack(side='left', padx=(6, 0))
        ttk.Label(bar, text='Show').pack(side='left', padx=(16, 4))
        self.filter = ttk.Combobox(bar, state='readonly', width=13,
                                   values=['All', 'Untranslated', 'Problems', 'Verbs / UI', 'Object names',
                                           'Messages', 'BTX pages', 'Title credits', 'In place'])
        self.filter.current(0)
        self.filter.bind('<<ComboboxSelected>>', lambda ev: self.refilter())
        self.filter.pack(side='left')
        ttk.Label(bar, text='Find').pack(side='left', padx=(16, 4))
        self.search = tk.StringVar()
        ent = ttk.Entry(bar, textvariable=self.search, width=18)
        ent.pack(side='left')
        ent.bind('<Return>', lambda ev: self.refilter())
        ttk.Button(bar, text='Find', command=self.refilter).pack(side='left', padx=(4, 0))

        pane = ttk.PanedWindow(self, orient='vertical')
        pane.pack(fill='both', expand=True, padx=8)
        top = ttk.Frame(pane)
        self.tree = ttk.Treeview(top, columns=('de', 'en'), show='headings', selectmode='browse')
        self.tree.heading('de', text='German original'); self.tree.heading('en', text='Translation')
        self.tree.column('de', width=560); self.tree.column('en', width=560)
        self.tree.tag_configure('todo', foreground=DIM)
        self.tree.tag_configure('ok', foreground=FG)
        self.tree.tag_configure('warn', foreground=WARN)
        self.tree.tag_configure('error', foreground=ERR)
        sb = ttk.Scrollbar(top, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y'); self.tree.pack(side='left', fill='both', expand=True)
        self.tree.bind('<<TreeviewSelect>>', lambda ev: self.select())
        list_menu = tk.Menu(self.tree, tearoff=0)
        list_menu.add_command(label='Copy German', command=lambda: self.copy_cell('de'))
        list_menu.add_command(label='Copy translation', command=lambda: self.copy_cell('en'))

        def popup(ev):
            row = self.tree.identify_row(ev.y)
            if row:
                self.tree.selection_set(row)
                list_menu.tk_popup(ev.x_root, ev.y_root)
        self.tree.bind('<Button-3>', popup)
        self.tree.bind('<Control-c>', lambda ev: self.copy_cell('de'))
        self.tree.bind('<Return>', lambda ev: (self.en.focus_set(), 'break')[1])
        pane.add(top, weight=3)

        bottom = ttk.Frame(pane, style='Panel.TFrame', padding=(8, 6))
        bottom.columnconfigure(0, weight=1, uniform='c'); bottom.columnconfigure(1, weight=1, uniform='c')
        bottom.rowconfigure(1, weight=1)
        self.head = ttk.Label(bottom, text='', style='Head.TLabel')
        self.head.grid(row=0, column=0, sticky='w', pady=(0, 4))
        self.stats = ttk.Label(bottom, text='', style='Head.TLabel')
        self.stats.grid(row=0, column=1, sticky='e', pady=(0, 4))
        self.de = text_box(bottom, editable=False)
        self.en = text_box(bottom, editable=True)
        self.de.configure(height=7); self.en.configure(height=7)
        self.de.grid(row=1, column=0, sticky='nsew', padx=(0, 4))
        self.en.grid(row=1, column=1, sticky='nsew', padx=(4, 0))
        text_menu(self.de, False, extra=[('Copy all', lambda: self.copy_text(self.de))])
        text_menu(self.en, True, extra=[('Copy German text here', self.copy_german_here),
                                        ('Clear translation', lambda: self.en.delete('1.0', 'end'))])
        self.en.bind('<<Modified>>', lambda ev: self._changed())
        for seq in ('<Control-Return>', '<Alt-Down>', '<Control-Next>'):
            self.en.bind(seq, lambda ev: (self.move(1), 'break')[1])
        for seq in ('<Alt-Up>', '<Control-Prior>'):
            self.en.bind(seq, lambda ev: (self.move(-1), 'break')[1])
        ttk.Label(bottom, text='Ctrl+Enter: next string    Alt+Up / Alt+Down: previous / next    '
                  'right click: copy, paste', style='Head.TLabel').grid(row=2, column=0, columnspan=2, sticky='w',
                                                                       pady=(4, 2))
        self.info = ttk.Label(bottom, text='', style='Panel.TLabel')
        self.info.grid(row=3, column=0, columnspan=2, sticky='w')
        self.preview = tk.Canvas(bottom, height=58, bg='black', highlightthickness=0)
        self.preview.grid(row=4, column=0, columnspan=2, sticky='ew', pady=(4, 0))
        pane.add(bottom, weight=2)

    # -------------------------------------------------------------- data
    def load_game(self, gt, font):
        self.gt, self.font = gt, font
        table_path = self.app.settings.get('table')
        if not (table_path and os.path.exists(table_path)):
            table_path = os.path.join(HERE, 'translations.py')
        if os.path.exists(table_path):
            try:
                gt.apply_table(load_table(table_path))
                self.table_path = table_path
            except Exception as ex:
                messagebox.showerror('Das Erbe Studio', 'Cannot read %s:\n%s' % (table_path, ex))
        for e in gt.entries:
            check_entry(e, gt, font)
        self.refilter()
        self.update_stats()

    @staticmethod
    def _one_line(s):
        return s.replace('\r', '').replace('\n', ' \u21b5 ')

    def _tag(self, e):
        if not e.en.strip():
            return 'todo'
        if e.problems:
            return 'error' if any(p[0] == 'error' for p in e.problems) else 'warn'
        return 'ok'

    def _row(self, e):
        return (self._one_line(e.de), self._one_line(e.en))

    def refilter(self):
        if not self.gt:
            return
        f, q = self.filter.get(), self.search.get().strip().lower()
        keep = self.current.off if self.current else None
        self.tree.delete(*self.tree.get_children())
        for e in self.gt.entries:
            show = (f == 'All' or (f == 'Untranslated' and not e.en.strip()) or (f == 'Problems' and e.problems)
                    or (f == 'Verbs / UI' and e.kind == 'verb') or (f == 'Object names' and e.kind == 'object')
                    or (f == 'Messages' and e.kind == 'message') or (f == 'BTX pages' and e.kind == 'btx')
                    or (f == 'Title credits' and e.kind == 'credits') or (f == 'In place' and e.inplace))
            if show and q:
                show = q in e.de.lower() or q in e.en.lower() or q == ('%04x' % e.off)
            if show:
                self.tree.insert('', 'end', iid=str(e.off), values=self._row(e), tags=(self._tag(e),))
        rows = self.tree.get_children()
        if rows:
            pick = str(keep) if keep is not None and self.tree.exists(str(keep)) else rows[0]
            self.tree.selection_set(pick); self.tree.see(pick)
        else:
            self.current = None
            self._fill_editor(None)

    def select(self):
        sel = self.tree.selection()
        if not sel or not self.gt:
            return
        e = self.gt.by_off[int(sel[0])]
        if e is self.current:
            return
        self.current = e
        self._fill_editor(e)

    def _fill_editor(self, e):
        self._loading = True
        for t, s in ((self.de, e.de if e else ''), (self.en, e.en if e else '')):
            t.delete('1.0', 'end'); t.insert('1.0', s)
        self.en.edit_reset(); self.en.edit_modified(False)
        self._loading = False
        if e:
            self._header(e); self.show(e)

    def _header(self, e):
        kind = {'verb': 'verb / UI word', 'object': 'object name', 'credits': 'title page (5 lines, 240 px)',
                'btx': 'BTX page (320 px)', 'message': 'message'}[e.kind]
        n = self.gt.entries.index(e) + 1
        txt = '#%d of %d    DS:%04X    %s%s' % (n, len(self.gt.entries), e.off, kind,
                                               '    translated in place: max %d characters' % len(e.raw)
                                               if e.inplace else '')
        self.head.configure(text=txt)

    def _changed(self):
        if not self.en.edit_modified():
            return
        self.en.edit_modified(False)
        e = self.current
        if self._loading or e is None:
            return
        e.en = self.en.get('1.0', 'end-1c')
        check_entry(e, self.gt, self.font)
        if self.tree.exists(str(e.off)):
            self.tree.item(str(e.off), values=self._row(e), tags=(self._tag(e),))
        self.dirty = True
        self.show(e)
        self.update_stats()

    def move(self, step):
        rows = self.tree.get_children()
        if not rows:
            return
        cur = self.tree.selection()
        i = rows.index(cur[0]) if cur else -1
        i = max(0, min(len(rows) - 1, i + step))
        self.tree.selection_set(rows[i]); self.tree.see(rows[i])
        self.en.focus_set()
        self.en.mark_set('insert', 'end-1c')

    def copy_cell(self, which):
        e = self.current
        if e:
            self.clipboard_clear(); self.clipboard_append(e.de if which == 'de' else e.en)
            self.app.status('Copied the %s text' % ('German' if which == 'de' else 'translated'))

    def copy_text(self, widget):
        self.clipboard_clear(); self.clipboard_append(widget.get('1.0', 'end-1c'))

    def copy_german_here(self):
        if self.current:
            self.en.delete('1.0', 'end'); self.en.insert('1.0', self.current.de)

    def update_stats(self):
        if not self.gt:
            return
        n = len(self.gt.entries)
        done = sum(1 for e in self.gt.entries if e.en.strip())
        err = sum(1 for e in self.gt.entries if any(p[0] == 'error' for p in e.problems))
        warn = sum(1 for e in self.gt.entries if e.problems) - err
        self.stats.configure(text='%d / %d translated   %d errors   %d warnings%s' %
                             (done, n, err, warn, '   (unsaved)' if self.dirty else ''))

    def show(self, e):
        """The translation drawn in the game's own font, with its width in pixels."""
        c = self.preview
        c.delete('all')
        if not self.font:
            self.info.configure(text='; '.join(p[1] for p in e.problems))
            return
        try:
            b = self.gt.final_text(e) if e.en.strip() else e.raw
        except UnicodeEncodeError:
            b = e.en.encode('cp437', 'replace')
        lines = b.split(b'\n')[:6]
        z = 2
        c.configure(height=max(1, len(lines)) * 9 * z + 6)
        widths = []
        for li, line in enumerate(lines):
            x = 4
            for ch in line:
                if ch < 0x20:
                    continue
                g = (ch - 0x20) & 0x7F
                for col in range(self.font.width[g]):
                    for row in range(8):
                        if self.font.glyph[g][col][row]:
                            px, py = x + col * z, 3 + (li * 9 + row) * z
                            c.create_rectangle(px, py, px + z, py + z, fill='white', width=0)
                x += (self.font.width[g] + 1) * z
            widths.append(self.font.text_width(line))
        msg = 'In the game font (%s): width %s px' % ('translation' if e.en.strip() else 'German, untranslated',
                                                      ' / '.join(str(w) for w in widths))
        if e.problems:
            msg += '    ' + '; '.join(('ERROR: ' if p[0] == 'error' else 'note: ') + p[1] for p in e.problems)
        self.info.configure(text=msg, foreground=ERR if self._tag(e) == 'error' else
                            WARN if self._tag(e) == 'warn' else FG)

    # -------------------------------------------------------------- files
    def open_table(self):
        if not self.gt:
            return
        path = filedialog.askopenfilename(title='Open translation table', initialdir=HERE,
                                          filetypes=[('Translation table', '*.py *.json'), ('All files', '*')])
        if not path:
            return
        try:
            self.gt.apply_table(load_table(path))
        except Exception as ex:
            messagebox.showerror('Das Erbe Studio', 'Cannot read %s:\n%s' % (path, ex)); return
        self.table_path = path
        self.app.settings['table'] = path; self.app.save_settings()
        for e in self.gt.entries:
            check_entry(e, self.gt, self.font)
        self.current = None
        self.dirty = False
        self.refilter()
        self.update_stats()
        self.app.status('Loaded %s' % path)

    def save_table(self, ask=False):
        if not self.gt:
            return False
        path = self.table_path
        if ask or not path:
            path = filedialog.asksaveasfilename(title='Save translation table', initialdir=HERE,
                                                initialfile='translations.py', defaultextension='.py',
                                                filetypes=[('Python table', '*.py'), ('JSON', '*.json')])
            if not path:
                return False
        try:
            save_table(path, self.gt)
        except OSError as ex:
            messagebox.showerror('Das Erbe Studio', 'Cannot save %s:\n%s' % (path, ex)); return False
        self.table_path = path
        self.app.settings['table'] = path; self.app.save_settings()
        self.dirty = False
        self.update_stats()
        self.app.status('Saved %s' % path)
        return True

    def build(self):
        if not self.gt:
            return
        errors = [e for e in self.gt.entries if any(p[0] == 'error' for p in e.problems)]
        if errors:
            self.filter.set('Problems'); self.refilter()
            messagebox.showerror('Das Erbe Studio', '%d translations have errors (shown now). Fix them first.'
                                 % len(errors))
            return
        out = self.app.output_dir(ask=True)
        if not out:
            return
        try:
            self.app.prepare_output(out)
            r = self.gt.build(out, os.path.join(self.app.game_dir, 'ERBE.GAM'), self.app.fixes.chosen())
        except Exception as ex:
            messagebox.showerror('Das Erbe Studio', 'Build failed:\n%s' % ex); return
        messagebox.showinfo('Das Erbe Studio',
                            'Built %s\n\nERBE.EXE: %d bytes\n%d strings relocated, %d translated in place, '
                            '%d left in German.\nBug fixes: %s\nGRAFIK/ holds your edited images.'
                            % (out, r['size'], r['relocated'], r['inplace'], r['untranslated'],
                               ', '.join(r['fixes']) or 'none'))
        self.app.status('Built the translated game in %s' % out)


# ================================================================== fixes tab
class Fixes(ttk.Frame):
    """Which bugs of the original program the build fixes (one switch each)."""

    def __init__(self, master, app):
        ttk.Frame.__init__(self, master, padding=(16, 12))
        self.app = app
        saved = app.settings.get('fixes')
        ttk.Label(self, text='Bug fixes for the original program', font='TkHeadingFont').pack(anchor='w')
        ttk.Label(self, style='Dim.TLabel', wraplength=1100, justify='left',
                  text='Ticked fixes are applied when you build the game, with or without a translation (an '
                       'untranslated build with fixes is the German original, fixed). Each one changes only '
                       'the bytes it needs and checks them first. All were tested in DOSBox.').pack(anchor='w', pady=(4, 12))
        self.vars = {}
        for f in FIXES:
            v = tk.BooleanVar(value=f['default'] if saved is None else f['id'] in saved)
            self.vars[f['id']] = v
            box = ttk.Frame(self, style='Panel.TFrame', padding=(12, 8))
            box.pack(fill='x', pady=(0, 8))
            tk.Checkbutton(box, text=f['title'], variable=v, command=self.save, bg=PANEL, fg=FG,
                           selectcolor=FIELD, activebackground=PANEL, activeforeground=FG,
                           highlightthickness=0, font='TkHeadingFont').pack(anchor='w')
            ttk.Label(box, text=f['text'], style='Panel.TLabel', wraplength=1080,
                      justify='left').pack(anchor='w', padx=(26, 0), pady=(2, 0))
            ttk.Label(box, text='Saved games: ' + f['saves'], style='Head.TLabel', wraplength=1080,
                      justify='left').pack(anchor='w', padx=(26, 0), pady=(2, 0))
        ttk.Label(self, text=NOT_FIXABLE, style='Dim.TLabel', wraplength=1100,
                  justify='left').pack(anchor='w', pady=(8, 0))

    def chosen(self):
        return [k for k, v in self.vars.items() if v.get()]

    def save(self):
        self.app.settings['fixes'] = self.chosen()
        self.app.save_settings()


# ================================================================== assets tab
ROLES = {
    'TITEL': 'Title screen', 'ANWALT': "Notary's office", 'ANWALT_A': 'Notary face animation',
    'HAUS': 'Villa exterior', 'HAUS_O': 'Villa sprites', 'WOHNZIMM': 'Living room', 'WOHNZI_O': 'Living room sprites',
    'KUECHE': 'Kitchen', 'KUECHE_O': 'Kitchen sprites', 'KELLER': 'Cellar', 'KELLER_O': 'Cellar sprites',
    'COMPUTER': 'Attic room', 'COMPUT_O': 'Attic sprites', 'GARTEN': 'Garden', 'GARTEN_O': 'Garden sprites',
    'EINKAUF1': 'Shopping street 1', 'EINK1_O': 'Street 1 sprites', 'EINKAUF2': 'Shopping street 2 / launderette',
    'EINK2_O': 'Street 2 sprites', 'IMBISS': 'Snack bar', 'IMBISS_O': 'Snack bar sprites', 'INGE': "Inge's shop",
    'INGE_O': "Inge's shop sprites", 'GOEBEL': 'Furniture showroom', 'GOEBEL_O': 'Showroom sprites',
    'AUTO': 'Traffic-jam ending', 'BUS': 'Bus animation', 'FAHRRADA': 'Cycling animation', 'HELD': 'Hero',
    'HELD_S': 'Hero, sweaty shirt', 'OZON': 'Earth ending', 'OZON_A1': 'Ozone-hole animation',
    'OZON_A2': 'Greenhouse animation', 'DISPLAY': 'Interface: icons, keypad, panels',
    'TELEBUCH': 'Phone-book page', 'FONT_VGA': 'Game font (8x8 cells, colour 7 = ink)',
}


class Assets(ttk.Frame):
    def __init__(self, master, app):
        ttk.Frame.__init__(self, master)
        self.app = app
        self.img = None
        self.path = None
        self.zoom = tk.IntVar(value=2)
        left = ttk.Frame(self, padding=(8, 8, 4, 8))
        left.pack(side='left', fill='y')
        self.tree = ttk.Treeview(left, columns=('role', 'state'), show='tree headings', height=24, selectmode='browse')
        self.tree.heading('#0', text='File'); self.tree.column('#0', width=178, stretch=False)
        self.tree.heading('role', text='Contents'); self.tree.column('role', width=230, stretch=False)
        self.tree.heading('state', text=''); self.tree.column('state', width=64, stretch=False)
        self.tree.tag_configure('edited', foreground=WARN)
        sb = ttk.Scrollbar(left, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side='left', fill='y'); sb.pack(side='left', fill='y')
        self.tree.bind('<<TreeviewSelect>>', lambda ev: self.select())

        right = ttk.Frame(self, padding=(4, 8, 8, 8))
        right.pack(side='left', fill='both', expand=True)
        bar = ttk.Frame(right)
        bar.pack(fill='x')
        ttk.Button(bar, text='Export PNG...', command=self.export_one).pack(side='left')
        ttk.Button(bar, text='Export all...', command=self.export_all).pack(side='left', padx=(6, 0))
        ttk.Button(bar, text='Import PNG...', style='Accent.TButton', command=self.import_png).pack(side='left', padx=(18, 0))
        ttk.Button(bar, text='Revert to original', command=self.revert).pack(side='left', padx=(6, 0))
        ttk.Label(bar, text='Zoom').pack(side='left', padx=(24, 4))
        for z in (1, 2, 3, 4):
            tk.Radiobutton(bar, text='%dx' % z, variable=self.zoom, value=z, command=self.redraw, bg=BG, fg=FG,
                           selectcolor=PANEL, activebackground=BG, activeforeground=FG,
                           highlightthickness=0).pack(side='left')
        self.where = ttk.Label(right, text='', style='Dim.TLabel')
        self.where.pack(fill='x', pady=(6, 4))
        view = ttk.Frame(right)
        view.pack(fill='both', expand=True)
        self.canvas = tk.Canvas(view, bg='#111214', highlightthickness=0, cursor='crosshair')
        xs = ttk.Scrollbar(view, orient='horizontal', command=self.canvas.xview)
        ys = ttk.Scrollbar(view, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=xs.set, yscrollcommand=ys.set)
        ys.pack(side='right', fill='y'); xs.pack(side='bottom', fill='x')
        self.canvas.pack(side='left', fill='both', expand=True)
        self.canvas.bind('<Motion>', self.hover)
        bottom = ttk.Frame(right)
        bottom.pack(fill='x', pady=(6, 0))
        self.pixel = ttk.Label(bottom, text='', style='Dim.TLabel', width=46)
        self.pixel.pack(side='left', anchor='n')
        self.pal = tk.Canvas(bottom, width=32 * 12, height=8 * 12, bg=BG, highlightthickness=0)
        self.pal.pack(side='right')
        self.pal.bind('<Motion>', self.hover_pal)
        self.photo = None

    # -------------------------------------------------------------- files
    def files(self):
        names = set()
        for d in (self.app.grafik(self.app.game_dir), self.app.grafik(self.app.out_dir)):
            if d and os.path.isdir(d):
                names |= {f.upper() for f in os.listdir(d) if f.upper().endswith('.LBM')}
        return sorted(names)

    def source_path(self, name):
        return self.app.find(self.app.grafik(self.app.game_dir), name)

    def edited_path(self, name):
        d = self.app.grafik(self.app.out_dir)
        return self.app.find(d, name) if d else None

    def refresh(self):
        sel = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        for n in self.files():
            src, ed = self.source_path(n), self.edited_path(n)
            edited = bool(ed and src and open(ed, 'rb').read() != open(src, 'rb').read())
            self.tree.insert('', 'end', iid=n, text=n, values=(ROLES.get(n[:-4], ''), 'edited' if edited else ''),
                             tags=('edited',) if edited else ())
        if sel and self.tree.exists(sel[0]):
            self.tree.selection_set(sel[0])
        elif self.tree.get_children():
            self.tree.selection_set(self.tree.get_children()[0])

    def select(self):
        sel = self.tree.selection()
        if not sel:
            return
        name = sel[0]
        ed = self.edited_path(name)
        self.path = ed if ed and os.path.exists(ed) else self.source_path(name)
        try:
            self.img = lbm_read(self.path)
        except Exception as ex:
            self.img = None
            self.where.configure(text='Cannot read %s: %s' % (self.path, ex)); return
        state = 'edited copy in the output folder' if self.path == ed else 'original'
        self.where.configure(text='%s   %dx%d, 256 colours   (%s)' % (self.path, self.img['w'], self.img['h'], state))
        self.redraw()
        self.draw_palette()

    def redraw(self):
        if not self.img:
            return
        im, z = self.img, self.zoom.get()
        pal = im['palette']
        tabs = [bytes(pal[i * 3 + c] for i in range(256)) for c in range(3)]
        rgb = bytearray(im['w'] * im['h'] * 3)
        for c in range(3):
            rgb[c::3] = im['pixels'].translate(tabs[c])
        base = tk.PhotoImage(data=b'P6 %d %d 255\n' % (im['w'], im['h']) + bytes(rgb), format='PPM')
        self.photo = tk.PhotoImage(width=im['w'] * z, height=im['h'] * z)
        self.photo.tk.call(self.photo, 'copy', base, '-zoom', z, z)
        self.canvas.delete('all')
        self.canvas.create_image(0, 0, image=self.photo, anchor='nw')
        self.canvas.configure(scrollregion=(0, 0, im['w'] * z, im['h'] * z))

    def draw_palette(self):
        self.pal.delete('all')
        pal = self.img['palette']
        for i in range(256):
            x, y = (i % 32) * 12, (i // 32) * 12
            self.pal.create_rectangle(x, y, x + 11, y + 11, width=0,
                                      fill='#%02x%02x%02x' % tuple(pal[i * 3:i * 3 + 3]))

    def hover(self, ev):
        if not self.img:
            return
        z = self.zoom.get()
        x, y = int(self.canvas.canvasx(ev.x)) // z, int(self.canvas.canvasy(ev.y)) // z
        if 0 <= x < self.img['w'] and 0 <= y < self.img['h']:
            i = self.img['pixels'][y * self.img['w'] + x]
            self.pixel.configure(text='x %d  y %d   colour %d   RGB %d, %d, %d' %
                                 ((x, y, i) + tuple(self.img['palette'][i * 3:i * 3 + 3])))

    def hover_pal(self, ev):
        if self.img:
            i = min(255, (ev.y // 12) * 32 + ev.x // 12)
            self.pixel.configure(text='palette colour %d   RGB %d, %d, %d' %
                                 ((i,) + tuple(self.img['palette'][i * 3:i * 3 + 3])))

    # -------------------------------------------------------------- export / import
    def export_one(self):
        if not self.img:
            return
        name = self.tree.selection()[0][:-4]
        path = filedialog.asksaveasfilename(title='Export PNG', initialfile=name + '.png', defaultextension='.png',
                                            initialdir=self.app.settings.get('png_dir', HERE),
                                            filetypes=[('PNG image', '*.png')])
        if path:
            png_write(path, self.img['w'], self.img['h'], self.img['pixels'], self.img['palette'])
            self.app.settings['png_dir'] = os.path.dirname(path); self.app.save_settings()
            self.app.status('Exported %s' % path)

    def export_all(self):
        d = filedialog.askdirectory(title='Export all images as PNG to...',
                                    initialdir=self.app.settings.get('png_dir', HERE))
        if not d:
            return
        n = 0
        for name in self.files():
            ed = self.edited_path(name)
            p = ed if ed and os.path.exists(ed) else self.source_path(name)
            im = lbm_read(p)
            png_write(os.path.join(d, name[:-4] + '.png'), im['w'], im['h'], im['pixels'], im['palette'])
            n += 1
        self.app.settings['png_dir'] = d; self.app.save_settings()
        self.app.status('Exported %d images to %s' % (n, d))

    def import_png(self):
        if not self.img:
            return
        name = self.tree.selection()[0]
        path = filedialog.askopenfilename(title='Import PNG into %s' % name,
                                          initialdir=self.app.settings.get('png_dir', HERE),
                                          filetypes=[('PNG image', '*.png'), ('All files', '*')])
        if not path:
            return
        try:
            w, h, kind, data, ppal = png_read(path)
        except Exception as ex:
            messagebox.showerror('Das Erbe Studio', 'Cannot read %s:\n%s' % (path, ex)); return
        im = self.img
        if (w, h) != (im['w'], im['h']):
            messagebox.showerror('Das Erbe Studio', 'The PNG is %dx%d; %s is %dx%d.' % (w, h, name, im['w'], im['h']))
            return
        pixels, exact, approx = map_to_palette(w, h, kind, data, ppal, im['palette'])
        if approx and not messagebox.askyesno(
                'Das Erbe Studio', '%d of %d pixels use colours that are not in the image\'s palette. '
                'They will be changed to the nearest palette colour.\n\nImport anyway?' % (approx, w * h)):
            return
        out = self.app.output_dir(ask=True)
        if not out:
            return
        try:
            self.app.prepare_output(out)
            dst = self.edited_path(name) or os.path.join(self.app.grafik(out), name)
            lbm_write(dst, im, pixels)
        except Exception as ex:
            messagebox.showerror('Das Erbe Studio', 'Cannot write the image:\n%s' % ex); return
        self.refresh(); self.select()
        self.app.status('Imported %s into %s (%d pixels changed)' %
                        (os.path.basename(path), dst, sum(1 for a, b in zip(pixels, im['pixels']) if a != b)))

    def revert(self):
        sel = self.tree.selection()
        if not sel:
            return
        name = sel[0]
        ed, src = self.edited_path(name), self.source_path(name)
        if not (ed and os.path.exists(ed) and src):
            return
        if messagebox.askyesno('Das Erbe Studio', 'Replace the edited %s with the original from the game folder?' % name):
            shutil.copyfile(src, ed)
            self.refresh(); self.select()
            self.app.status('Reverted %s' % name)


# ================================================================== application
def short_path(path, n=28):
    """Keep the end of a long path, which is the part that tells folders apart."""
    return path if len(path) <= n else '\u2026' + path[-(n - 1):]


class App:
    def __init__(self, game_dir=None):
        self.settings = {}
        for path in (SETTINGS, OLD_SETTINGS):
            try:
                self.settings = json.load(open(path))
            except (OSError, ValueError):
                continue
            if path == OLD_SETTINGS:
                self.save_settings()
                try:
                    os.remove(OLD_SETTINGS)
                except OSError:
                    pass
            break
        if not isinstance(self.settings, dict):
            self.settings = {}
        self.root = tk.Tk()
        self.root.title('Das Erbe Studio')
        self.root.geometry('1360x880')
        style_dark(self.root)
        top = ttk.Frame(self.root, style='Panel.TFrame', padding=(10, 8))
        top.pack(fill='x')
        # packed first so it keeps its place even in a narrow window; works from both tabs
        ttk.Button(top, text='Build game...  (Ctrl+B)', style='Accent.TButton',
                   command=lambda: self.translator.build()).pack(side='right')
        ttk.Label(top, text='Original game', style='Head.TLabel').pack(side='left')
        self.game_lbl = ttk.Label(top, text='-', style='Panel.TLabel', width=28)
        self.game_lbl.pack(side='left', padx=(6, 4))
        ttk.Button(top, text='Change...', command=self.choose_game).pack(side='left')
        ttk.Label(top, text='Output folder', style='Head.TLabel').pack(side='left', padx=(24, 0))
        self.out_lbl = ttk.Label(top, text='-', style='Panel.TLabel', width=28)
        self.out_lbl.pack(side='left', padx=(6, 4))
        ttk.Button(top, text='Change...', command=lambda: self.output_dir(ask=True, force=True)).pack(side='left')
        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill='both', expand=True)
        self.translator = Translator(self.nb, self)
        self.assets = Assets(self.nb, self)
        self.fixes = Fixes(self.nb, self)
        self.nb.add(self.translator, text='Translator')
        self.nb.add(self.assets, text='Assets')
        self.nb.add(self.fixes, text='Bug fixes')
        self.statusbar = ttk.Label(self.root, text='', style='Dim.TLabel', padding=(10, 3))
        self.statusbar.pack(fill='x')
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.bind_all('<Control-b>', lambda ev: self.translator.build())
        self.root.bind_all('<Control-s>', lambda ev: self.translator.save_table())
        self.game_dir = None
        self.out_dir = self.settings.get('out')
        self.out_lbl.configure(text=short_path(self.out_dir) if self.out_dir else '(not chosen)')
        gd = game_dir or self.settings.get('game')
        self.root.after(50, lambda: self.open_game(gd) if gd else self.choose_game())

    # -------------------------------------------------------------- folders
    @staticmethod
    def find(d, name):
        if not d or not os.path.isdir(d):
            return None
        for f in os.listdir(d):
            if f.upper() == name.upper():
                return os.path.join(d, f)
        return None

    def grafik(self, d):
        if not d:
            return None
        return self.find(d, 'GRAFIK') or os.path.join(d, 'GRAFIK')

    def choose_game(self):
        d = filedialog.askdirectory(title='Folder of the original German game (with ERBE.EXE and GRAFIK)')
        if d:
            self.open_game(d)

    def open_game(self, d):
        exe = self.find(d, 'ERBE.EXE')
        if not exe:
            messagebox.showerror('Das Erbe Studio', 'No ERBE.EXE in %s.' % d); return
        try:
            gt = GameText(exe)
        except Exception as ex:
            messagebox.showerror('Das Erbe Studio', 'Cannot read %s:\n%s' % (exe, ex)); return
        if gt.english_build:
            messagebox.showwarning('Das Erbe Studio', 'This ERBE.EXE is already a translated build. Choose the '
                                   'folder of the original German game; translations are built from it.')
            return
        font = None
        fp = self.find(self.grafik(d), 'FONT_VGA.LBM')
        if fp:
            try:
                font = GameFont(fp)
            except Exception:
                font = None
        if os.path.abspath(d) == os.path.abspath(self.out_dir or ''):
            self.out_dir = None
        self.game_dir = d
        self.settings['game'] = d; self.save_settings()
        self.game_lbl.configure(text=short_path(d))
        self.translator.load_game(gt, font)
        self.assets.refresh()
        self.status('%d translatable strings in %s%s' % (len(gt.entries), exe, '' if font else
                                                          ' (FONT_VGA.LBM not found: no width checks)'))

    def output_dir(self, ask=False, force=False):
        if self.out_dir and not force:
            return self.out_dir
        if not ask:
            return None
        d = filedialog.askdirectory(title='Output folder for the translated game (not the original game folder)')
        if not d:
            return None
        if self.game_dir and os.path.abspath(d) == os.path.abspath(self.game_dir):
            messagebox.showerror('Das Erbe Studio', 'Choose a different folder: the original game stays untouched.')
            return None
        self.out_dir = d
        self.settings['out'] = d; self.save_settings()
        self.out_lbl.configure(text=short_path(d))
        self.assets.refresh()
        return d

    def prepare_output(self, out):
        """Make the output folder a complete game: copy what is missing from the original
        (never overwriting edited images or a built EXE)."""
        os.makedirs(out, exist_ok=True)
        for f in os.listdir(self.game_dir):
            src, dst = os.path.join(self.game_dir, f), os.path.join(out, f)
            if os.path.isdir(src):
                g = self.grafik(out)
                os.makedirs(g, exist_ok=True)
                for h in os.listdir(src):
                    if not self.find(g, h):
                        shutil.copyfile(os.path.join(src, h), os.path.join(g, h))
            elif not self.find(out, f):
                shutil.copyfile(src, dst)

    def save_settings(self):
        try:
            with open(SETTINGS, 'w') as f:
                json.dump(self.settings, f, indent=1)
        except OSError:
            pass                                    # read-only folder: just don't remember

    def status(self, text):
        self.statusbar.configure(text=text)

    def close(self):
        if self.translator.dirty:
            r = messagebox.askyesnocancel('Das Erbe Studio', 'Save the changed translations first?')
            if r is None or (r and not self.translator.save_table()):
                return
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    App(sys.argv[1] if len(sys.argv) > 1 else None).run()
