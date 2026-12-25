#!/usr/bin/env python3
"""Builds moabo.me from _src/posts/*.json into the repository root.

    python3 _src/build.py

Every page, feed, sitemap and share image comes from here, so never edit the generated HTML by hand.
GitHub Pages does not publish folders that start with an underscore, so _src stays off the site.
Share images need Pillow; without it, existing images are kept and new posts use the site image.
"""
import csv, html, io, json, re, sys
from datetime import date
from email.utils import format_datetime
from datetime import datetime, timedelta, timezone
from pathlib import Path

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent
SITE = "https://moabo.me"
KST = timezone(timedelta(hours=9))
NEWSLETTER = "https://page.stibee.com/subscriptions/538217"       # signup form address; the signup box and its privacy note appear once this is set
HOME_ROWS = 12        # industry posts listed on the home page under the lead
MIN_TOPIC_POSTS = 3   # smaller topic pages stay out of search until they have enough to read

TOPICS = {  # slug: (ko name, en name, ko intro, en intro)
    "shipbuilding": ("조선·해양", "Shipbuilding & offshore",
        "HD한국조선해양, 삼성중공업, 한화오션의 수주와 선가, FLNG 같은 해양플랜트, 조선업 제도를 다룬 글입니다.",
        "Orders, ship prices, FLNG and policy at HD Korea Shipbuilding, Samsung Heavy and Hanwha Ocean."),
    "nuclear": ("원전·SMR", "Nuclear & SMR",
        "원전 건설과 SMR 기자재, 원자력안전위원회의 규제와 검사 제도를 다룬 글입니다.",
        "Reactor construction, SMR components, and licensing and inspection by Korea's nuclear regulator."),
    "plant": ("플랜트·해외건설", "Plant & EPC",
        "LNG, 비료, 화공, 발전소까지 한국 회사가 맡은 EPC 계약의 금액과 범위, 공사 기간을 정리한 글입니다.",
        "Value, scope and schedule of LNG, fertilizer, chemical and power EPC contracts won by Korean firms."),
    "power": ("전력기기·발전", "Power equipment",
        "변압기와 차단기, 가스터빈, 데이터센터 전력설비의 수주와 납기를 다룬 글입니다.",
        "Orders and lead times for transformers, switchgear, gas turbines and data center power equipment."),
    "defense": ("방산", "Defense",
        "한화에어로스페이스, 현대로템, KAI, LIG D&A의 수출 계약과 수주잔고를 다룬 글입니다.",
        "Export contracts and backlog at Hanwha Aerospace, Hyundai Rotem, KAI and LIG D&A."),
}
TAG_TOPIC = {"조선": "shipbuilding", "해양": "shipbuilding", "원전": "nuclear", "플랜트": "plant",
             "해외건설": "plant", "전력기기": "power", "발전": "power", "방산": "defense"}

T = {
    "ko": dict(home="/", name="모아보", locale="ko_KR",
        title="모아보 | 플랜트·조선·원전 뉴스를 엔지니어 눈으로",
        desc="플랜트, 조선, 원전, 방산, 전력기기 뉴스를 원문을 읽고 다시 써서 정리합니다. 글마다 출처와 엔지니어 한줄이 붙습니다.",
        h1="플랜트·조선·원전 뉴스", updated="마지막 업데이트", daily="산업·플랜트 브리핑",
        nav=[("/", "브리핑"), ("/#market", "시장"), ("/#watch", "관심 종목"), ("/news/", "지난 글")],
        other=("en", "English"), latest="최근 산업 소식", market="시장 메모", topics="분야별로 보기", view="엔지니어 한줄",
        source="출처", archive="지난 글", archive_desc="모아보가 정리한 플랜트, 조선, 원전, 방산, 전력기기 뉴스와 시장 메모를 날짜순으로 모았습니다.",
        related="같은 분야 글", back="브리핑으로", crumb="브리핑", ad="광고", no_advice="매수나 매도를 권하는 글이 아닙니다.", topic_title="{} 뉴스 정리",
        foot=["모든 글은 모아보가 원문을 읽고 새로 쓴 요약입니다. 기사 저작권은 각 언론사에 있으며 원문은 출처 링크로 볼 수 있습니다.",
              "주가 관련 내용은 정보 제공용이며 투자 권유가 아닙니다. 매매 판단과 책임은 본인에게 있습니다."],
        links='<a href="/about.html">모아보 소개</a> · <a href="/privacy.html">개인정보 처리방침</a> · <a href="/feed.xml">RSS</a>'),
    "en": dict(home="/en/", name="moabo", locale="en_US",
        title="moabo | Korean shipbuilding, nuclear and plant news",
        desc="English briefs on Korean shipbuilding, nuclear, plant, defense and power equipment, written from the original Korean reporting, each with an engineer's take.",
        h1="Korean shipbuilding, nuclear and plant news", updated="Last updated", daily="Korea plant & industry briefing",
        nav=[("/en/", "Briefing"), ("/en/#market", "Markets"), ("/en/#watch", "Watchlist"), ("/en/news/", "Archive")],
        other=("ko", "한국어"), latest="Latest from Korean industry", market="Market notes", topics="Browse by sector", view="Engineer's take",
        source="Source", archive="Archive", archive_desc="Every moabo brief on Korean shipbuilding, nuclear, plant, defense and power equipment, newest first.",
        related="More on this sector", back="Back to the briefing", crumb="Briefing", ad="Advertisement", no_advice="Not a recommendation to buy or sell.", topic_title="{} news from Korea",
        foot=["Every story is written by moabo after reading the original Korean reporting. Copyright of the original articles stays with each outlet; follow the source links to read them.",
              "Market notes are for information only and are not investment advice."],
        links='<a href="/about.html" hreflang="ko">About (Korean)</a> · <a href="/privacy.html" hreflang="ko">Privacy (Korean)</a> · <a href="/en/feed.xml">RSS</a>'),
}
NEWSLETTER_PRIVACY = ("<h2>뉴스레터</h2><p>뉴스레터를 구독하면 이메일 주소를 메일 발송에만 씁니다. 주소는 발송 서비스인 스티비에 보관하고, 구독을 끊으면 더 보내지 않습니다. "
                      "광고가 들어간 메일에는 제목에 (광고)라고 적습니다.</p>")
ICONS = ['<path d="M4 5h16M4 10h16M4 15h10M4 20h7"/>', '<path d="M4 19l5-6 4 3 7-9"/>',
         '<path d="M12 3l2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.3 6.5 20.2l1-6.2L3 9.6l6.2-.9z"/>',
         '<path d="M4 4h16v5H4zM6 9v11h12V9M10 13h4"/>']
MARK = ('<svg class="mark" viewBox="0 0 32 32" aria-hidden="true"><rect x="1" y="1" width="30" height="30" fill="none" stroke="currentColor" stroke-width="2"/>'
        '<path d="M6 8l10 8M6 24l10-8M6 16h14" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/><circle cx="23" cy="16" r="3.6" fill="#e8590c"/></svg>')
FONT = "https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css"
SOURCE_EN = {"에너지데일리": "Energy Daily", "지디넷코리아": "ZDNet Korea", "하이뉴스": "Hinews", "아시아경제": "Asia Economy", "초이스경제": "Choice News",
             "머니투데이": "Money Today", "한국경제": "Korea Economic Daily", "글로벌이코노믹": "Global Economic", "폴리뉴스": "Polinews", "핀포인트뉴스": "Pinpoint News",
             "해사신문": "Haesa News", "미디어펜": "Mediapen", "뉴스핌": "Newspim", "아시아타임즈": "Asia Time", "연합뉴스": "Yonhap", "뷰어스": "Viewers",
             "현대경제신문": "Hyundai Economic Newspaper", "스트레이트뉴스": "Straight News", "쿠키뉴스": "Kuki News", "이지경제": "EZ Economy",
             "토요경제": "Sat Economy", "헤럴드경제": "Herald Business", "이투데이": "Etoday", "뉴시스": "Newsis"}  # a name missing here shows in Korean
esc = lambda s: html.escape(s, quote=True)


def load_posts():
    posts = []
    for f in sorted((SRC / "posts").glob("*.json")):
        p = json.loads(f.read_text(encoding="utf-8"))
        p["slug"] = f.stem
        date.fromisoformat(p["date"])
        assert f.stem.startswith(p["date"]), f"{f.name}: file name must start with its date"
        assert p["section"] in ("industry", "market"), f"{f.name}: section must be industry or market"
        assert p["sources"] and all(u.startswith("http") for _, u in p["sources"]), f"{f.name}: needs a source link"
        for lang in ("ko", "en"):
            assert all(p[lang][k] for k in ("tag", "title", "dek", "body")), f"{f.name}: {lang} text missing"
        p["topic"] = TAG_TOPIC[p["ko"]["tag"]]
        posts.append(p)
    # newest first; "rank" (default 0, higher first) picks the lead among posts of the same day
    return sorted(posts, key=lambda p: (p["date"], p.get("rank", 0), p["slug"]), reverse=True)


def url(lang, path):          # path is language-neutral: "", "news/", "a/x.html", "topic/x/"
    return ("/en/" if lang == "en" else "/") + path


def dots(d):
    return d.replace("-", ".")


def short(text, limit):
    """Whole sentences up to the limit, so descriptions are not cut mid-sentence in search results."""
    out = ""
    for s in re.split(r"(?<=[.!?])\s+", text):
        if out and len(out) + 1 + len(s) > limit:
            break
        out = (out + " " + s).strip()
    return out


def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def crumbs(items):
    return ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": SITE + u} for i, (n, u) in enumerate(items, 1)]})


def page(lang, path, title, desc, body, *, both=True, og_type="website", image="/img/og/site.png", extra="", robots="", here=""):
    t, link = T[lang], SITE + url(lang, path)
    other, other_name = t["other"]
    alt = "".join(f'<link rel="alternate" hreflang="{h}" href="{SITE}{url(l, path)}">'
                  for h, l in (("ko", "ko"), ("en", "en"), ("x-default", "ko"))) if both else ""
    canonical = f'<link rel="canonical" href="{link}">' if not robots else ""
    robots = f'<meta name="robots" content="{robots}">' if robots else '<meta name="robots" content="max-image-preview:large">'
    cur = lambda u: ' aria-current="page"' if u == here else ""
    nav = "".join(f'<a href="{u}"{cur(u)}>{n}</a>' for u, n in t["nav"])
    tabs = "".join(f'<a href="{u}"{cur(u)}><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" '
                   f'stroke-linecap="round" stroke-linejoin="round">{i}</svg>{n}</a>' for (u, n), i in zip(t["nav"], ICONS))
    skip = "본문으로 건너뛰기" if lang == "ko" else "Skip to content"
    watch = '<script src="/watch.js" defer></script>' if 'id="watch"' in body else ""
    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">{robots}{canonical}{alt}
<meta property="og:site_name" content="{t['name']}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="{og_type}"><meta property="og:url" content="{link}"><meta property="og:locale" content="{t['locale']}">
<meta property="og:image" content="{SITE}{image}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="alternate" type="application/rss+xml" title="{t['name']}" href="{SITE}{url(lang, 'feed.xml')}">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin><link rel="stylesheet" href="/style.css"><link rel="stylesheet" href="{FONT}">{extra}
</head><body>
<a class="skip" href="#main">{skip}</a>
<header class="top"><div class="wrap"><a class="logo" href="{t['home']}" aria-label="moabo home">{MARK}moabo</a><nav aria-label="menu">{nav}<a class="lang" href="{url(other, path) if both else T[other]['home']}" hreflang="{other}" lang="{other}">{other_name}</a></nav></div></header>
<main class="wrap" id="main">{body}</main>
<nav class="tabs" aria-label="tabs">{tabs}</nav>
<footer class="wrap">{''.join(f'<p>{f}</p>' for f in t['foot'])}<p>{t['links']}</p></footer>
{watch}
</body></html>
"""


def ad(lang, kind, slot):
    code = {"id": slot, "template": "carousel", "trackingCode": "AF7540730", "width": "300" if kind == "side" else "100%",
            "height": "250" if kind == "side" else "140", "tsource": ""}
    en = "" if lang == "ko" else " (As a Coupang Partner, moabo earns a commission from these ads.)"
    return (f'<aside class="ad ad-{kind}" aria-label="{T[lang]["ad"]}"><span class="ad-label">{T[lang]["ad"]}</span>'
            '<script src="https://ads-partners.coupang.com/g.js"></script>'
            f'<script>new PartnersCoupang.G({json.dumps(code, separators=(",", ":"))});</script>'
            f'<p class="note">이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.{en}</p></aside>')


def signup(lang):
    if not NEWSLETTER:
        return ""
    head, text, button = (("격주 메일로 받기", "플랜트, 조선, 전력기기 수주와 엔지니어 한줄을 2주에 한 번 보냅니다. 무료이고 언제든 끊을 수 있습니다.", "이메일로 구독하기")
                          if lang == "ko" else ("Get it by email", "A free Korean-language summary of plant, ship and power orders every two weeks. Unsubscribe any time.", "Subscribe"))
    return f'<aside class="signup"><div><b>{head}</b><p>{text}</p></div><a href="{esc(NEWSLETTER)}" rel="noopener" target="_blank">{button}</a></aside>'


def row(lang, p, dek=True, h="h3"):
    c = p[lang]
    text = f"<p>{esc(c['dek'])}</p>" if dek else ""
    return (f'<li><span class="tag">{esc(c["tag"])}</span><div><{h}><a href="{url(lang, "a/" + p["slug"] + ".html")}">{esc(c["title"])}</a></{h}>{text}</div>'
            f'<time datetime="{p["date"]}">{dots(p["date"])[5:]}</time></li>')


def topic_links(lang, posts):
    n = 1 if lang == "en" else 0
    orders = f'<a href="{url(lang, "orders/")}">{"2026 수주 현황표" if lang == "ko" else "2026 order table"}</a>'
    items = orders + "".join(f'<a href="{url(lang, f"topic/{s}/")}">{esc(v[n])} <small>{sum(p["topic"] == s for p in posts)}</small></a>'
                    for s, v in TOPICS.items() if any(p["topic"] == s for p in posts))
    return f'<nav class="topics" aria-label="{T[lang]["topics"]}">{items}</nav>'


def sources(lang, p):
    links = ", ".join(f'<a href="{esc(u)}" rel="noopener" target="_blank">{esc(SOURCE_EN.get(n, n) if lang == "en" else n)}</a>' for n, u in p["sources"])
    return f'<p class="src">{T[lang]["source"]} {links}{" (in Korean)" if lang == "en" else ""}</p>'


def view(lang, c):
    return f'<p class="view"><b>{T[lang]["view"]}</b>{esc(c["view"])}</p>' if c.get("view") else ""


def home(lang, posts):
    t = T[lang]
    industry = [p for p in posts if p["section"] == "industry"]
    lead, rest = industry[0], industry[1:1 + HOME_ROWS]
    c = lead[lang]
    rows = [row(lang, p) for p in rest]
    rows.insert(5, f'<li class="ad-row">{ad(lang, "feed", 1061906)}</li>')
    market = "".join(row(lang, p) for p in posts if p["section"] == "market")
    body = f"""<div class="mast"><h1>{esc(t['h1'])}</h1><p>{t['updated']} <time datetime="{posts[0]['date']}">{dots(posts[0]['date'])}</time></p></div>{topic_links(lang, posts)}
<div class="grid"><div class="col-main"><article class="lead"><p class="meta"><span class="tag">{esc(c['tag'])}</span><time datetime="{lead['date']}">{dots(lead['date'])}</time></p>
<h2><a href="{url(lang, 'a/' + lead['slug'] + '.html')}">{esc(c['title'])}</a></h2><p class="dek">{esc(c['dek'])}</p>{view(lang, c)}{sources(lang, lead)}</article>
{signup(lang)}{ad(lang, 'top', 1061906)}
<section class="block"><h2 class="rule">{t['latest']}</h2><ol class="rows">{''.join(rows)}</ol><p class="more"><a href="{url(lang, 'news/')}">{t['archive']}</a></p></section>
<section class="block"><h2 class="rule" id="market">{t['market']}</h2><ol class="rows">{market}</ol></section></div>
<aside class="col-side">{(SRC / f'watch_{lang}.html').read_text(encoding='utf-8')}{ad(lang, 'side', 1061907)}</aside></div>"""
    org = {"@type": "Organization", "@id": SITE + "/#org", "name": "모아보", "alternateName": "moabo", "url": SITE + "/", "logo": SITE + "/img/og/logo.png"}
    site = {"@type": "WebSite", "name": t["name"], "url": SITE + t["home"], "inLanguage": lang, "publisher": {"@id": SITE + "/#org"}}
    return page(lang, "", t["title"], t["desc"], body, extra=ld({"@context": "https://schema.org", "@graph": [org, site]}), here=t["home"])


def article(lang, p, posts):
    t, c, path = T[lang], p[lang], f"a/{p['slug']}.html"
    n = 1 if lang == "en" else 0
    topic, topic_url = TOPICS[p["topic"]][n], url(lang, f"topic/{p['topic']}/")
    image = f"/img/og/{p['slug']}{'-en' if lang == 'en' else ''}.png"
    if not (ROOT / image[1:]).exists():
        image = "/img/og/site.png"
    # Same topic, nearest in time on either side, so older posts keep getting links too.
    same = [q for q in posts if q["topic"] == p["topic"] and q is not p]
    near = sorted(same, key=lambda q: abs((date.fromisoformat(q["date"]) - date.fromisoformat(p["date"])).days))[:4]
    related = f'<section class="block related"><h2 class="rule">{t["related"]}</h2><ol class="rows">{"".join(row(lang, q, dek=False) for q in near)}</ol></section>' if near else ""
    when = f"{p['date']}T07:00:00+09:00"
    updated = p.get("updated")
    data = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": c["title"], "description": short(c["dek"], 160),
            "image": [SITE + image], "datePublished": when, "dateModified": f"{updated}T07:00:00+09:00" if updated else when, "inLanguage": lang,
            "articleSection": topic, "author": {"@type": "Organization", "name": t["name"], "url": SITE + "/about.html"},
            "publisher": {"@type": "Organization", "name": "모아보", "url": SITE + "/", "logo": {"@type": "ImageObject", "url": SITE + "/img/og/logo.png"}},
            "isBasedOn": [u for _, u in p["sources"]], "mainEntityOfPage": SITE + url(lang, path)}
    note = f'<p class="note">{t["no_advice"]}</p>' if p["section"] == "market" else ""
    paras = "".join(f"<h2>{esc(b[3:])}</h2>" if b.startswith("## ") else f"<p>{esc(b)}</p>" for b in c["body"])
    body = f"""<article class="story"><nav class="crumbs" aria-label="breadcrumb"><a href="{t['home']}">{t['crumb']}</a> › <a href="{topic_url}">{esc(topic)}</a></nav>
<p class="meta"><span class="tag">{esc(c['tag'])}</span><time datetime="{p['date']}">{dots(p['date'])}</time></p><h1>{esc(c['title'])}</h1><p class="dek">{esc(c['dek'])}</p>{paras}{view(lang, c)}{note}{sources(lang, p)}
{ad(lang, 'feed', 1061906)}</article>{signup(lang)}{related}<p class="back"><a href="{t['home']}">{t['back']}</a></p>"""
    trail = crumbs([(t["crumb"], t["home"]), (topic, topic_url), (c["title"], url(lang, path))])
    return page(lang, path, f"{c['title']} | {t['name']}", short(c["dek"], 110 if lang == "ko" else 160), body,
                og_type="article", image=image, extra=f'<meta property="article:published_time" content="{when}">' + ld(data) + trail)


def listing(lang, path, h1, title, desc, posts, *, intro="", robots="", here=""):
    t = T[lang]
    body = (f'<div class="mast"><h1>{esc(h1)}</h1></div>{intro}'
            f'<section class="block"><ol class="rows">{"".join(row(lang, p, h="h2") for p in posts)}</ol></section>')
    return page(lang, path, title, desc, body, robots=robots, here=here, extra=crumbs([(t["crumb"], t["home"]), (h1, url(lang, path))]))


def load_orders(posts):
    rows, slugs = json.loads((SRC / "orders.json").read_text(encoding="utf-8")), {p["slug"] for p in posts}
    for o in rows:
        assert re.fullmatch(r"\d{4}-\d\d(-\d\d)?", o["date"]) and o["topic"] in TOPICS and o["source"].startswith("http"), o
        assert not o["post"] or o["post"] in slugs, f"orders.json: no post named {o['post']}"
    return sorted(rows, key=lambda o: o["date"], reverse=True)


ORDER_HEAD = {"ko": ("시기", "회사", "사업", "지역·발주처", "계약금액", "완료 예정"),
              "en": ("Date", "Company", "Project", "Region / client", "Value", "Due")}


def orders_csv(lang, orders):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(ORDER_HEAD[lang] + ("출처" if lang == "ko" else "Source",))
    for o in orders:
        c = o[lang]
        w.writerow([o["date"], c["company"], c["project"], c["region"], c["amount"], c["until"], o["source"]])
    return "\ufeff" + out.getvalue()   # the mark makes Excel read Korean correctly


def orders_page(lang, orders, updated):
    t, ko, n = T[lang], lang == "ko", 1 if lang == "en" else 0
    h1 = "2026년 플랜트·조선·전력기기 수주 현황표" if ko else "Major Korean plant, ship and power orders in 2026"
    desc = ("2026년 한국 플랜트, 조선, 전력기기 회사의 주요 수주를 시기, 사업, 계약금액, 출처와 함께 표로 정리했습니다. CSV로 내려받을 수 있습니다." if ko else
            "A sourced table of major 2026 orders won by Korean plant, shipbuilding and power equipment companies, with dates and values. CSV download included.")
    intro = ("기사와 공시로 금액을 확인한 계약만 싣습니다. 전체 수주 목록은 아니며, 새로 확인되는 대로 더합니다. 원화와 달러는 발표된 통화 그대로 적었습니다." if ko else
             "Only contracts whose value was confirmed in a report or filing are listed. This is not a complete list, and it grows as more are checked. Values are in the currency announced.")
    blocks = ""
    for s, v in TOPICS.items():
        rows = ""
        for o in (o for o in orders if o["topic"] == s):
            c = o[lang]
            name = f'<a href="{url(lang, "a/" + o["post"] + ".html")}">{esc(c["project"])}</a>' if o["post"] else esc(c["project"])
            link = f'<a class="ref" href="{esc(o["source"])}" rel="noopener" target="_blank">{t["source"]}</a>'
            due = f' · {"완료" if ko else "due"} {esc(c["until"].replace("-", "."))}' if c["until"] else ""
            rows += (f'<tr><td>{dots(o["date"])}</td><th scope="row">{esc(c["company"])}<small>{name}</small></th>'
                     f'<td>{esc(c["region"])}<small>{link}{due}</small></td><td>{esc(c["amount"])}</td></tr>')
        if rows:
            head = "".join(f'<th scope="col">{x}</th>' for x in ((ORDER_HEAD[lang][0], "회사와 사업" if ko else "Company and project") + ORDER_HEAD[lang][3:5]))
            blocks += f'<section class="block"><h2 class="rule">{esc(v[n])}</h2><div class="scroll"><table class="orders"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div></section>'
    body = (f'<div class="mast"><h1>{esc(h1)}</h1><p>{t["updated"]} {dots(updated)}</p></div><p class="intro">{esc(intro)} '
            f'<a href="{url(lang, "orders/orders.csv")}" download>{"CSV 내려받기" if ko else "Download CSV"}</a></p>{signup(lang)}{blocks}')
    data = ld({"@context": "https://schema.org", "@type": "Dataset", "name": h1, "description": desc, "url": SITE + url(lang, "orders/"), "inLanguage": lang,
               "dateModified": updated, "temporalCoverage": "2026", "creator": {"@type": "Organization", "name": "모아보", "url": SITE + "/"},
               "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + url(lang, "orders/orders.csv")}]})
    return page(lang, "orders/", f"{h1} | {t['name']}", desc, body, extra=data + crumbs([(t["crumb"], t["home"]), (h1, url(lang, "orders/"))]))


def feed(lang, posts):
    t = T[lang]
    stamp = lambda d: format_datetime(datetime.fromisoformat(d + "T07:00:00+09:00"))
    x = lambda s: html.escape(s, quote=False)
    items = "".join(f"<item><title>{x(p[lang]['title'])}</title><link>{SITE}{url(lang, 'a/' + p['slug'] + '.html')}</link><guid>{SITE}{url(lang, 'a/' + p['slug'] + '.html')}</guid>"
                    f"<category>{x(p[lang]['tag'])}</category><pubDate>{stamp(p['date'])}</pubDate><description>{x(p[lang]['dek'])}</description></item>" for p in posts[:30])
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>{x(t["title"])}</title><link>{SITE}{t["home"]}</link>'
            f'<atom:link href="{SITE}{url(lang, "feed.xml")}" rel="self" type="application/rss+xml"/><description>{x(t["desc"])}</description><language>{lang}</language>'
            f'<lastBuildDate>{stamp(posts[0]["date"])}</lastBuildDate>{items}</channel></rss>\n')


def sitemap(entries):
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for path, mod, both in entries:
        for lang in ("ko", "en") if both else ("ko",):
            alt = "".join(f'<xhtml:link rel="alternate" hreflang="{h}" href="{SITE}{url(h, path)}"/>' for h in ("ko", "en")) if both else ""
            out.append(f"<url><loc>{SITE}{url(lang, path)}</loc><lastmod>{mod}</lastmod>{alt}</url>")
    return "\n".join(out + ["</urlset>", ""])


def share_images(posts):
    """1200x630 card per post, shown when a link is shared on KakaoTalk and used as the article image."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        print("Pillow is not installed: share images skipped", file=sys.stderr)
        return
    out = ROOT / "img/og"
    out.mkdir(parents=True, exist_ok=True)
    font = lambda size: ImageFont.truetype(str(SRC / "fonts/Pretendard-ExtraBold.otf"), size)

    def mark(d, x, y, s):
        k = s / 32
        w = max(2, round(2.4 * k))
        d.rectangle([x + k, y + k, x + 31 * k, y + 31 * k], outline="#fff", width=round(2 * k))
        for a in ((6, 8, 16, 16), (6, 24, 16, 16), (6, 16, 20, 16)):
            d.line([x + a[0] * k, y + a[1] * k, x + a[2] * k, y + a[3] * k], fill="#fff", width=w)
        d.ellipse([x + 19.4 * k, y + 12.4 * k, x + 26.6 * k, y + 19.6 * k], fill="#e8590c")

    def card(path, tag, title, foot):
        if path.exists():
            return
        im = Image.new("RGB", (1200, 630), "#191f28")
        d = ImageDraw.Draw(im)
        for size in (76, 68, 60, 52, 46):
            f, lines, line = font(size), [], ""
            for word in title.split():
                if d.textlength((line + " " + word).strip(), font=f) > 1040 and line:
                    lines.append(line)
                    line = word
                else:
                    line = (line + " " + word).strip()
            lines.append(line)
            if len(lines) <= 4 and len(lines) * size * 1.3 <= 340:
                break
        if tag:
            d.text((80, 72), tag, font=font(36), fill="#ff8a4c")
        for i, l in enumerate(lines):
            d.text((80, 140 + i * size * 1.3), l, font=f, fill="#fff")
        mark(d, 80, 518, 48)
        d.text((144, 520), "moabo.me", font=font(36), fill="#fff")
        d.text((1120, 524), foot, font=font(30), fill="#9aa4b2", anchor="ra")
        im.quantize(64).save(path)

    card(out / "site.png", "", T["ko"]["title"].split(" | ")[1], "")
    for p in posts:
        for lang in ("ko", "en"):
            card(out / f"{p['slug']}{'-en' if lang == 'en' else ''}.png", p[lang]["tag"], p[lang]["title"], dots(p["date"]))
    if not (out / "logo.png").exists():
        im = Image.new("RGB", (512, 512), "#191f28")
        mark(ImageDraw.Draw(im), 96, 96, 320)
        im.quantize(64).save(out / "logo.png")


def main():
    posts = load_posts()
    orders = load_orders(posts)
    share_images(posts)
    pages, entries, newest = {}, [], posts[0]["date"]
    for lang in ("ko", "en"):
        t, n = T[lang], 1 if lang == "en" else 0
        pre = "en/" if lang == "en" else ""
        pages[pre + "index.html"] = home(lang, posts)
        pages[pre + "feed.xml"] = feed(lang, posts)
        pages[pre + "news/index.html"] = listing(lang, "news/", t["archive"], f"{t['archive']} | {t['name']}", t["archive_desc"], posts,
                                                 intro=topic_links(lang, posts), here=url(lang, "news/"))
        pages[pre + "orders/index.html"] = orders_page(lang, orders, newest)
        pages[pre + "orders/orders.csv"] = orders_csv(lang, orders)
        for p in posts:
            pages[f"{pre}a/{p['slug']}.html"] = article(lang, p, posts)
        for s, v in TOPICS.items():
            mine = [p for p in posts if p["topic"] == s]
            if mine:
                pages[f"{pre}topic/{s}/index.html"] = listing(lang, f"topic/{s}/", v[n], f"{t['topic_title'].format(v[n])} | {t['name']}", v[2 + n], mine,
                    intro=f'<p class="intro">{esc(v[2 + n])}</p>', robots="" if len(mine) >= MIN_TOPIC_POSTS else "noindex,follow")
    for name, title, desc in (("about", "모아보 소개", "모아보가 어떤 뉴스를 고르고 어떻게 쓰는지, 광고와 투자 관련 글은 어떻게 다루는지 설명합니다."),
                              ("privacy", "개인정보 처리방침", "모아보는 회원가입이 없고 방문자 개인정보를 따로 모으지 않습니다. 외부 글꼴과 광고 배너가 쓰는 정보를 안내합니다.")):
        pages[name + ".html"] = page("ko", name + ".html", f"{title} | 모아보", desc, (SRC / f"{name}.html").read_text(encoding="utf-8").replace("<!--newsletter-->", NEWSLETTER_PRIVACY if NEWSLETTER else ""), both=False)
    pages["404.html"] = page("ko", "404.html", "페이지를 찾을 수 없습니다 | 모아보", "요청한 주소에 페이지가 없습니다.",
                             (SRC / "404.html").read_text(encoding="utf-8"), both=False, robots="noindex")

    entries = [("", newest, True), ("orders/", newest, True), ("news/", newest, True)]
    for s in TOPICS:
        mine = [p for p in posts if p["topic"] == s]
        if len(mine) >= MIN_TOPIC_POSTS:
            entries.append((f"topic/{s}/", mine[0]["date"], True))
    entries += [(f"a/{p['slug']}.html", p.get("updated", p["date"]), True) for p in posts]
    entries += [("about.html", "2026-12-24", False), ("privacy.html", "2026-12-25", False)]
    pages["sitemap.xml"] = sitemap(entries)

    for name, text in pages.items():
        f = ROOT / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    print(f"{len(posts)} posts, {len(pages)} files, latest {newest}")


if __name__ == "__main__":
    main()
