#!/usr/bin/env python3
"""ينسخ فيديوهات تبويب "تلاوات" من الشيت (روابط file.garden) إلى إصدار "media" في هذا المستودع،
ويكتب tools/video-map.json (الرابط الأصلي ← رابط GitHub). يعمل داخل GitHub Actions، وليس في Apps Script،
لأن Apps Script ينفد من ذاكرته مع الفيديوهات الكبيرة."""
import csv, hashlib, io, json, os, re, subprocess, urllib.parse, urllib.request

SHEET_ID = '1BN23aKIJllQ_qKqilgbeugD2qOlf8exUPa4oftKVZrQ'
SHEET = 'تلاوات'
URL_COL = 2          # العمود C (الفهرس يبدأ من 0)
TAG = 'media'
REPO = os.environ.get('GITHUB_REPOSITORY', 'sdkd2039/Numbered')
MAP = 'tools/video-map.json'
PAT = re.compile(r'^https://file\.garden/')
MAX = 1900 * 1024 * 1024

def sheet_urls():
    u = f'https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&headers=0&sheet={urllib.parse.quote(SHEET)}'
    text = urllib.request.urlopen(u, timeout=120).read().decode('utf-8')
    out = []
    for row in csv.reader(io.StringIO(text)):
        if len(row) > URL_COL:
            s = row[URL_COL].strip()
            if PAT.match(s) and s not in out:
                out.append(s)
    return out

def asset_name(url, taken):
    base = urllib.parse.unquote(urllib.parse.urlparse(url).path.rsplit('/', 1)[-1]) or 'file'
    name = re.sub(r'[^A-Za-z0-9._-]+', '_', base).strip('_') or 'file'
    if name in taken:
        root, ext = os.path.splitext(name)
        name = f'{root}-{hashlib.sha1(url.encode()).hexdigest()[:8]}{ext}'
    taken.add(name)
    return name

def ensure_release():
    if subprocess.run(['gh', 'release', 'view', TAG], capture_output=True).returncode != 0:
        subprocess.run(['gh', 'release', 'create', TAG, '--title', 'ملفات الشارات والتلاوات',
                        '--notes', 'نسخ من ملفات file.garden للتشغيل السريع. لا تحذف هذا الإصدار.'], check=True)

def main():
    ensure_release()
    mp = json.load(open(MAP, encoding='utf-8')) if os.path.exists(MAP) else {}
    urls = sheet_urls()
    print(len(urls), 'urls in sheet')
    taken = set(v.rsplit('/', 1)[-1] for v in mp.values())
    os.makedirs('/tmp/vid', exist_ok=True)
    for url in urls:
        if url in mp:
            continue
        name = asset_name(url, taken)
        path = os.path.join('/tmp/vid', name)
        r = subprocess.run(['curl', '-fL', '--retry', '4', '--retry-delay', '5', '--max-time', '1500',
                            '-A', 'Mozilla/5.0', '-o', path, url])
        if r.returncode != 0 or not os.path.exists(path) or os.path.getsize(path) < 1024:
            print('download failed:', url); continue
        if os.path.getsize(path) > MAX:
            print('too big:', url); os.remove(path); continue
        up = subprocess.run(['gh', 'release', 'upload', TAG, path, '--clobber'])
        if up.returncode == 0:
            mp[url] = f'https://github.com/{REPO}/releases/download/{TAG}/{name}'
            json.dump(mp, open(MAP, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
            print('ok', name, os.path.getsize(path) // 1024, 'KB')
        else:
            print('upload failed:', name)
        os.remove(path)
    print('mapped', len(mp), 'of', len(urls))

if __name__ == '__main__':
    main()
