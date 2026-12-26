"""Writes the installer description (WiX) for every file in a folder."""
import hashlib
import sys
import uuid
from pathlib import Path
from xml.sax.saxutils import quoteattr as q

files, ico, version = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
NS = uuid.UUID("6f0b1c52-6b0e-4a57-9d0c-3f1f5f1c7a10")  # fixed, so that updates replace older versions
NAME = "Chat Backup for iPhone"
ids = []


def ident(kind, rel):
    return kind + hashlib.sha1(rel.encode()).hexdigest()[:20]


def tree(folder, pad):
    out = []
    for p in sorted(folder.iterdir()):
        rel = p.relative_to(files).as_posix()
        if p.is_dir():
            out += [f'{pad}<Directory Id="{ident("d", rel)}" Name={q(p.name)}>', *tree(p, pad + " "), f"{pad}</Directory>"]
        else:
            c = ident("c", rel)
            ids.append(c)
            fid = "MainExe" if rel == "Chat Backup.exe" else ident("f", rel)
            out.append(f'{pad}<Component Id="{c}" Guid="{uuid.uuid5(NS, rel)}" Win64="yes">'
                       f'<File Id="{fid}" Name={q(p.name)} Source={q(str(p))} KeyPath="yes"/></Component>')
    return out


body = "\n".join(tree(files, "     "))


def shortcut(where, extra=""):
    c = f"Shortcut{where}"
    ids.append(c)
    return (f'<Component Id="{c}" Guid="{uuid.uuid5(NS, c)}" Win64="yes">'
            f'<Shortcut Id="{c}Link" Name="{NAME}" Target="[INSTALLDIR]Chat Backup.exe" WorkingDirectory="INSTALLDIR" Icon="app.ico" IconIndex="0"/>'
            f'<RegistryValue Root="HKCU" Key="Software\\ChatBackup" Name="{where}" Type="integer" Value="1" KeyPath="yes"/></Component>')


menu, desk = shortcut("Menu"), shortcut("Desktop")
refs = "\n".join(f'   <ComponentRef Id="{c}"/>' for c in ids)
print(f'''<?xml version="1.0" encoding="utf-8"?>
<Wix xmlns="http://schemas.microsoft.com/wix/2006/wi">
 <Product Id="{uuid.uuid5(NS, "product" + version)}" Name="{NAME}" Language="1033" Codepage="1252" Version="{version}" Manufacturer="Chat Backup" UpgradeCode="{uuid.uuid5(NS, "upgrade")}">
  <Package InstallerVersion="500" Compressed="yes" InstallScope="perMachine" Description="{NAME}" Manufacturer="Chat Backup"/>
  <MajorUpgrade DowngradeErrorMessage="A newer version is already installed."/>
  <Media Id="1" Cabinet="app.cab" EmbedCab="yes"/>
  <Icon Id="app.ico" SourceFile={q(ico)}/>
  <Property Id="ARPPRODUCTICON" Value="app.ico"/>
  <Directory Id="TARGETDIR" Name="SourceDir">
   <Directory Id="ProgramFiles64Folder">
    <Directory Id="INSTALLDIR" Name="{NAME}">
{body}
    </Directory>
   </Directory>
   <Directory Id="ProgramMenuFolder">{menu}</Directory>
   <Directory Id="DesktopFolder">{desk}</Directory>
  </Directory>
  <Feature Id="Main" Title="{NAME}" Level="1">
{refs}
  </Feature>
  UI_HERE
 </Product>
</Wix>'''.replace("UI_HERE", '<UIRef Id="WixUI_Minimal"/>'))
