"""Synthetic local video plus rejection tests; no production footage or actions."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

from recovery.active_video import sample


class ActiveVideoTests(unittest.TestCase):
    def test_successful_exit_without_decoded_frames_is_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'segment.mkv';path.write_bytes(b'synthetic placeholder')
            st=path.stat();clip=dict(path=path,size=st.st_size,inode=(st.st_dev,st.st_ino),created=time.time()-20)
            def run(argv,**kwargs):
                text=json.dumps({'packets':[{'pts_time':'0','flags':'K_'}]}) if 'ffprobe' in argv[0] else 'frame=0\nprogress=end\n'
                return subprocess.CompletedProcess(argv,0,text,'')
            self.assertIsNone(sample(clip,runner=run))

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'local ffmpeg/ffprobe required')
    def test_real_synthetic_raw_mkv_with_delayed_keyframe_decodes_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'source.mkv';path=Path(tmp)/'segment.mkv'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=64x64:rate=10',
                '-t','14','-c:v','libx264','-threads','1','-g','100','-keyint_min','100',
                '-sc_threshold','0','-bf','0',str(source)],capture_output=True,check=True,timeout=15)
            # Starts with non-key packets; first usable keyframe is 8s into the
            # segment. Live Matroska omits its finished-file index/duration.
            subprocess.run(['ffmpeg','-v','error','-i',str(source),'-ss','2','-t','11','-c','copy',
                '-copyinkf','-avoid_negative_ts','make_zero','-live','1',str(path)],
                capture_output=True,check=True,timeout=15)
            before=hashlib.sha256(path.read_bytes()).hexdigest();st=path.stat()
            clip=dict(path=path,size=st.st_size,inode=(st.st_dev,st.st_ino),created=time.time()-20)
            calls=[]
            def run(argv,**kwargs):
                calls.append((argv,kwargs['timeout']))
                return subprocess.run(argv,**kwargs)
            result=sample(clip,runner=run)
            self.assertIsNotNone(result);self.assertEqual(result['sample_offset_seconds'],8)
            self.assertEqual(result['decoded_frames'],20);self.assertEqual(result['sample_seconds'],2)
            self.assertEqual(before,hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual([limit for _,limit in calls],[8,12])
            decode=calls[-1][0];self.assertGreater(decode.index('-ss'),decode.index('-i'))
            self.assertEqual(decode[decode.index('-threads')+1],'1')
