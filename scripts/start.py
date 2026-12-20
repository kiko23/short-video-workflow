"""Local utilities. Run from the extracted folder. No uploads or network calls."""
import argparse,csv,json,math,shutil,statistics,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def rank(src):
    with open(src,encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    if not rows or not {'title','views'}<=rows[0].keys():sys.exit('Use a CSV with title,views columns.')
    for row in rows:
        row['views']=int(row['views'].replace(',',''))
        if row['views']<0:sys.exit('Negative views are invalid.')
    mid=statistics.median(row['views'] for row in rows)
    if not mid:sys.exit('Median is zero. Use a comparable batch with enough nonzero counts.')
    print(f'{len(rows)} posts. Median {mid:g} views.')
    for row in sorted(rows,key=lambda r:-r['views']):
        lift=row['views']/mid
        print(f"{lift:6.2f}x  {row['title']}  {row.get('url','')}")
def assemble(folder,out):
    folder=Path(folder).resolve()
    shots=json.loads((folder/'shots.json').read_text(encoding='utf8'))
    if not shots:sys.exit('No shots.')
    out=Path(out).resolve()
    if out.suffix.lower()!='.mp4' or out.exists() or out.with_suffix('.srt').exists():sys.exit('Choose a new .mp4 name with no existing .srt file.')
    cmd=['ffmpeg','-nostdin','-v','error','-n']
    fx=[];frames=0;subs=[]
    def stamp(n):
        ms=round(n*1000/30)
        return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
    for i,item in enumerate(shots):
        p=(folder/item['file']).resolve()
        if folder not in p.parents or not p.is_file():sys.exit('Each shot must be a file inside the shot folder.')
        n=round(float(item['seconds'])*30)
        if not 1<=n<=18000:sys.exit('Each shot must be between 1 frame and 10 minutes.')
        if p.suffix.lower() in {'.png','.jpg','.jpeg','.webp'}:cmd+=['-loop','1','-framerate','30']
        cmd+=['-i',str(p)]
        fx.append(f'[{i}:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x111111,setsar=1,fps=30,format=yuv420p,tpad=stop_mode=clone:stop_duration={n/30:.6f},trim=end_frame={n},setpts=PTS-STARTPTS[v{i}]')
        if item.get('caption'):subs.append(f"{len(subs)+1}\n{stamp(frames)} --> {stamp(frames+n)}\n{item['caption']}\n")
        frames+=n
    fx.append(''.join(f'[v{i}]' for i in range(len(shots)))+f'concat=n={len(shots)}:v=1:a=0[v]')
    voice=next((folder/('voice'+s) for s in ['.wav','.mp3','.m4a'] if (folder/('voice'+s)).is_file()),None)
    if voice:
        length=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(voice)]))
        if length>frames/30+.001:sys.exit('Voice is longer than the shots. Extend the final shot to keep the full sentence.')
        cmd+=['-i',str(voice),'-map',f'{len(shots)}:a:0','-c:a','aac','-af','apad','-shortest']
    else:cmd+=['-an']
    subprocess.run(cmd+['-filter_complex',';'.join(fx),'-map','[v]','-c:v','libx264','-preset','fast','-crf','19','-movflags','+faststart',str(out)],check=True)
    if subs:out.with_suffix('.srt').write_text('\n'.join(subs),encoding='utf8')
    print(f'{out.name}: {frames} frames. Voice: {bool(voice)}. Check caption timing before export.')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest='cmd',required=True)
    sub.add_parser('check')
    sub.add_parser('rank').add_argument('csv')
    render=sub.add_parser('assemble');render.add_argument('folder');render.add_argument('output')
    a=ap.parse_args()
    if a.cmd=='check':
        print(sys.version.split()[0], 'Python')
        for name in ['ffmpeg','ffprobe','node','npm']:print(name,shutil.which(name) or 'not detected')
        for p in sorted((root/'.claude/skills').glob('*/SKILL.md')):print('Local guide:',p.parent.name)
        print('Live accounts and connectors have not been checked.')
    elif a.cmd=='rank':rank(a.csv)
    else:assemble(a.folder,a.output)
