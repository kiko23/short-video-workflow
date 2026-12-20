"""Local text excerpts or image QA sheets. No network or model calls."""
import argparse
from pathlib import Path

def text(args):
    hits = 0
    prev = None
    after = False
    with args.source.open(encoding='utf-8') as f:
        for i, line in enumerate(f, 1):
            pos = line.casefold().find(args.topic.casefold())
            if hits >= 8 and not after:
                print('Excerpt limit reached. Narrow the query for more.')
                break
            if pos >= 0 or after:
                if pos >= 0 and prev:
                    print(prev)
                n = max(0, pos - 120)
                print(f'{i}: ' + ('…' if n else '') + line[n:n+350].rstrip() + ('…' if len(line)>n+350 else ''))
                prev = None
            else:
                prev = f'{i}: {line[:240].rstrip()}'
            after = pos >= 0
            hits += int(after)
    if not hits:
        print('No literal match.')

def frames(args):
    from PIL import Image, ImageOps, ImageDraw
    paths = args.inputs
    if not 1 <= len(paths) <= 24 or args.out.suffix.lower() != '.jpg':
        raise SystemExit('Use 1 to 24 images and a new .jpg output.')
    cols = min(4,len(paths))
    sheet = Image.new('RGB',(cols*364,((len(paths)+cols-1)//cols)*412),'#111111')
    draw = ImageDraw.Draw(sheet)
    for i,p in enumerate(paths):
        with Image.open(p) as raw:
            im = ImageOps.exif_transpose(raw)
            im.thumbnail((min(352,max(1,im.width//2)),min(380,max(1,im.height//2))))
            x,y = (i%cols)*364,(i//cols)*412
            sheet.paste(im,(x+(364-im.width)//2,y+3))
            draw.text((x+6,y+387),f'{i+1}  {p.name[:40]}',fill='white')
            print(i+1,p,im.size)
    with args.out.open('xb') as f:
        sheet.save(f,format='JPEG',quality=88)

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(required=True)
    t=sub.add_parser('text')
    t.add_argument('source',type=Path)
    t.add_argument('topic')
    t.set_defaults(run=text)
    f=sub.add_parser('frames')
    f.add_argument('out',type=Path)
    f.add_argument('inputs',nargs='+',type=Path)
    f.set_defaults(run=frames)
    args=parser.parse_args()
    args.run(args)
