#!/usr/bin/env python3
"""Read .orarep files and diff two of them frame by frame (orders + sync packets). Seeded by the S8 spike tool.

Frame 0 (handshake/lobby: GameUid, timestamps, auth) is skipped: it differs between any two runs.
usage: python3 -I replay.py A.orarep B.orarep      (exit 0 identical, 1 different or unreadable)"""
import re
import struct
import sys
from collections import defaultdict

SYNC_PACKET_LEN, SYNC_PACKET_TYPE = 17, 0x65


class Replay:
    def __init__(self, path):
        with open(path, "rb") as f:
            b = f.read()
        # A finalized replay ends with a metadata block; a killed game has none.
        if len(b) < 8 or struct.unpack("<i", b[-4:])[0] != -2:
            raise ValueError("%s: replay has no metadata (not finalized)" % path)
        n = struct.unpack("<i", b[-8:-4])[0]
        self.meta = b[-8 - n:-8].decode("utf-8", "replace")
        end = len(b) - (20 + n)
        self.frames = defaultdict(list)
        i = 0
        while i + 8 <= end:
            client, length = struct.unpack("<ii", b[i:i + 8])
            data = b[i + 8:i + 8 + length]
            i += 8 + length
            if length >= 4:
                frame = struct.unpack("<i", data[:4])[0]
                if frame > 0:
                    self.frames[frame].append((client, data))
        self.final_tick = int(self.field("FinalGameTick"))
        self.map_uid = self.field("MapUid")

    def field(self, name):
        m = re.search(r"^\s*%s: (.*)$" % name, self.meta, re.M)
        if not m:
            raise ValueError("replay metadata has no " + name)
        return m.group(1).strip()


def diff(path_a, path_b):
    """Return a dict describing the comparison; 'identical' is True only when every frame matches."""
    a, b = Replay(path_a), Replay(path_b)
    # 3 ticks per net frame: later frames are orders still in flight when the game ended.
    last = min(a.final_tick, b.final_tick) // 3
    differing = [f for f in range(1, last + 1) if sorted(a.frames.get(f, [])) != sorted(b.frames.get(f, []))]
    syncs = sum(1 for f in range(1, last + 1) for _, d in a.frames.get(f, [])
                if len(d) == SYNC_PACKET_LEN and d[4] == SYNC_PACKET_TYPE)
    return {
        "final_tick": [a.final_tick, b.final_tick], "map_uid": [a.map_uid, b.map_uid],
        "frames": last, "sync_packets": syncs, "differing": len(differing),
        "first_differing": differing[0] if differing else None,
        "identical": not differing and a.final_tick == b.final_tick and a.map_uid == b.map_uid and syncs > 0,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    r = diff(sys.argv[1], sys.argv[2])
    print(r)
    sys.exit(0 if r["identical"] else 1)
