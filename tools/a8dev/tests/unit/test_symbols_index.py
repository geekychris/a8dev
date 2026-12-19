import random

from a8dev.symbols import Symbols


def brute(self, addr):
    def named(n):
        return not (n[:1] == "L" and n[1:].isalnum() and any(c.isdigit() for c in n[1:]) or "@" in n or n.startswith("__"))
    for pick in (named, lambda n: True):
        best = None
        for n, a in self.addr.items():
            if a > addr or addr - a > 0x1000 or not pick(n):
                continue
            if best is None or a > best[1] or (a == best[1] and n.startswith("_")):
                best = (n, a)
        if best:
            n, a = best
            return n if addr == a else f"{n}+0x{addr - a:x}"
    return None


def test_bisect_index_equals_brute_force():
    rnd = random.Random(7)
    s = Symbols()
    names = ["_main", "main", "L0012", "@loop", "__BSS_RUN__", "_foo", "foo", "bar", "L00AB", "x@y", "_a", "a"]
    for i in range(300):
        s.addr[f"{rnd.choice(names)}{i}"] = rnd.randrange(0x2000, 0x9000)
    for n in names:
        s.addr[n] = rnd.randrange(0x2000, 0x9000)
    s.addr["_dup"] = s.addr["dup"] = 0x4000          # same address: "_" name wins
    for a in list(range(0x1FF0, 0xA100, 37)) + list(s.addr.values()):
        assert s.name_of(a) == brute(s, a), hex(a)
    s.addr["_late"] = 0x4010                            # the index follows additions
    assert s.name_of(0x4010) == "_late"
