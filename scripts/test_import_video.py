"""Exercise URL validation, attribution, download and media validation with a local fixture."""
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from import_video import resolve_source, drive_download, download_file, check_public

class Response(io.BytesIO):
    def __init__(self, content, content_type="video/mp4"):
        super().__init__(content)
        self.headers={"Content-Type":content_type,"Content-Length":str(len(content))}

class Downloader:
    def __init__(self, content, content_type="video/mp4"):
        self.content=content
        self.content_type=content_type
    def open(self,request,timeout):
        return Response(self.content,self.content_type)

class ImportTests(unittest.TestCase):
    def test_drive(self):
        url="https://drive.google.com/file/d/ABCdef123456/view?usp=sharing"
        self.assertEqual(drive_download(url),"https://drive.usercontent.google.com/download?id=ABCdef123456&export=download")
    def test_social_source(self):
        for url in ("https://www.youtube.com/watch?v=123","https://www.instagram.com/reel/123/","https://www.tiktok.com/@creator/video/123","https://www.facebook.com/reel/123"):
            with self.assertRaises(ValueError):
                resolve_source(url,"","own","")
            data=resolve_source(url,"https://drive.google.com/file/d/ABCdef123456/view","cc_by","Creator, CC BY 4.0")
            self.assertIn("drive.usercontent.google.com",data["download"])
            self.assertEqual(data["source"],url)
    def test_rights(self):
        with self.assertRaises(ValueError):
            resolve_source("https://example.com/file.mp4","","unconfirmed","")
        with self.assertRaises(ValueError):
            resolve_source("https://example.com/file.mp4","","cc_by","")
        with self.assertRaises(ValueError):
            resolve_source("http://example.com/file.mp4","","own","")
    def test_private_host(self):
        with patch("import_video.socket.getaddrinfo",return_value=[(2,1,6,"",("127.0.0.1",443))]):
            with self.assertRaises(ValueError):
                check_public("https://example.com/file.mp4")
    def test_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            fixture=folder/"fixture.mp4"
            subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i","testsrc2=size=160x90:rate=10","-t","2","-c:v","libx264","-pix_fmt","yuv420p",str(fixture)],check=True)
            data=fixture.read_bytes()
            with patch("import_video.check_public"):
                result=download_file("https://example.com/video.mp4",folder/"imported.mp4",Downloader(data))
                self.assertEqual(result[0],len(data))
                self.assertAlmostEqual(result[1],2,places=1)
                self.assertEqual((folder/"imported.mp4").read_bytes(),data)
                with self.assertRaises(ValueError):
                    download_file("https://example.com/login",folder/"bad.mp4",Downloader(b"<html>login</html>","text/html"))
                self.assertFalse((folder/"bad.part").exists())

if __name__=="__main__":
    unittest.main()
