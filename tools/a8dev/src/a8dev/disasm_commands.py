"""Session commands for the disassembler: ``memdump`` and ``coverage`` (see docs/DISASSEMBLER.md)."""
from __future__ import annotations

import base64
from pathlib import Path

from .emu import EmulatorError


def _project_of(program: str | None) -> str | None:
    if not program:
        return None
    p = Path(program)
    if p.suffix == ".xex" and p.parent.name == "build" and (p.parent.parent / "Makefile").exists():
        return p.parent.parent.name
    return None


class CoverageState:
    def __init__(self):
        self.on = False


def commands(sess) -> dict:
    e = sess.emu
    st = sess.coverage = getattr(sess, "coverage", None) or CoverageState()

    def memdump(space="ram"):
        """The 64K address space as the CPU sees it (space=cpu: hardware registers read without side effects)
        or the RAM under the ROMs (space=ram). base64."""
        if space not in ("ram", "cpu"):
            raise ValueError("space is ram or cpu")
        buf = bytearray()
        for a in range(0, 0x10000, 0x1000):
            buf += e.read_mem(a, 0x1000, space=space)
        return {"ram": base64.b64encode(bytes(buf)).decode(), "size": len(buf), "space": space,
                "program": e.program, "project": _project_of(e.program)}

    def coverage(action="status", frames=300, keep=False):
        if action not in ("status", "start", "stop", "take", "clear", "capture"):
            raise ValueError("action is capture|start|stop|take|clear|status")
        if action == "status":
            r = e.cov_enable(st.on, False) if st.on else {"on": False, "count": None}
            return {"on": st.on, "count": r["count"]}
        if action in ("start", "clear"):
            r = e.cov_enable(True if action == "start" else st.on, clear=True)
            st.on = r["on"]
            return {"on": st.on, "count": r["count"]}
        if action == "stop":
            r = e.cov_enable(False)
            st.on = False
            return {"on": False, "count": r["count"]}
        if action == "capture":
            e.cov_enable(True, clear=True)
            st.on = True
            try:
                e.run(int(frames))
            finally:
                pass
        if not st.on and action == "take":
            raise EmulatorError("coverage is off: start it (or use capture)")
        pcs = sorted(e.cov_get())
        out = {"count": len(pcs), "pcs": pcs if not keep else None, "on": st.on, "frames": int(frames)
               if action == "capture" else None}
        if action == "capture":
            e.cov_enable(False)
            st.on = False
            out["on"] = False
        if keep:
            from . import disasm
            proj = _project_of(e.program)
            if not proj:
                raise EmulatorError("keep=true needs a project program (projects/<p>/build/<p>.xex)")
            img = disasm.Image.from_project(proj)
            p = disasm.save_coverage(img, disasm.Coverage(pcs))
            out["saved"] = str(p)
        return out

    return {
        "memdump": (memdump, "memdump(space=ram|cpu): the 64K address space, base64 (ram = under the ROMs)"),
        "coverage": (coverage, "coverage(action=capture|start|stop|take|clear|status, frames=300, keep=false): "
                               "executed instruction addresses (needs an emulator with cov); keep=true merges "
                               "them into the project's disassembler coverage"),
    }
