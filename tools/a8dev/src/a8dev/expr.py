"""Tiny expression evaluator for watches and breakpoint conditions (no eval).

    a == 3 && byte(score) > 10      word(_ptr) + 2      *$D020      pc >= main
    fz && !fc                       x != 0 || y != 0    sp < $F0

Numbers: 123, $FF, 0xFF. Registers: a x y sp pc p. Flags: fn fv fb fd fi fz fc.
Names: program symbols (C names with or without the leading underscore).
Functions: byte(e), word(e); unary ``*e`` is a byte read. Everything is an int;
comparisons and logical operators give 0/1.
"""
from __future__ import annotations

import re


class ExprError(ValueError):
    pass


_TOK = re.compile(r"\s*(?:(\$[0-9A-Fa-f]+|0[xX][0-9A-Fa-f]+|\d+)|([A-Za-z_@.][\w@.:]*)"
                  r"|(<<|>>|<=|>=|==|!=|&&|\|\||[-+*/%&|^~!<>(),]))")
_FLAGS = {"fn": 0x80, "fv": 0x40, "fb": 0x10, "fd": 0x08, "fi": 0x04, "fz": 0x02, "fc": 0x01}
_REGS = ("a", "x", "y", "sp", "pc", "p")
_BIN = [("||",), ("&&",), ("|",), ("^",), ("&",), ("==", "!="), ("<", ">", "<=", ">="),
        ("<<", ">>"), ("+", "-"), ("*", "/", "%")]


def _tokens(s: str):
    out, i = [], 0
    s = s.strip()
    while i < len(s):
        m = _TOK.match(s, i)
        if not m or m.end() == i:
            raise ExprError(f"syntax error at {s[i:i + 8]!r}")
        i = m.end()
        if m.group(1):
            t = m.group(1)
            out.append(("num", int(t[1:], 16) if t[0] == "$" else int(t, 0)))
        elif m.group(2):
            out.append(("id", m.group(2)))
        else:
            out.append(("op", m.group(3)))
        while i < len(s) and s[i].isspace():
            i += 1
    return out


class Context:
    """regs: dict pc a x y sp p; read(addr)->byte; resolve(name)->int (raise on unknown)."""

    def __init__(self, regs: dict, read, resolve):
        self.regs, self.read, self.resolve = regs, read, resolve


def evaluate(expr: str, ctx: Context) -> int:
    toks = _tokens(expr)
    if not toks:
        raise ExprError("empty expression")
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else (None, None)

    def take():
        t = peek()
        pos[0] += 1
        return t

    def want(op):
        if take() != ("op", op):
            raise ExprError(f"expected {op!r}")

    def binary(level):
        if level == len(_BIN):
            return unary()
        v = binary(level + 1)
        while peek()[0] == "op" and peek()[1] in _BIN[level]:
            op = take()[1]
            r = binary(level + 1)
            v = _apply(op, v, r)
        return v

    def unary():
        k, v = peek()
        if k == "op" and v in ("-", "!", "~", "*"):
            take()
            x = unary()
            if v == "-":
                return -x
            if v == "!":
                return int(not x)
            if v == "~":
                return ~x & 0xFFFF
            return ctx.read(x & 0xFFFF)
        return primary()

    def primary():
        k, v = take()
        if k == "num":
            return v
        if k == "op" and v == "(":
            x = binary(0)
            want(")")
            return x
        if k == "id":
            if peek() == ("op", "("):
                take()
                a = binary(0)
                want(")")
                if v == "byte":
                    return ctx.read(a & 0xFFFF)
                if v == "word":
                    return ctx.read(a & 0xFFFF) | ctx.read((a + 1) & 0xFFFF) << 8
                raise ExprError(f"unknown function {v!r}")
            low = v.lower()
            if low in _REGS:
                return ctx.regs[low]
            if low in _FLAGS:
                return int(bool(ctx.regs["p"] & _FLAGS[low]))
            try:
                return ctx.resolve(v)
            except Exception:
                raise ExprError(f"unknown symbol {v!r}") from None
        raise ExprError("unexpected end of expression" if k is None else f"unexpected {v!r}")

    val = binary(0)
    if pos[0] != len(toks):
        raise ExprError(f"unexpected {toks[pos[0]][1]!r}")
    return val


def _apply(op, a, b):
    if op == "||":
        return int(bool(a or b))
    if op == "&&":
        return int(bool(a and b))
    if op in ("/", "%") and b == 0:
        raise ExprError("division by zero")
    return {"|": lambda: a | b, "^": lambda: a ^ b, "&": lambda: a & b, "==": lambda: int(a == b),
            "!=": lambda: int(a != b), "<": lambda: int(a < b), ">": lambda: int(a > b),
            "<=": lambda: int(a <= b), ">=": lambda: int(a >= b), "<<": lambda: a << b,
            ">>": lambda: a >> b, "+": lambda: a + b, "-": lambda: a - b,
            "*": lambda: a * b, "/": lambda: a // b, "%": lambda: a % b}[op]()
