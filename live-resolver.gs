/**
 * live-resolver.gs — Google Apps Script يُرجع البث الجاري لقناة يوتيوب.
 *
 * التثبيت (مرة واحدة):
 *   1) script.google.com ← مشروع جديد ← الصق هذا الملف.
 *   2) نشر ← نشر جديد ← نوع: تطبيق ويب
 *      - تنفيذ كـ: أنا
 *      - مَن لديه حق الوصول: أي شخص
 *   3) انسخ رابط الويب (…/exec) وضعه في index.html في LIVE_RESOLVER_URL.
 *
 * الاستخدام:  ?handle=@saudisunnahtv   أو   ?channel=UC…
 * الرد:       {"videoId": "…" | null, "channelId": "UC…" | null, "live": true|false}
 */
function doGet(e) {
  const p = (e && e.parameter) || {};
  const channel = (p.channel || '').trim();
  const handle = (p.handle || '').trim();
  const cache = CacheService.getScriptCache();
  const key = 'live:' + (channel || handle);
  const hit = cache.get(key);
  if (hit) return json(JSON.parse(hit));

  const page = channel
    ? 'https://www.youtube.com/channel/' + channel + '/live'
    : 'https://www.youtube.com/' + (handle.charAt(0) === '@' ? handle : '@' + handle) + '/live';
  const out = { videoId: null, channelId: channel || null, live: false };
  try {
    const res = UrlFetchApp.fetch(page, {
      muteHttpExceptions: true,
      headers: {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36',
        'Accept-Language': 'ar,en;q=0.8',
        'Cookie': 'CONSENT=YES+1; SOCS=CAI'
      }
    });
    const html = res.getContentText();
    const live = /"isLiveNow":true|"isLive":true|"isLiveContent":true/.test(html);
    const canon = html.match(/<link rel="canonical" href="https:\/\/www\.youtube\.com\/watch\?v=([\w-]{11})"/);
    const cid = html.match(/"externalId":"(UC[\w-]{22})"/) || html.match(/youtube\.com\/channel\/(UC[\w-]{22})/);
    out.channelId = out.channelId || (cid ? cid[1] : null);
    out.live = live;
    out.videoId = live && canon ? canon[1] : null;
  } catch (err) {
    out.error = String(err);
  }
  if (out.live) cache.put(key, JSON.stringify(out), 120); // دقيقتان
  return json(out);
}

function json(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}
