"""Build a counterbalanced two-arm ballot from matched PNG folders."""
import argparse
import hashlib
import html
import json
from pathlib import Path
import random
import string


def assign(tasks, arms):
    """Keep one label per arm throughout a task. Randomize which arm gets the odd slot."""
    if len(arms)!=2 or len(set(arms))!=2 or not 1<=len(tasks)<=13 or len(set(tasks))!=len(tasks):
        raise ValueError("need two distinct arms and 1–13 distinct tasks")
    rng=random.SystemRandom()
    sides=[0,1]*(len(tasks)//2)
    if len(tasks)%2:
        sides.append(rng.randrange(2))
    rng.shuffle(sides)
    return {task:dict(zip(string.ascii_uppercase[2*i:2*i+2], (arms[side],arms[1-side])))
            for i,(task,side) in enumerate(zip(tasks,sides))}


def build(source, public, key, tasks, arms, screens):
    from PIL import Image
    source,public,key=map(Path,(source,public,key))
    if key.resolve().is_relative_to(public.resolve()) or public.exists() or key.exists():
        raise ValueError("use a fresh ballot directory and a separate unused private key path")
    if not screens or len(set(screens))!=len(screens):
        raise ValueError("need distinct screens")
    for name in [*tasks,*arms,*screens]:
        if not name or name in ('.','..') or Path(name).name!=name:
            raise ValueError("use plain directory and screen names")
    layout=assign(tasks,arms)
    files={}
    page=['''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chấm mù</title><style>body{font:16px system-ui;margin:auto;padding:16px;max-width:900px;background:#f3f4f6;color:#18191d}
section{display:flex;gap:3%;justify-content:center}article{width:min(48%,36vh)}img{width:100%;display:block;margin-top:8px}input,button,textarea{font:inherit;padding:7px}input{width:4em}textarea{width:94%;height:10em}label{display:block;text-align:center}button{margin:20px auto}</style>
<h1>Chấm mù</h1><p>Chấm mỗi màn và bản sắc chung của từng sản phẩm theo thang 10. Nhấn ảnh để xem bản gốc.</p><form>''']
    for i,(task,row) in enumerate(layout.items()):
        title=html.escape(task)
        page.append(f'<h2>{title}</h2>')
        for j,name in enumerate([*screens,'Bản sắc']):
            label=html.escape(name)
            page.append(f'<h3>{label}</h3><section data-title="{title} · {label}">')
            size=None
            for letter,arm in row.items():
                page.append(f'<article><label>{letter} <input aria-label="{label} {letter}" required type="number" min="0" max="10" step="0.1" data-id="{letter}"> /10</label>')
                if j<len(screens):
                    path=source/task/arm/(name+'.png')
                    with Image.open(path) as im:
                        if im.format!='PNG' or (size and size!=im.size):
                            raise ValueError(f"unmatched PNG pair for {task}/{name}")
                        size=im.size
                        im.load()
                    dest=f'{letter}{j}.png'
                    files[dest]=path.read_bytes()
                    page.append(f'<a href="{dest}" target="_blank"><img alt="{letter} {label}" src="{dest}"></a>')
                page.append('</article>')
            page.append('</section>')
    page.append('''<button>Tổng hợp điểm</button><textarea readonly hidden></textarea></form><script>
const form=document.querySelector('form'),out=document.querySelector('textarea');
form.oninput=()=>out.hidden=true;
form.onsubmit=e=>{e.preventDefault();out.value=Array.from(form.querySelectorAll('section'),s=>s.dataset.title+' — '+Array.from(s.querySelectorAll('input'),x=>x.dataset.id+' = '+x.value+'/10').join(' · ')).join('\\n');out.hidden=false;out.select()};
</script></html>''')
    key.parent.mkdir(exist_ok=True,parents=True)
    with key.open("x") as f:
        json.dump(dict(layout=layout,screens=screens,sha256={n:hashlib.sha256(b).hexdigest() for n,b in files.items()}),f,indent=2)
    public.mkdir(parents=True)
    for name,buf in files.items():
        (public/name).write_bytes(buf)
    (public/'index.html').write_text('\n'.join(page))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('source','public','key'):
        parser.add_argument(k,type=Path)
    for k in ('tasks','arms','screens'):
        parser.add_argument('--'+k,nargs=2 if k=='arms' else '+',required=True)
    build(**vars(parser.parse_args()))
