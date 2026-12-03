"""Lua determinism lint (P10). Token-based, stdlib only; works on any Lua 5.1 source (executor, compiled plan).

OpenRA runs the script in lockstep on every client, so every client must take identical decisions.
Rules (error unless noted):
  L001 pairs()/next()          iteration order of hash keys (esp. actor userdata keys) differs across machines -> use ipairs over arrays
  L002 math.random*            unsynced randomness (the sandbox removes it, but never rely on that)
  L003 Utils.Random*/Utils.Shuffle/Map.Random*  (warning) world RNG is sync-safe but seed-dependent: allowed only on purpose
  L004 os.* / DateTime.Current*/Now/Today  wall-clock; decisions must use DateTime.GameTime / ticks
  L005 io/require/dofile/loadfile/loadstring/load/package/debug/getfenv/setfenv/collectgarbage/gcinfo  host access / environment tricks
  L006 _G / _ENV / getmetatable/setmetatable/rawset-style global tricks (warning): hides iteration or ordering dependencies
  L007 table.sort (warning): result order of equal elements is implementation-defined; comparator must be total
  L008 syntax: unbalanced block/bracket, unterminated string/comment (the lint cannot vouch for the file)
Static limits: cannot see actor userdata used as table keys, or unordered data built by other means.
Suppress one finding with a comment on the same line:  -- lint:allow L001 reason
"""
import re
import sys

KEYWORD_OPEN = {"function", "if", "do", "repeat"}   # 'while'/'for' are closed via their 'do'
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class Finding(object):
    def __init__(self, severity, code, file, line, message):
        self.severity, self.code, self.file, self.line, self.message = severity, code, file, line, message

    def __str__(self):
        return "%s:%d: %s [%s] %s" % (self.file, self.line, self.severity, self.code, self.message)


def tokenize(src):
    """-> (tokens, comments, errors). token = (kind, text, line); kind in id|str|num|op. comments = {line: text}."""
    toks, comments, errs = [], {}, []
    i, n, line = 0, len(src), 1

    def long_bracket(pos):
        m = re.compile(r"\[(=*)\[").match(src, pos)
        if not m:
            return None
        close = "]" + m.group(1) + "]"
        end = src.find(close, m.end())
        return (m.end(), end, end + len(close)) if end >= 0 else (m.end(), -1, n)

    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
            i += 1
        elif c in " \t\r":
            i += 1
        elif src.startswith("--", i):
            lb = long_bracket(i + 2)
            if lb:
                body_start, body_end, nxt = lb
                if body_end < 0:
                    errs.append((line, "unterminated long comment"))
                comments[line] = comments.get(line, "") + " " + src[body_start:body_end if body_end >= 0 else n]
                line += src.count("\n", i, nxt)
                i = nxt
            else:
                j = src.find("\n", i)
                j = n if j < 0 else j
                comments[line] = comments.get(line, "") + " " + src[i + 2:j]
                i = j
        elif c in "\"'":
            j, start_line = i + 1, line
            while True:
                if j >= n or src[j] == "\n":
                    errs.append((start_line, "unterminated string"))
                    break
                if src[j] == "\\":
                    if j + 1 < n and src[j + 1] == "\n":
                        line += 1
                    j += 2
                    continue
                if src[j] == c:
                    j += 1
                    break
                j += 1
            toks.append(("str", src[i:j], start_line))
            i = j
        elif c == "[" and long_bracket(i):
            body_start, body_end, nxt = long_bracket(i)
            if body_end < 0:
                errs.append((line, "unterminated long string"))
            toks.append(("str", "[[...]]", line))
            line += src.count("\n", i, nxt)
            i = nxt
        elif c.isalpha() or c == "_":
            m = IDENT.match(src, i)
            toks.append(("id", m.group(0), line))
            i = m.end()
        elif c.isdigit() or (c == "." and i + 1 < n and src[i + 1].isdigit()):
            m = re.compile(r"0[xX][0-9a-fA-F]+|(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?").match(src, i)
            toks.append(("num", m.group(0), line))
            i = m.end()
        else:
            for op in ("...", "..", "==", "~=", "<=", ">="):
                if src.startswith(op, i):
                    toks.append(("op", op, line))
                    i += len(op)
                    break
            else:
                toks.append(("op", c, line))
                i += 1
    return toks, comments, errs


BANNED_CALLS = {"pairs": ("L001", "error", "pairs() iterates in unspecified order; use ipairs over an array"),
                "next": ("L001", "error", "next() exposes hash order; use ipairs over an array")}
BANNED_GLOBAL_ERR = {n: ("L005", "error", "'%s' gives host access or changes the environment" % n)
                     for n in ("require", "dofile", "loadfile", "loadstring", "load", "collectgarbage", "gcinfo", "getfenv", "setfenv", "io", "package", "debug")}
BANNED_GLOBAL_WARN = {n: ("L006", "warning", "'%s' can hide ordering/global-state dependencies" % n)
                      for n in ("_G", "_ENV", "setmetatable", "getmetatable", "rawset", "rawget")}
FIELD_RULES = {
    ("math", "random"): ("L002", "error", "math.random is unsynced randomness"),
    ("math", "randomseed"): ("L002", "error", "math.randomseed: unsynced randomness"),
    ("table", "sort"): ("L007", "warning", "table.sort: order of equal elements is implementation-defined; comparator must be a strict total order"),
    ("Utils", "Random"): ("L003", "warning", "world RNG: sync-safe but seed-dependent; keep only if intended"),
    ("Utils", "RandomInteger"): ("L003", "warning", "world RNG: sync-safe but seed-dependent; keep only if intended"),
    ("Utils", "Shuffle"): ("L003", "warning", "world RNG (shuffle): sync-safe but seed-dependent; keep only if intended"),
    ("Map", "RandomCell"): ("L003", "warning", "world RNG: sync-safe but seed-dependent; keep only if intended"),
    ("Map", "RandomEdgeCell"): ("L003", "warning", "world RNG: sync-safe but seed-dependent; keep only if intended"),
}
WALLCLOCK_DATETIME = re.compile(r"^(Current|Now|Today|UtcNow)")


def lint_source(src, filename="<string>"):
    toks, comments, errs = tokenize(src)
    out = []
    for line, msg in errs:
        out.append(Finding("error", "L008", filename, line, msg))

    def add(sev, code, line, msg):
        c = comments.get(line, "")
        m = re.search(r"lint:allow\s+((?:L\d{3}[\s,]*)+)", c)
        if m and code in re.findall(r"L\d{3}", m.group(1)):
            return
        out.append(Finding(sev, code, filename, line, msg))

    stack = []  # block openers for balance check
    brackets = []
    for idx, (kind, text, line) in enumerate(toks):
        prev = toks[idx - 1] if idx else None
        nxt = toks[idx + 1] if idx + 1 < len(toks) else None
        after_dot = prev is not None and prev[0] == "op" and prev[1] in (".", ":")
        if kind == "id":
            if not after_dot:
                if text in BANNED_CALLS and nxt is not None and nxt[1] == "(":
                    sev_code = BANNED_CALLS[text]
                    add(sev_code[1], sev_code[0], line, sev_code[2])
                elif text in BANNED_GLOBAL_ERR:
                    c = BANNED_GLOBAL_ERR[text]
                    add(c[1], c[0], line, c[2])
                elif text in BANNED_GLOBAL_WARN:
                    c = BANNED_GLOBAL_WARN[text]
                    add(c[1], c[0], line, c[2])
                elif text == "os":
                    add("error", "L004", line, "os.* is wall-clock/host access; use DateTime.GameTime")
                # field rules: ident . ident
                if nxt is not None and nxt[1] == "." and idx + 2 < len(toks) and toks[idx + 2][0] == "id":
                    field = toks[idx + 2][1]
                    if text == "DateTime" and WALLCLOCK_DATETIME.match(field):
                        add("error", "L004", line, "DateTime.%s is wall-clock; use DateTime.GameTime" % field)
                    rule = FIELD_RULES.get((text, field))
                    if rule:
                        add(rule[1], rule[0], line, rule[2])
            # block balance
            if text in ("function", "if", "do", "repeat") and not after_dot:
                if text == "do" and stack and stack[-1][0] == "loopdo":
                    stack[-1] = ("do", stack[-1][1])  # 'while/for ... do' pairs with this do
                else:
                    stack.append((text, line))
            elif text in ("while", "for") and not after_dot:
                stack.append(("loopdo", line))
            elif text in ("end", "until") and not after_dot:
                want = "repeat" if text == "until" else None
                if not stack:
                    add("error", "L008", line, "unexpected '%s'" % text)
                else:
                    top = stack.pop()[0]
                    if (want and top != want) or (not want and top == "repeat"):
                        add("error", "L008", line, "'%s' does not match open '%s'" % (text, top))
        elif kind == "op":
            if text in "([{":
                brackets.append((text, line))
            elif text in ")]}":
                if not brackets or "([{".index(brackets[-1][0]) != ")]}".index(text):
                    add("error", "L008", line, "unbalanced '%s'" % text)
                else:
                    brackets.pop()
    for what, line in stack:
        add("error", "L008", line, "unclosed '%s'" % ("while/for" if what == "loopdo" else what))
    for what, line in brackets:
        add("error", "L008", line, "unclosed '%s'" % what)
    out.sort(key=lambda f: (f.line, f.code))
    return out


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="lua_lint.py", description="Lua determinism lint. Exit 0 clean, 1 errors (or warnings with --strict), 2 IO error.")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--strict", action="store_true", help="warnings fail too")
    a = ap.parse_args(argv)
    bad = False
    for fn in a.files:
        try:
            with open(fn, encoding="utf-8", errors="replace") as f:
                src = f.read()
        except OSError as e:
            print("error: %s" % e)
            return 2
        for fd in lint_source(src, fn):
            print(fd)
            if fd.severity == "error" or a.strict:
                bad = True
    return 1 if bad else 0
