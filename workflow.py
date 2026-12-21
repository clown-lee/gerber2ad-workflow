"""Local AD19 recovery helpers. Python 3.10+."""
import csv
import re
import sys
from collections import Counter
from pathlib import Path


def extract(*layers):
    """KiCad absolute 4.6 mm, explicit XY flashes only."""
    result = []
    for layer in layers:
        data = layer.read_text(encoding="utf-8-sig")
        if "%FSLAX46Y46*%" not in data or "%MOMM*%" not in data:
            raise ValueError(f"{layer}: expected absolute 4.6 mm")
        aperture = ""
        ref = pin = net = ""
        for raw in data.splitlines():
            line = raw.strip()
            tag = re.fullmatch(r"(?:%|G04 #@! )TO\.([PNC]),(.*?)\*%?", line)
            if tag:
                key, value = tag.groups()
                if key == "P":
                    ref, pin = value.split(",")[:2]
                elif key == "N":
                    net = value
                else:
                    ref, pin = value, ""
            elif re.match(r"(?:%|G04 #@! )TD", line):
                ref = pin = net = ""
            elif re.fullmatch(r"D[1-9]\d+\*", line):
                aperture = line[:-1]
            elif "D03*" in line or line.endswith("D3*"):
                m = re.fullmatch(r"X(-?\d+)Y(-?\d+)D0?3\*", line)
                if not m or not aperture:
                    raise ValueError(f"Unsupported flash: {line}")
                x, y = (int(v) / 1e6 for v in m.groups())
                result.append((layer.name, aperture, x, y, ref, pin, net))
    if not result:
        raise ValueError("No explicit flashes")
    return result


def prepare(project, pcb, out):
    if not (project.is_file() and pcb.is_file() and
            project.suffix.lower() == ".prjpcb" and pcb.suffix.lower() == ".pcbdoc"):
        raise ValueError("Expected existing PrjPcb and PcbDoc")
    code = Path(__file__).with_name("readback.pas.in").read_text()
    paths = dict(PROJECT=project, PCB=pcb, BOARDLOG=out/"board.log", SCHLOG=out/"compile.log")
    for key, path in paths.items():
        value = str(path.resolve())
        if not value.isascii() or "@" in value:
            raise ValueError("Use ASCII paths without @")
        code = code.replace("@"+key+"@", value.replace("'", "''"))
    out.mkdir(parents=True, exist_ok=False)
    (out/"readback.pas").write_text(code, encoding="ascii")
    (out/"readback.PrjScr").write_text(
        "[Design]\nVersion=1.0\n[Document1]\nDocumentPath=readback.pas\n")


def audit(mapping, sch, pcb):
    with mapping.open(encoding="utf-8-sig", newline="") as f:
        pins = list(csv.DictReader(f))
    want, pads = {}, Counter()
    for p in pins:
        ref, pin, pad, net = (p[k] for k in ("ref","pin","pad","net"))
        pad = p.get("pcb_pad") or pin or pad
        if not ref or not pad or want.get((ref, pin), net) != net:
            raise ValueError(f"Missing ref/pad or conflicting pin: {ref}.{pin}")
        if pin:
            want[ref, pin] = net
        if net:
            pads[ref, pad, net] += 1
    lines = sch.read_text(encoding="utf-8-sig").splitlines()
    if not want or "error" in lines or not any(s.startswith("compiled ") for s in lines):
        raise ValueError("Incomplete schematic export")
    actual = {}
    for line in lines:
        if "|" in line:
            r, k, n = line.split("|")
            if (r, k) in actual:
                raise ValueError(f"Duplicate SCH pin {r}.{k}")
            actual[r, k] = n
    counts = Counter(actual.values())
    bad = [k for k,n in want.items() if k not in actual or
           (actual[k] != n if n else actual[k] and counts[actual[k]] != 1)]
    extra = actual.keys() - want.keys()
    board = pcb.read_text(encoding="utf-8-sig").splitlines()
    refs, ids, seen = set(), set(), Counter()
    total = 0
    for line in board:
        if line.startswith("PAD|"):
            _, r, k, n = line.split("|")
            seen[r,k,n] += 1
        elif "|" in line:
            uid, ref, pattern, size, *_ = line.split("|")
            if not uid or not pattern or uid in ids or ref in refs:
                raise ValueError(f"Invalid PCB identity {ref}")
            refs.add(ref)
            ids.add(uid)
            total += int(size)
    delta = refs ^ {p["ref"] for p in pins}
    if not board or board[-1] != f"count={len(refs)} pads={total}":
        raise ValueError("Incomplete PCB export")
    if bad or extra or delta or pads != seen:
        raise ValueError(f"SCH {bad[:10]} extra {sorted(extra)[:10]} refs {sorted(delta)[:10]} "
                         f"missing {(pads-seen).most_common(10)} unexpected {(seen-pads).most_common(10)}")
    print(f"PASS components={len(refs)} pins={len(want)} assigned_pads={seen.total()} "
          f"nets={len({k[2] for k in seen})}")


if __name__ == "__main__":
    args = list(map(Path, sys.argv[2:]))
    match sys.argv[1:2]:
        case ["extract"] if len(args) >= 2:
            rows = extract(*args[1:])
            with args[0].open("x", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f)
                writer.writerow("layer aperture x_mm y_mm ref pin net".split())
                writer.writerows(rows)
        case ["prepare"] if len(args) == 3:
            prepare(*args)
        case ["audit"] if len(args) == 3:
            audit(*args)
        case _:
            sys.exit("extract out.csv layer.gbr [...] | prepare project pcb new_dir | audit pins.csv compile.log board.log")

