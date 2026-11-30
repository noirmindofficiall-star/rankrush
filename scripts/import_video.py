"""Import public downloadable media with declared rights and provenance.

Social page links identify the original source. Import the actual file through a
download link provided by the platform or creator (including a public Drive file).
"""
import argparse
import ipaddress
import json
from pathlib import Path
import re
import socket
import subprocess
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

MAX_BYTES = 500 * 1024 * 1024
RIGHTS = {"own", "permission", "cc_by", "cc_by_sa", "cc0", "public_domain"}
SOCIAL = {"youtube.com":"YouTube", "youtu.be":"YouTube", "instagram.com":"Instagram",
          "tiktok.com":"TikTok", "facebook.com":"Facebook", "fb.watch":"Facebook", "fb.com":"Facebook"}

def parse_https(url):
    if not isinstance(url,str) or len(url)>4096 or any(c.isspace() for c in url):
        raise ValueError("Invalid URL")
    parsed=urlsplit(url)
    if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None,443):
        raise ValueError("Use a public HTTPS link without credentials or nonstandard port")
    return parsed

def platform(url):
    host=parse_https(url).hostname.lower().rstrip(".")
    if host in ("drive.google.com","drive.usercontent.google.com"):
        return "Google Drive"
    for domain,name in SOCIAL.items():
        if host==domain or host.endswith("."+domain):
            return name
    return "Direct media"

def drive_download(url):
    parsed=parse_https(url)
    if platform(url)!="Google Drive":
        return url
    query=parse_qs(parsed.query)
    match=re.match(r"/file/d/([A-Za-z0-9_-]+)(?:/|$)",parsed.path)
    file_id=match.group(1) if match else query.get("id",[""])[0]
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,150}",file_id):
        raise ValueError("Use a Google Drive link to one downloadable file")
    values={"id":file_id,"export":"download"}
    if query.get("resourcekey"):
        values["resourcekey"]=query["resourcekey"][0]
    return "https://drive.usercontent.google.com/download?"+urlencode(values)

def resolve_source(source, download_url, rights, credit):
    if rights not in RIGHTS:
        raise ValueError("Declare the right to edit and reuse the video before importing")
    if rights in ("permission","cc_by","cc_by_sa") and not credit.strip():
        raise ValueError("Provide the creator, permission or license details for attribution")
    name=platform(source)
    if download_url:
        if platform(download_url) in SOCIAL.values():
            raise ValueError("Download URL must refer to a downloadable file, not a social page")
        target=drive_download(download_url)
    elif name in SOCIAL.values():
        raise ValueError(f"{name} page link requires an authorized download URL. Export your own video or obtain the downloadable file from the rights holder, then share it via Drive.")
    else:
        target=drive_download(source)
    return {"source":source,"platform":name,"rightsDeclared":rights,"credit":credit.strip(),"download":target}

def check_public(url):
    parsed=parse_https(url)
    host=parsed.hostname
    addresses=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise ValueError("Download host must resolve to public IP addresses")

class PublicRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_public(newurl)
        if platform(newurl) in SOCIAL.values():
            raise ValueError("Redirected to a social page instead of a downloadable file")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def download_file(url, destination, opener=None):
    check_public(url)
    if platform(url) in SOCIAL.values():
        raise ValueError("Provide a public downloadable file")
    opener=opener or build_opener(ProxyHandler({}),PublicRedirect())
    part=destination.with_suffix(".part")
    total=0
    try:
        request=Request(url,headers={"User-Agent":"RankRush-Public-Media/1.0","Accept":"video/*,application/octet-stream"})
        with opener.open(request,timeout=90) as response:
            content_type=response.headers.get("Content-Type","").lower()
            if "text/html" in content_type or "application/json" in content_type:
                raise ValueError("The link returned a page, login or download confirmation. Provide a directly downloadable public file.")
            length=response.headers.get("Content-Length")
            if length and int(length)>MAX_BYTES:
                raise ValueError("Download exceeds 500 MB limit")
            destination.parent.mkdir(parents=True,exist_ok=True)
            with part.open("wb") as out:
                while True:
                    block=response.read(1024*1024)
                    if not block:
                        break
                    total+=len(block)
                    if total>MAX_BYTES:
                        raise ValueError("Download exceeds 500 MB limit")
                    out.write(block)
        with part.open("rb") as stream:
            header=stream.read(32)
        if not (header[4:8] in (b"ftyp",b"moov",b"mdat",b"free",b"wide") or header.startswith(b"\x1a\x45\xdf\xa3")):
            raise ValueError("Expected a local MP4, MOV, MKV or WebM media container")
        result=subprocess.run(["ffprobe","-v","error","-protocol_whitelist","file,pipe","-show_entries","stream=codec_type:format=duration","-of","json",str(part)],capture_output=True,text=True,check=True,timeout=30)
        probe=json.loads(result.stdout)
        duration=float(probe["format"]["duration"])
        if not 0<duration<=1800 or not any(s["codec_type"]=="video" for s in probe.get("streams",[])):
            raise ValueError("Import must contain a video of up to 30 minutes")
        part.replace(destination)
        return total,duration
    finally:
        part.unlink(missing_ok=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",required=True)
    parser.add_argument("--download-url",default="")
    parser.add_argument("--rights",required=True)
    parser.add_argument("--credit",default="")
    parser.add_argument("--output",type=Path,default=Path("source-artifact/video.mp4"))
    args=parser.parse_args()
    metadata=resolve_source(args.source,args.download_url,args.rights,args.credit)
    size,duration=download_file(metadata.pop("download"),args.output)
    metadata.update(bytes=size,durationSeconds=duration,notice="Declared by operator; rights have not been independently verified.")
    folder=args.output.parent
    (folder/"source-provenance.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding="utf-8")
    share_alike="\nDerivative must retain the original ShareAlike license." if metadata["rightsDeclared"]=="cc_by_sa" else ""
    (folder/"publication.txt").write_text(f'Original source: {metadata["source"]}\nRights declared: {metadata["rightsDeclared"]}\n{metadata["credit"]}\nEdited as short excerpts.'+share_alike,encoding="utf-8")
    print(f'Imported {metadata["platform"]} source: {duration:.1f}s, {size} bytes')

if __name__=="__main__":
    main()
