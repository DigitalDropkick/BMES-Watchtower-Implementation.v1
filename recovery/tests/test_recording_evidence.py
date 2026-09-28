import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from recovery.recording_evidence import decode, growth, timestamp, under


class RecordingEvidenceTests(unittest.TestCase):
    def clip(self, size, created=100, inode=(1, 1)):
        return {'size': size, 'created': created, 'inode': inode}

    def test_growth_and_rollover_count_actual_bytes(self):
        before = {1: self.clip(100)}
        after = {1: self.clip(150), 2: self.clip(70, created=115, inode=(1, 2))}
        self.assertEqual(growth(before, after, 110, 120), (120, 1, None))
        self.assertEqual(growth(before, before, 110, 120), (0, 0, None))

    def test_replaced_truncated_missing_and_unmeasured_files_are_unknown(self):
        before = {1: self.clip(100)}
        for after in [{1: self.clip(20)}, {1: self.clip(200, inode=(1, 3))}, {},
                      {1: self.clip(100), 2: self.clip(70, created=10)}]:
            self.assertIsNone(growth(before, after, 110, 120)[0])

    def test_local_path_traversal_and_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            with self.assertRaises(ValueError): under(p, '../escape')
            (p / 'link').symlink_to('/tmp')
            with self.assertRaises(ValueError): under(p, 'link')

    def test_dotnet_timestamp_conversion(self):
        self.assertEqual(timestamp(621355968010000000), 1)
        with self.assertRaises(ValueError): timestamp(True)

    def test_open_or_unfinalized_recording_is_not_playback_proof(self):
        clip = {'indexed_bytes': 0, 'size': 10, 'duration': 10, 'path': Path('/unused')}
        self.assertIsNone(decode(clip, 123)['playback_verified'])
        clip.update(indexed_bytes=10, inode=(1, 2))
        with patch('recovery.recording_evidence.recorder_writers', return_value={(1, 2)}):
            self.assertIsNone(decode(clip, 123)['playback_verified'])

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg required for synthetic decode integration')
    def test_actual_synthetic_video_decode_and_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'synthetic.mkv'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=64x64:rate=10',
                            '-t', '6', '-threads', '1', '-c:v', 'mpeg4', str(p)], check=True, capture_output=True)
            s = p.stat()
            clip = {'path': p, 'indexed_bytes': s.st_size, 'size': s.st_size, 'duration': 6,
                    'inode': (s.st_dev, s.st_ino), 'mtime_ns': s.st_mtime_ns, 'created': 100}
            with patch('recovery.recording_evidence.recorder_writers', return_value=set()):
                result = decode(clip, 123)
                self.assertTrue(result['playback_verified'])
                self.assertEqual(len(result['decoded_frames']), 3)
                self.assertNotIn(str(p), json.dumps(result))
                p.write_bytes(b'broken recording')
                clip['size'] = clip['indexed_bytes'] = p.stat().st_size
                self.assertFalse(decode(clip, 123)['playback_verified'])


if __name__ == '__main__': unittest.main()
