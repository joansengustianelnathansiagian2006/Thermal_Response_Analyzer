"""Audit saved raw files without connecting to hardware."""
import sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from gui.protocol import parse_line, Framer

counts=Counter(); examples=[]
for path in Path(sys.argv[1]).glob('*.serial'):
    framer=Framer()
    with path.open('rb') as stream:
        while chunk:=stream.read(4096):
            for line in framer.feed(chunk):
                try:
                    packet=parse_line(line)
                    counts[packet.kind if packet else 'diagnostic']+=1
                except ValueError as exc:
                    counts[str(exc)]+=1
                    if len(examples)<12: examples.append((path.name,line,str(exc)))
    counts['overflow']+=framer.overflows
print(counts)
for example in examples: print(repr(example).encode('ascii','backslashreplace').decode())
