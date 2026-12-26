#!/usr/bin/env python3
"""ينسخ ملفات معدودات من file.garden (صور، خطوط، فيديو...) إلى إصدار "media" في هذا المستودع،
ثم يستبدل الروابط في ملفات الموقع برابط الإصدار. يعمل داخل GitHub Actions (له وصول إلى file.garden).
الإصدار المستخدم: https://github.com/<repo>/releases/download/media/<اسم الملف>
"""
import hashlib, json, os, re, subprocess, urllib.parse

REPO = os.environ.get('GITHUB_REPOSITORY', 'sdkd2039/Numbered')
TAG = 'media'
MAP = 'tools/filegarden-map.json'
PAT = re.compile(r'https://file\.garden/[^\s"\'<>`]+')
EXT = ('.html', '.htm', '.js', '.css', '.json', '.md', '.txt', '.xml', '.webmanifest')

def tracked_text_files():
    out = subprocess.run(['git', 'ls-files'], capture_output=True, text=True, check=True).stdout.split()
    return [f for f in out if f.lower().endswith(EXT)]

def find_urls():
    found = set()
    for f in tracked_text_files():
        try:
            text = open(f, encoding='utf-8').read()
        except Exception:
            continue
        for m in PAT.findall(text):
            found.add(m.rstrip(').,;'))
    return sorted(found)

def asset_name(url, taken):
    base = urllib.parse.unquote(urllib.parse.urlparse(url).path.rsplit('/', 1)[-1]) or 'file'
    name = re.sub(r'[^A-Za-z0-9._-]+', '_', base).strip('_') or 'file'
    if name in taken:
        h = hashlib.sha1(url.encode()).hexdigest()[:8]
        root, ext = os.path.splitext(name)
        name = f'{root}-{h}{ext}'
    taken.add(name)
    return name

def ensure_release():
    if subprocess.run(['gh', 'release', 'view', TAG], capture_output=True).returncode != 0:
        subprocess.run(['gh', 'release', 'create', TAG, '--title', 'ملفات معدودات',
                        '--notes', 'نسخ من ملفات معدودات (file.garden) للتشغيل السريع. لا تحذف هذا الإصدار.'], check=True)

def main():
    ensure_release()
    urls = find_urls()
    print(len(urls), 'urls found')
    mapping, taken = {}, set()
    os.makedirs('/tmp/fg', exist_ok=True)
    for url in urls:
        name = asset_name(url, taken)
        path = os.path.join('/tmp/fg', name)
        r = subprocess.run(['curl', '-fL', '--retry', '4', '--retry-delay', '5', '--max-time', '900',
                            '-A', 'Mozilla/5.0', '-o', path, url])
        if r.returncode != 0 or not os.path.exists(path) or os.path.getsize(path) < 16:
            print('download failed:', url); continue
        subprocess.run(['gh', 'release', 'upload', TAG, path, '--clobber'], check=True)
        mapping[url] = f'https://github.com/{REPO}/releases/download/{TAG}/{name}'
        print('ok', name, os.path.getsize(path) // 1024, 'KB')
        os.remove(path)
    # استبدال الروابط في الملفات
    changed = []
    for f in tracked_text_files():
        try:
            text = open(f, encoding='utf-8').read()
        except Exception:
            continue
        new = text
        for m in sorted(set(PAT.findall(text)), key=len, reverse=True):
            key = m.rstrip(').,;')
            if key in mapping:
                new = new.replace(m, mapping[key] + m[len(key):])
        if new != text:
            open(f, 'w', encoding='utf-8').write(new)
            changed.append(f)
    json.dump(mapping, open(MAP, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
    print('replaced in', len(changed), 'files; mapped', len(mapping), 'of', len(urls))

if __name__ == '__main__':
    main()
