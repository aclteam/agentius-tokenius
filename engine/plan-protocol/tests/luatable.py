"""Minimal parser for the Lua table-constructor subset the compiler emits (tests only).
Independent of the compiler: proves the output is well-formed Lua data and lets tests compare against the plan."""
import re

TOK = re.compile(r'\s*(?:(--[^\n]*)|("(?:[^"\\]|\\.)*")|(-?\d+\.?\d*(?:[eE][+-]?\d+)?)|([A-Za-z_][A-Za-z0-9_]*)|(.))', re.S)


def _unescape(s):
    out, i = [], 1
    while i < len(s) - 1:
        c = s[i]
        if c != "\\":
            out.append(ord(c).to_bytes(1, "big") if ord(c) < 128 else c.encode("utf-8"))
            i += 1
            continue
        i += 1
        c = s[i]
        if c.isdigit():
            j = i
            while j < len(s) - 1 and j < i + 3 and s[j].isdigit():
                j += 1
            out.append(bytes([int(s[i:j])]))
            i = j
        else:
            out.append({"n": b"\n", "\\": b"\\", '"': b'"'}[c])
            i += 1
    return b"".join(out).decode("utf-8")


def tokens(src):
    pos, out = 0, []
    while pos < len(src):
        m = TOK.match(src, pos)
        if not m or m.end() == pos:
            break
        pos = m.end()
        comment, string, num, ident, other = m.groups()
        if comment:
            continue
        if string:
            out.append(("str", _unescape(string)))
        elif num:
            out.append(("num", float(num) if re.search(r"[.eE]", num) else int(num)))
        elif ident:
            out.append(("id", ident))
        elif other and not other.isspace():
            out.append(("op", other))
    return out


class P(object):
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else (None, None)

    def eat(self, kind=None, text=None):
        tok = self.t[self.i]
        if (kind and tok[0] != kind) or (text is not None and tok[1] != text):
            raise ValueError("expected %s %r, got %r at token %d" % (kind, text, tok, self.i))
        self.i += 1
        return tok

    def value(self):
        k, v = self.peek()
        if k in ("str", "num"):
            self.i += 1
            return v
        if k == "id" and v in ("true", "false"):
            self.i += 1
            return v == "true"
        if (k, v) == ("op", "{"):
            return self.table()
        raise ValueError("bad value %r" % ((k, v),))

    def table(self):
        self.eat("op", "{")
        arr, obj = [], {}
        while self.peek() != ("op", "}"):
            if self.peek() == ("op", "["):
                self.eat()
                key = self.eat("str")[1]
                self.eat("op", "]")
                self.eat("op", "=")
                obj[key] = self.value()
            elif self.peek()[0] == "id" and self.peek(1) == ("op", "="):
                key = self.eat("id")[1]
                self.eat()
                obj[key] = self.value()
            else:
                arr.append(self.value())
            if self.peek() in (("op", ","), ("op", ";")):
                self.eat()
        self.eat("op", "}")
        if arr and obj:
            raise ValueError("mixed table")
        return arr if arr or not obj else obj


def parse_plan(src):
    p = P(tokens(src))
    p.eat("id", "PLAN")
    p.eat("op", "=")
    v = p.value()
    if p.i != len(p.t):
        raise ValueError("trailing tokens")
    return v
