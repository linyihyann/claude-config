# The `.04` file format

Taken from the maker tool's own C++ source (`FS32K_04file_maker_*/Main.cpp` and
`AES_function.{h,cpp}`) and confirmed by reproducing a shipped release
byte-for-byte. `scripts/fs32k_cipher.py` is a direct port; the GUI tool is not
needed.

## Layout

```
offset 0x00000  ┌─────────────────────────────────────────┐
                │ ciphertext, 0x20000 bytes               │
offset 0x20000  ├─────────────────────────────────────────┤
                │ LE32 checksum, then the same LE32 again │
offset 0x20008  └─────────────────────────────────────────┘
```

Total `0x20008` = 131080 bytes.

## How it is built

The tool consumes the **`.bin`** (not the `.srec`) from `Debug/`, in 1024-byte
chunks:

```
read_cnt = len(image) // 1024 + 1
for each chunk:              # buffer zero-filled first, so the last
    buf = chunk + zeros      # partial chunk is zero-padded
    AES_Encrypt(buf, 1024)   # block cipher, 16 bytes at a time
    Encrypt(buf, 1024)       # nibble substitution over the whole buffer
    write(buf); checksum += sum(buf)

blank = Encrypt(AES_Encrypt(zeros(1024)))
17 x: write(blank); checksum += sum(blank)

write(uint32 checksum); write(uint32 checksum)
```

The payload size is therefore a *consequence* of the chunking, not a configured
constant: for a 112948-byte image, `111 * 1024 + 17 * 1024 = 0x20000`. A much
larger image would produce a larger `.04` — the script warns if the total stops
matching `image_size`.

The checksum sums the **encrypted** bytes and is truncated to 32 bits by C's
`uint32_t` arithmetic. `CAN_Checksum_Gen.exe` computes something different (the
sum of the *plaintext*); the two are unrelated, do not confuse them.

## The cipher is not stock AES

Three deviations, any one of which defeats a standard AES library:

1. **The round order is `SubBytes -> MixColumns -> ShiftRows -> AddRoundKey`.**
   FIPS-197 puts ShiftRows before MixColumns. The final round omits
   MixColumns, as usual.
2. **The key is stored pre-expanded** — `aes_key[240]`, i.e. 15 round keys of
   16 bytes, AES-256 shaped. There is no key schedule and no 16/24/32-byte key
   anywhere to find.
3. **A nibble-substitution pass follows**, applying a 4-bit permutation
   (`encode_table`, the inverse of the `decode_table` constant) to both nibbles
   of every byte.

`AES_init()` derives the forward tables by inverting the stored inverse ones:
`AES_Sbox`, `AES_ShiftRowTab` and `encode_table` are each the inverse
permutation of `aes_sbox_inv`, `aes_shift_row_table_inv` and `decode_table`.
The port does the same, so it stays correct if a vendor ships different tables.

Because each 16-byte block is transformed independently of its position, the
payload behaves like ECB: equal plaintext blocks give equal ciphertext blocks.
That is what makes the key-free check in `validate_04()` possible, and it is
visible in any `.04` as a long run of one repeated block covering the zero
padding.

## Key material

Everything the cipher needs is in the maker tool's `AES_function.h`: `aes_key`
(the 240-byte expanded round key), `aes_sbox_inv`, `aes_shift_row_table_inv`,
`aes_xtime` and `decode_table`. The parser reads all five by name, so a vendor
reissue is a file swap rather than a code change.

Projects do not normally ship that source, so the shared copy lives with the
skill at `keys/AES_function.h` and is used by default. A header found under the
project wins over it, and `cipher_header` in `release.json` overrides both. Each
run prints which one it used.

To confirm a new or changed header, regenerate a previous release with
`--verify-against <old .04>`; it must report byte-identical. Do that before
shipping anything built with replaced key material — a wrong key still produces
a plausible-looking file of exactly the right size, and nothing downstream would
notice until a unit failed to flash.

## Version encoding

Both `FW_VER` and `BL_VER` are 5 bytes:

| byte | meaning |
|---|---|
| 0-3 | numeric version parts, printed as decimal separated by `.` |
| 4 | `(class << 6) \| number` |

Class comes from group `A` of `parameter.ini`: `0=a`, `1=b`, `2=rc`, `3=r`.

```
5e 16 b9 02 41  ->  94.22.185.2  +  class 1 ('b'), number 1   ->  94.22.185.2b1
5e 02 01 01 ca  ->  94.2.1.1     +  class 3 ('r'), number 10  ->  94.2.1.1r10
```

`FW_VER` is an ordinary `const` in `main.c`, so the linker places it wherever it
likes — read its address from the ELF symbol table, never from a fixed offset.
`BL_VER` *is* at a fixed address (`ADDR_BL_VER`, `0x8000`) because the running
firmware reads it from there at startup.

## `parameter.ini`

Lines are `@<group>-<code>-<name>`. Per the file's own header the middle field
is a **decimal** code, and the literal `FF` marks the group's default entry —
which is how `@C-255-Universal` and `@C-FF-FS32K` coexist.

The `.04` name uses group `B`'s **default** (`V1.0`), not the app's own
`FW_EX_INFO` byte (`0x4A` → `C_BV1.0` here). That matches the GUI tool, whose
save dialog defaults to `0.0.0.0rc0-V1.0_withchecksum.04`.
