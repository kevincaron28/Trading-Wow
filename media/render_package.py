"""Render the exact validated episode rather than refetching a changing alert snapshot."""
import pathlib, json, hashlib, sys
from render import render
source,out=map(pathlib.Path,sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
ep=json.loads((source/'episode.json').read_text())
md=json.loads((source/'publication.json').read_text())
capture=next(pathlib.Path('media-capture').glob('*.png'),None)
if capture:ep['capture']=str(capture.resolve())
video=out/(ep['filename']+'.mp4');md['render']=render(ep,video)
md['sha256']=hashlib.sha256(video.read_bytes()).hexdigest()
ep.pop('capture',None)
(out/'episode.json').write_text(json.dumps(ep,indent=2,ensure_ascii=False))
(out/'publication.json').write_text(json.dumps(md,indent=2,ensure_ascii=False))
