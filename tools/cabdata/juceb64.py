import sys
CH = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"
def dec(s):
    n, d = s.split(".", 1); n = int(n); out = bytearray(n); bit = 0
    for c in d:
        v = CH.index(c)
        for b in range(6):
            if bit >= n * 8: break
            if v >> b & 1: out[bit >> 3] |= 1 << (bit & 7)
            bit += 1
    return bytes(out)
def enc(b):
    n = len(b); out = []; bits = n * 8; i = 0
    while i < bits:
        v = 0
        for k in range(6):
            if i + k < bits and (b[(i + k) >> 3] >> ((i + k) & 7)) & 1: v |= 1 << k
        out.append(CH[v]); i += 6
    return f"{n}." + "".join(out)
if __name__ == "__main__":
    s = open(sys.argv[1]).read().strip(); b = dec(s); print(len(b)); print(b[:400])
    assert enc(b) == s, "roundtrip"
    print("roundtrip ok")
