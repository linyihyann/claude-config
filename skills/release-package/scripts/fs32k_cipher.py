"""The cipher FS32K_04_file_maker uses, reimplemented from its C++ source.

It is *not* stock AES, so a standard AES library will not reproduce it:

  * the round is SubBytes -> MixColumns -> ShiftRows -> AddRoundKey; the middle
    two are swapped relative to FIPS-197,
  * the key is stored already expanded (240 bytes = 15 round keys, AES-256
    shaped), so there is no key schedule to run,
  * a nibble-substitution pass (`Encrypt`) is applied over the whole buffer
    after the block cipher.

Key material is per vendor and lives in the project's release.json, or is read
straight out of an `AES_function.h`. Standard library only.
"""
import re


class Cipher:
    def __init__(self, round_key, sbox_inv, shift_row_inv, xtime, decode_table):
        if len(round_key) != 240:
            raise ValueError("round key must be 240 bytes, got %d" % len(round_key))
        self.rk = bytes(round_key)
        self.xtime = bytes(xtime)
        # AES_init(): each table is inverted to build its forward counterpart.
        self.sbox = [0] * 256
        for i, v in enumerate(sbox_inv):
            self.sbox[v] = i
        self.shift = [0] * 16
        for i, v in enumerate(shift_row_inv):
            self.shift[v] = i
        self.encode = [0] * 16
        for i, v in enumerate(decode_table):
            self.encode[v] = i

    # -- block cipher ----------------------------------------------------
    def _round_block(self, s):
        rk, sbox, shift, xt = self.rk, self.sbox, self.shift, self.xtime

        for i in range(16):
            s[i] ^= rk[i]
        for off in range(16, 240 - 16, 16):
            for i in range(16):
                s[i] = sbox[s[i]]
            for i in range(0, 16, 4):
                s0, s1, s2, s3 = s[i], s[i + 1], s[i + 2], s[i + 3]
                h = s0 ^ s1 ^ s2 ^ s3
                s[i + 0] ^= h ^ xt[s0 ^ s1]
                s[i + 1] ^= h ^ xt[s1 ^ s2]
                s[i + 2] ^= h ^ xt[s2 ^ s3]
                s[i + 3] ^= h ^ xt[s3 ^ s0]
            h = s[:]
            for i in range(16):
                s[i] = h[shift[i]]
            for i in range(16):
                s[i] ^= rk[off + i]
        for i in range(16):
            s[i] = sbox[s[i]]
        h = s[:]
        for i in range(16):
            s[i] = h[shift[i]]
        for i in range(16):
            s[i] ^= rk[224 + i]

    def encrypt_buffer(self, buf):
        """AES_Encrypt() then Encrypt() over a whole buffer, in place."""
        b = bytearray(buf)
        for j in range(0, len(b), 16):
            s = b[j:j + 16]
            self._round_block(s)
            b[j:j + 16] = s
        enc = self.encode
        return bytes(((enc[(x >> 4) & 0xF] & 0xF) << 4) | (enc[x & 0xF] & 0xF) for x in b)


# ------------------------------------------------------------------ tables --
def _array(text, name):
    """Pull `name[...] = { ... }` out of a C header as a list of ints."""
    m = re.search(r"\b%s\s*\[[^\]]*\]\s*=\s*\{(.*?)\}" % re.escape(name), text, re.S)
    if not m:
        raise ValueError("array %s not found" % name)
    return [int(v, 0) for v in re.findall(r"-?\b(?:0[xX][0-9a-fA-F]+|\d+)\b", m.group(1))]


def from_header(path):
    """Build a Cipher from an AES_function.h."""
    text = open(path, "r", errors="replace").read()
    return Cipher(_array(text, "aes_key"),
                  _array(text, "aes_sbox_inv"),
                  _array(text, "aes_shift_row_table_inv"),
                  _array(text, "aes_xtime"),
                  _array(text, "decode_table"))


def make_04(image, cipher, buff_size=1024, tail_blocks=17):
    """Reproduce make_04file(): encrypt in buff_size chunks, then tail, then checksum.

    `image` is the raw app .bin. The final partial chunk is zero-filled, and
    `tail_blocks` further all-zero buffers are appended, which is what fixes the
    payload at 0x20000 for a 1024-byte buffer.
    """
    out = bytearray()
    checksum = 0
    read_cnt = len(image) // buff_size + 1
    for i in range(read_cnt):
        chunk = image[i * buff_size:(i + 1) * buff_size]
        buf = bytearray(buff_size)
        buf[:len(chunk)] = chunk
        enc = cipher.encrypt_buffer(buf)
        out += enc
        checksum += sum(enc)
    blank = cipher.encrypt_buffer(bytearray(buff_size))
    for _ in range(tail_blocks):
        out += blank
        checksum += sum(blank)
    checksum &= 0xFFFFFFFF
    out += checksum.to_bytes(4, "little") * 2
    return bytes(out)
