"""Synthetic format coverage independent of existing real MOD files."""
import struct
import tempfile
import unittest
from pathlib import Path
from pack_reader import read_pack_layout, read_pack_index


def fixture(version=5, flags=3, wrapper=False, entries=(('text\\a.loc',b'abc',False),('db\\测试',b'defg',True)), dep=b'base.pack\0'):
    index=bytearray()
    for name,data,compressed in entries:
        index.extend(struct.pack('<I',len(data)))
        if flags & 0x40: index.extend(bytes(8 if version in (2,3) else 4))
        if version>=5: index.append(int(compressed))
        index.extend(name.encode()+b'\0')
    return ((b'MFH\0\0\0\0\0' if wrapper else b'')+f'PFH{version}'.encode()+struct.pack('<5I',flags,1 if dep else 0,len(dep),len(entries),len(index))+bytes(8 if version<4 else 4)+bytes(280 if version==6 else 20 if flags & 0x100 else 0)+dep+index+b''.join(data for _,data,_ in entries))

class PackDirectoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)/'测试 空格.pack'
    def put(self,b): self.path.write_bytes(b);return self.path
    def test_all_supported_layouts(self):
        for v in range(2,7):
            for flags in (3,0x43,0x103,0x143):
                for wrapper in (False,True):
                    with self.subTest(version=v,flags=flags,wrapper=wrapper):
                        blob=fixture(v,flags,wrapper);self.put(blob)
                        layout=read_pack_layout(self.path);self.assertEqual(layout.magic,f'PFH{v}'.encode());self.assertEqual(layout.file_count,2)
                        first,second=read_pack_index(self.path);self.assertEqual(blob[first.offset:first.offset+first.size],b'abc');self.assertEqual(blob[second.offset:second.offset+second.size],b'defg');self.assertEqual(second.name,'db\\测试');self.assertEqual(second.compressed,v>=5);self.assertEqual(self.path.read_bytes(),blob)
    def test_empty_pack(self): self.assertEqual(read_pack_index(self.put(fixture(entries=(),dep=b''))),[])
    def test_non_pack(self): self.assertEqual(read_pack_index(self.put(b'not a pack')),[])
    def test_truncated_header(self):
        self.put(b'PFH5\0');self.assertIsNone(read_pack_layout(self.path));self.assertRaises(ValueError,read_pack_index,self.path)
    def test_truncated_payload(self): self.assertRaises(ValueError,read_pack_index,self.put(fixture()[:-1]))
    def test_encrypted_index(self): self.assertRaises(ValueError,read_pack_index,self.put(fixture(flags=0x83)))
    def test_invalid_file_count(self):
        blob=bytearray(fixture());struct.pack_into('<I',blob,16,0xffffffff);self.assertRaises(ValueError,read_pack_index,self.put(blob))
    def test_oversized_index(self):
        blob=bytearray(fixture());struct.pack_into('<I',blob,20,0xffffffff);self.assertIsNone(read_pack_layout(self.put(blob)));self.assertRaises(ValueError,read_pack_index,self.path)
    def test_missing_name_terminator(self):
        blob=bytearray(fixture(entries=(('abc',b'x',False),),dep=b''));blob[28+5+3]=ord('x');self.assertRaises(ValueError,read_pack_index,self.put(blob))
    def test_empty_name(self): self.assertRaises(ValueError,read_pack_index,self.put(fixture(entries=(('',b'x',False),),dep=b'')))
    def test_index_trailing_bytes(self):
        blob=bytearray(fixture());struct.pack_into('<I',blob,16,1);self.assertRaises(ValueError,read_pack_index,self.put(blob))
