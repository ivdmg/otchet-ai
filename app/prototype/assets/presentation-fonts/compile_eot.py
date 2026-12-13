"""Build-time uncompressed EOT 2.1 wrappers for PPTX font parts.

Primary specifications:
https://www.w3.org/submissions/EOT/ (Microsoft EOT submission, section 3.2)
https://learn.microsoft.com/en-us/openspecs/office_standards/ms-oe376/1663dabc-5d98-463f-889e-bcd9b77c3d34

All bundled fonts use SIL OFL 1.1 and OS/2 fsType=0. Full TTFs are preserved,
without subsetting/compression/encryption. fontTools is build-time only.
"""
from pathlib import Path
import struct
import io
from fontTools.ttLib import TTFont

ROOT=Path(__file__).parent
PANOSE=('bFamilyType','bSerifStyle','bWeight','bProportion','bContrast',
        'bStrokeVariation','bArmStyle','bLetterForm','bMidline','bXHeight')

def eot_bytes(data):
    font=TTFont(io.BytesIO(data))
    os2=font['OS/2']
    if os2.fsType!=0:
        raise ValueError('This build tool only embeds installable/editable OFL fonts (fsType=0)')
    if 'fvar' in font:raise ValueError('Static fonts required')
    def name(name_id):
        choices=[n for n in font['name'].names if n.nameID==name_id]
        preferred=next((n for n in choices if n.platformID==3 and n.langID==0x409),None)
        if preferred is None:preferred=next((n for n in choices if n.platformID==1 and n.langID==0),None)
        text=preferred.toUnicode() if preferred else font['name'].getDebugName(name_id)
        if not text:raise ValueError(f'Font name {name_id} missing')
        return text.encode('utf-16le')
    # Fixed prefix through Padding1, 82 bytes, all little-endian.
    header=bytearray(struct.pack('<IIII',0,len(data),0x00020001,0))
    header.extend(bytes(getattr(os2.panose,k) for k in PANOSE))
    header.extend(struct.pack('<BBIHH',1,int(bool(os2.fsSelection&1)),os2.usWeightClass,os2.fsType,0x504C))
    header.extend(struct.pack('<6I',*(getattr(os2,f'ulUnicodeRange{i}') for i in range(1,5)),
                              getattr(os2,'ulCodePageRange1',0),getattr(os2,'ulCodePageRange2',0)))
    header.extend(struct.pack('<5IH',font['head'].checkSumAdjustment,0,0,0,0,0))
    assert len(header)==82
    for name_id in (1,2,5,4):
        value=name(name_id)
        header.extend(struct.pack('<H',len(value)))
        header.extend(value)
        header.extend(struct.pack('<H',0))
    header.extend(struct.pack('<H',0))  # RootStringSize=0; SIL OFL permits unrestricted embedding.
    struct.pack_into('<I',header,0,len(header)+len(data))
    result=bytes(header)+data
    validate_eot(result,data)
    return result

def validate_eot(eot,original):
    size,data_size,version,flags=struct.unpack_from('<4I',eot)
    assert size==len(eot) and data_size==len(original) and version==0x00020001 and flags==0
    assert struct.unpack_from('<H',eot,34)[0]==0x504C
    cursor=82
    for _ in range(4):
        length=struct.unpack_from('<H',eot,cursor)[0];cursor+=2
        assert length and length%2==0
        eot[cursor:cursor+length].decode('utf-16le');cursor+=length
        assert eot[cursor:cursor+2]==b'\0\0';cursor+=2
    root_size=struct.unpack_from('<H',eot,cursor)[0];cursor+=2
    assert root_size==0
    assert eot[cursor:]==original
    assert eot[-data_size:]==original
    TTFont(io.BytesIO(eot[cursor:]))

if __name__=='__main__':
    for path in sorted(ROOT.glob('*.ttf')):
        data=path.read_bytes()
        output=eot_bytes(data)
        path.with_suffix('.eot').write_bytes(output)
        print(path.with_suffix('.eot').name,len(output),'bytes; EOT+TTF verified')
