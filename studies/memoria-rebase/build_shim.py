"""Spike build shim: drop the two NATIVE ProjectReferences from Assembly-CSharp.csproj so the C# compiles alone."""
import re
from pathlib import Path

p = Path("C:/gd/FFIX/Memoria-spike/Assembly-CSharp/Assembly-CSharp.csproj")
b = p.read_bytes()
bom = b.startswith(b"\xef\xbb\xbf")
t = b.decode("utf-8-sig")
pat = re.compile(
    r'[ \t]*<ProjectReference Include="\.\.\\(?:FF9SpecialEffectPlugin\\FF9SpecialEffectPlugin\.csproj|SaXAudio\\SaXAudio\.vcxproj)">'
    r'.*?</ProjectReference>\r?\n', re.S)
t2, n = pat.subn("", t)
print("removed", n, "references; left:", re.findall(r'<ProjectReference Include="([^"]+)"', t2))
assert n == 2
p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + t2.encode("utf-8"))
