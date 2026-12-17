"""Kirjoittaa PyInstallerin --version-file -tiedoston (Windows-exen versioresurssi).

Kaytto: python make_version_info.py <versio> <tulostiedosto>
Kutsutaan build_app.bat:sta; versio tulee sen VERSION-muuttujasta.
"""
import sys


def main() -> int:
    version, out_path = sys.argv[1], sys.argv[2]
    parts = [int(p) for p in version.split(".")][:4]
    parts += [0] * (4 - len(parts))
    tup = ", ".join(str(p) for p in parts)
    text = f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({tup}),
    prodvers=({tup}),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0',
        [StringStruct('CompanyName', 'BluexDEV'),
         StringStruct('FileDescription', 'One Voice Royale'),
         StringStruct('FileVersion', '{version}'),
         StringStruct('InternalName', 'One Voice Royale'),
         StringStruct('OriginalFilename', 'One Voice Royale.exe'),
         StringStruct('ProductName', 'One Voice Royale'),
         StringStruct('ProductVersion', '{version}')])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
