"""Best-effort call stack from the 6502 stack, plus cc65's C software stack.

JSR pushes the address of its own last byte, so a stack word ``w`` is a
return address when the byte at ``w - 2`` is ``$20`` (JSR). Data that merely
looks like one is rejected when the JSR target is not the function that the
frame above it is running (``fn_of``). Interrupt frames are not decoded.
"""
from __future__ import annotations


def build_callstack(regs: dict, stack_read, code_read, name_of, fn_of=None, items: int = 8,
                    line_of=None) -> list[dict]:
    """regs: pc, sp. stack_read(addr)->RAM byte (page 1), code_read(addr)->CPU-view byte.

    Returns frame 0 ``{pc, symbol}`` then one ``{return, call, symbol}`` per
    caller, innermost first (``symbol`` = the function containing the call).
    Extra keys: ``sp`` (stack address of the return word), ``line`` ("file:n").
    """
    fn_of = fn_of or (lambda a: None)
    pc = regs["pc"]
    f0 = {"pc": pc, "symbol": name_of(pc)}
    if line_of and line_of(pc):
        f0["line"] = line_of(pc)
    out = [f0]
    inner = fn_of(pc)
    i = (regs["sp"] & 0xFF) + 1
    while i < 0xFF and len(out) <= items:
        w = stack_read(0x100 + i) | stack_read(0x100 + i + 1) << 8
        call = (w - 2) & 0xFFFF
        if code_read(call) == 0x20:
            target = code_read(call + 1) | code_read(call + 2) << 8
            tf = fn_of(target)
            if inner is None or tf is None or tf == inner or target == pc:
                fr = {"return": (w + 1) & 0xFFFF, "call": call, "symbol": name_of(call),
                      "sp": 0x100 + i}
                if line_of and line_of(call):
                    fr["line"] = line_of(call)
                out.append(fr)
                inner = fn_of(call)
                i += 2
                continue
        i += 1
    return out


def c_stack(read_byte, sp_addr: int | None, dbg=None, pc: int = 0) -> dict | None:
    """cc65's software stack pointer (zero page ``sp``) and the locals at pc."""
    if sp_addr is None:
        return None
    csp = read_byte(sp_addr) | read_byte(sp_addr + 1) << 8
    res = {"sp": csp, "locals": []}
    if dbg is not None:
        for c in dbg.locals_at(pc):
            a = (csp + c.offs) & 0xFFFF
            res["locals"].append({"name": c.name, "offs": c.offs, "addr": a, "byte": read_byte(a),
                                  "word": read_byte(a) | read_byte(a + 1) << 8})
    return res
