#!/usr/bin/env python3
"""Build the Advenue digital website into static HTML (one folder per URL) in dist/.

No dependencies beyond Python 3.8+. Usage:

    python3 build.py                 # local build, noindex (preview)
    SITE_ENV=production python3 build.py

Indexing switch (the important part):
  * SITE_ENV=production  -> pages are indexable, robots.txt points to the sitemap.
  * SITE_ENV=preview     -> every page gets <meta name="robots" content="noindex, nofollow">.
  * SITE_ENV not set     -> production only when Cloudflare Pages builds the production
                            branch (CF_PAGES_BRANCH=main), preview everywhere else.
BASE_PATH lets the same site run under a sub-folder, e.g. BASE_PATH=/advenue-web for the
GitHub Pages preview. Canonical URLs always point to https://advenue.cz.
"""
import hashlib
import html
import json
import os
import re
import shutil
import sys
from pathlib import Path

DOMAIN = "https://advenue.cz"
SITE_NAME = "Advenue digital"
ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
DIST = Path(os.environ.get("OUT_DIR") or ROOT / "dist").resolve()
PUBLISHED = "2026-11-01"  # guides: first published / last reviewed
MODIFIED = "2026-11-01"

PRODUCTION_BRANCH = os.environ.get("PRODUCTION_BRANCH", "main")
SITE_ENV = os.environ.get("SITE_ENV") or (
    "production" if os.environ.get("CF_PAGES_BRANCH") == PRODUCTION_BRANCH else "preview")
if SITE_ENV not in ("production", "preview"):
    sys.exit(f"SITE_ENV must be 'production' or 'preview', not {SITE_ENV!r}")
INDEXABLE = SITE_ENV == "production"
BASE = os.environ.get("BASE_PATH", "").rstrip("/")
# Google Tag Manager runs only on the production site, so previews never pollute the data.
GTM_ID = os.environ.get("GTM_ID", "GTM-NC937MH8") if INDEXABLE else ""

OG_IMAGE = DOMAIN + "/assets/og-image.jpg"
ORG_ID = DOMAIN + "/#organizace"
LINKEDIN = "https://www.linkedin.com/company/advenue/"
FACEBOOK = "https://www.facebook.com/advenuedigi"

HOME = ("Úvod", "/")
SERVICES = ("Služby", "/nase-sluzby/")
GUIDES = ("Návody", "/navody/")
ADS = ("Správa reklam", "/sprava-reklam-v-online-prostredi/")

# Every page: source fragment, URL, <title> (<= 60 chars), meta description (<= 155 chars),
# which main-menu item is active, breadcrumb trail and structured-data kind.
PAGES = [
    dict(src="index", path="/", kind="home", nav=None,
         title="Kampaně pro e-shopy a generování leadů | Advenue digital",
         description="Odborníci na e-commerce a lead generation kampaně. Najdeme vám zaměstnance "
                     "a ušetříme čas díky automatizacím a AI. Úvodní audit zdarma."),
    dict(src="nase-sluzby", path="/nase-sluzby/", kind="page", nav="sluzby", crumbs=[HOME],
         title="Služby: kampaně, nábor, automatizace a AI | Advenue digital",
         description="Kampaně pro e-shopy a generování leadů, náborový marketing s Kandidátomatem, "
                     "automatizace a AI. K tomu e-mail marketing, weby a aplikace."),
    dict(src="sprava-reklam-v-online-prostredi", path="/sprava-reklam-v-online-prostredi/",
         kind="service", nav="sluzby", crumbs=[HOME, SERVICES],
         service="Správa reklam pro e-shopy", min_price=15000,
         title="Správa reklam pro e-shopy | Advenue digital",
         description="Správa online kampaní pro e-shopy v Google Ads, Skliku, na Facebooku, "
                     "Instagramu a LinkedInu. Od 15 000 Kč měsíčně."),
    dict(src="kampane-pro-e-shopy", path="/kampane-pro-e-shopy/", kind="service", nav="sluzby",
         crumbs=[HOME, SERVICES, ADS], jump=ADS[1], service="PPC kampaně pro e-shopy",
         min_price=15000,
         title="PPC kampaně pro e-shopy řízené podle PNO | Advenue digital",
         description="Shopping ads, Performance Max, Sklik se Zbožím.cz a dynamický remarketing. "
                     "Kampaně pro e-shopy řídíme podle tržeb a PNO. Od 15 000 Kč měsíčně."),
    dict(src="generovani-poptavek", path="/generovani-poptavek/", kind="service", nav="sluzby",
         crumbs=[HOME, SERVICES, ADS], jump=ADS[1], service="Generování poptávek a leadů",
         min_price=15000,
         title="Generování poptávek a leadů pro firmy | Advenue digital",
         description="Kampaně v Google Ads, Skliku, na Facebooku a LinkedInu, které přivádějí "
                     "poptávky. Leady posíláme rovnou vašemu obchodníkovi do CRM nebo e-mailu."),
    dict(src="sprava-google-ads", path="/sprava-google-ads/", kind="service", nav="sluzby",
         crumbs=[HOME, SERVICES, ADS], jump=ADS[1], service="Správa Google Ads",
         min_price=15000,
         title="Správa Google Ads kampaní | Advenue digital",
         description="Vyhledávací kampaně, Shopping ads, Performance Max a YouTube řízené podle "
                     "objednávek a poptávek. Správa Google Ads od 15 000 Kč měsíčně."),
    dict(src="sprava-skliku", path="/sprava-skliku/", kind="service", nav="sluzby",
         crumbs=[HOME, SERVICES, ADS], jump=ADS[1], service="Správa kampaní v Skliku",
         min_price=15000,
         title="Správa kampaní v Skliku | Advenue digital",
         description="Vyhledávání na Seznamu, produktové kampaně se Zbožím.cz, obsahová síť "
                     "a retargeting. Sklik spravujeme jako doplněk ke Google Ads."),
    dict(src="reklama-na-linkedinu", path="/reklama-na-linkedinu/", kind="service", nav="sluzby",
         crumbs=[HOME, SERVICES, ADS], jump=ADS[1], service="Reklama na LinkedInu pro B2B",
         min_price=15000,
         title="Reklama na LinkedInu pro B2B firmy | Advenue digital",
         description="Oslovíme decision makery podle pozice, oboru a firmy. Leadové formuláře "
                     "na LinkedInu a leady rovnou do vašeho CRM. Úvodní audit zdarma."),
    dict(src="naborovy-marketing", path="/naborovy-marketing/", kind="service", nav="sluzby",
         crumbs=[HOME, SERVICES], service="Náborový marketing",
         title="Náborový marketing a Kandidátomat | Advenue digital",
         description="Náborové kampaně na sociálních sítích s naším produktem Kandidátomat. "
                     "Přivedeme kandidáty, i když práci aktivně nehledají."),
    dict(src="automatizace-a-ai", path="/automatizace-a-ai/", kind="service", nav="sluzby",
         crumbs=[HOME, SERVICES], service="Automatizace a zavádění AI",
         title="Automatizace a zavádění AI do firem | Advenue digital",
         description="Automatizace v Make, AI chatboti, hlasoví asistenti a zavedení AI do týmu. "
                     "Ušetříme vašemu týmu čas díky chytrým automatizacím."),
    dict(src="ai-pro-stavebni-firmy", path="/ai-pro-stavebni-firmy/", kind="service",
         nav="sluzby", crumbs=[HOME, SERVICES], service="AI a automatizace pro stavební firmy",
         title="AI a automatizace pro stavební firmy | Advenue digital",
         description="Cash flow, nové zakázky, rychlá odpověď zákazníkům, méně papírování, "
                     "hlídání harmonogramu, kontrola kvality a rychlejší rozpočty s AI."),
    dict(src="e-mail-marketing", path="/e-mail-marketing/", kind="service", nav="sluzby",
         crumbs=[HOME, SERVICES], service="E-mail marketing",
         title="E-mail marketing a automatizace | Advenue digital",
         description="Navrhneme, napíšeme a nastavíme e-maily, které oslovují zákazníky ve správnou "
                     "chvíli. Automatizace, newslettery, segmentace a A/B testy."),
    dict(src="weby-e-shopy-vyvoj-aplikaci", path="/weby-e-shopy-vyvoj-aplikaci/", kind="service",
         nav="sluzby", crumbs=[HOME, SERVICES], service="Weby, e-shopy a vývoj aplikací",
         title="Weby, e-shopy a vývoj aplikací na míru | Advenue digital",
         description="Weby, e-shopy a aplikace na míru, které fungují na mobilu a od prvního dne "
                     "měří výsledky. Aplikace od 25 000 Kč, hotové do 14 dnů."),
    dict(src="tvorba-crm-na-miru", path="/tvorba-crm-na-miru/", kind="service", nav="sluzby",
         crumbs=[HOME, SERVICES], service="Tvorba CRM na míru",
         title="Tvorba CRM na míru bez plateb za uživatele | Advenue digital",
         description="CRM podobné Pipedrivu nebo Raynetu, postavené na míru. Zaplatíte jednou, "
                     "pak jen hosting, ne za každého uživatele. Návratnost do 4 měsíců."),
    dict(src="o-nas", path="/o-nas/", kind="page", nav="o-nas", crumbs=[HOME],
         title="O nás | Advenue digital",
         description="O vaše kampaně se starají seniorní specialisté a komunikujete přímo s nimi, "
                     "bez mezičlánku uprostřed. Digitální agentura z Prahy."),
    dict(src="reference", path="/reference/", kind="page", nav="reference", crumbs=[HOME],
         title="Reference | Advenue digital",
         description="Výběr z našich projektů: weby a kampaně pro absl.cz, SCALL, AutoTarga, "
                     "Livesupp a další. Weby si můžete rovnou proklikat."),
    dict(src="cenik", path="/cenik/", kind="page", nav="cenik", crumbs=[HOME],
         title="Ceník služeb | Advenue digital",
         description="Správa kampaní od 15 000 Kč měsíčně, aplikace na míru od 25 000 Kč. "
                     "Přesnou cenu vám řekneme po auditu zdarma."),
    dict(src="caste-otazky", path="/caste-otazky/", kind="faq", nav=None, crumbs=[HOME],
         title="Časté otázky | Advenue digital",
         description="Kolik stojí správa kampaní, jestli je v ceně rozpočet na reklamu, co obsahuje "
                     "audit zdarma a s kým budete komunikovat."),
    dict(src="kontakt", path="/kontakt/", kind="page", nav="kontakt", crumbs=[HOME],
         title="Kontakt | Advenue digital",
         description="Napište nám, s čím potřebujete pomoct. Ozveme se a úvodní audit uděláme "
                     "zdarma. Advenue digital s.r.o., Jičínská 226/17, Praha 3."),
    dict(src="ochrana-osobnich-udaju", path="/ochrana-osobnich-udaju/", kind="page", nav=None,
         crumbs=[HOME], title="Ochrana osobních údajů | Advenue digital",
         description="Jak nakládáme s údaji, které nám svěříte přes tento web, jaké cookies "
                     "používáme a jaká máte práva."),
    dict(src="navody", path="/navody/", kind="page", nav="navody", crumbs=[HOME],
         title="Návody na marketing krok za krokem | Advenue digital",
         description="Postupy krok za krokem: Google Analytics 4, reklama na Facebooku a Instagramu, "
                     "měření konverzí v Google Ads a Skliku, e-maily."),
    dict(src="navody-nastaveni-google-analytics-4", path="/navody/nastaveni-google-analytics-4/",
         kind="article", nav="navody", crumbs=[HOME, GUIDES],
         title="Jak nastavit Google Analytics 4 | Advenue digital",
         description="Bez měření je marketing jen odhad. Postup, jak GA4 nastavit správně hned "
                     "napoprvé, včetně věcí, na které se často zapomíná."),
    dict(src="navody-reklama-na-facebooku-a-instagramu",
         path="/navody/reklama-na-facebooku-a-instagramu/", kind="article", nav="navody",
         crumbs=[HOME, GUIDES],
         title="Reklama na Facebooku a Instagramu: návod | Advenue digital",
         description="Tlačítko „Propagovat příspěvek“ většinou přinese jen lajky. Postup, jak spustit "
                     "kampaň na Facebooku a Instagramu, která přivádí zákazníky."),
    dict(src="navody-mereni-konverzi-google-ads", path="/navody/mereni-konverzi-google-ads/",
         kind="article", nav="navody", crumbs=[HOME, GUIDES],
         title="Jak měřit konverze z Google Ads | Advenue digital",
         description="Google Ads bez měření konverzí optimalizuje na kliky. S měřením na poptávky "
                     "a objednávky. Dvě cesty, jak ho nastavit."),
    dict(src="navody-mereni-konverzi-sklik", path="/navody/mereni-konverzi-sklik/",
         kind="article", nav="navody", crumbs=[HOME, GUIDES],
         title="Jak nastavit měření konverzí v Skliku | Advenue digital",
         description="Konverzní kód, retargeting a povinný parametr souhlasu. Postup, jak nastavit "
                     "konverze v Skliku, aby se kampaně daly řídit podle výsledků."),
    dict(src="navody-jak-napsat-e-mail-ktery-lide-otevrou",
         path="/navody/jak-napsat-e-mail-ktery-lide-otevrou/", kind="article", nav="navody",
         crumbs=[HOME, GUIDES],
         title="Jak napsat e-mail, který lidé otevřou | Advenue digital",
         description="Odesílatel, předmět, preheader a doručitelnost. Osm věcí, které rozhodují, "
                     "jestli e-mail skončí přečtený, nebo ve spamu."),
]

NOT_FOUND = dict(src="404", path="/404.html", kind="404", nav=None,
                 title="Stránka nenalezena | Advenue digital",
                 description="Tuhle stránku jsme nenašli.")

NAV = [("sluzby", "Služby", "/nase-sluzby/"), ("o-nas", "O nás", "/o-nas/"),
       ("reference", "Reference", "/reference/"), ("cenik", "Ceník služeb", "/cenik/"),
       ("navody", "Návody", "/navody/"), ("kontakt", "Kontakt", "/kontakt/")]

ARROW = ('<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" '
         'aria-hidden="true"><path d="M4 10h11M11 5l5 5-5 5" stroke-linecap="round" '
         'stroke-linejoin="round"/></svg>')


def esc(text):
    return html.escape(text, quote=True)


def plain(fragment):
    """Visible text of an HTML fragment, whitespace collapsed."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


def asset_versions():
    out = {}
    for name in ("site.css", "site.js"):
        digest = hashlib.sha1((SRC / "assets" / name).read_bytes()).hexdigest()[:10]
        out[name] = f"/assets/{name}?v={digest}"
    return out


SERVICE_LINKS = [("s-ppc", "Kampaně pro e-shopy", "/sprava-reklam-v-online-prostredi/"),
                 ("s-hr", "Náborový marketing", "/naborovy-marketing/"),
                 ("s-ai", "Automatizace a AI", "/automatizace-a-ai/"),
                 ("s-mail", "E-mail marketing", "/e-mail-marketing/"),
                 ("s-web", "Weby a aplikace", "/weby-e-shopy-vyvoj-aplikaci/")]


def jump(path):
    """Service switcher shown on the service pages (replaces <!--JUMP--> in a fragment)."""
    links = "\n".join(
        f'        <a class="{cls}" href="{url}"' + (' aria-current="page"' if url == path else "")
        + f">{label}</a>" for cls, label, url in SERVICE_LINKS)
    return f'<nav class="jump" aria-label="Naše služby">\n{links}\n      </nav>'


# Dropdown under "Služby" in the top menu: the three main services.
NAV_SERVICES = [("Správa online kampaní", "/sprava-reklam-v-online-prostredi/"),
                ("Lead generation kampaně", "/generovani-poptavek/"),
                ("Náborový marketing", "/naborovy-marketing/")]

CHEVRON = ('<svg viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" '
           'aria-hidden="true"><path d="M2.5 4.5 6 8l3.5-3.5" stroke-linecap="round" '
           'stroke-linejoin="round"/></svg>')


def header(nav_key, path):
    def link(key, label, url):
        a = f'<a href="{url}"' + (' aria-current="page"' if key == nav_key else "") + f">{label}</a>"
        if key != "sluzby":
            return "      " + a
        sub = "\n".join(
            f'          <a href="{u}"' + (' aria-current="page"' if u == path else "") + f">{l}</a>"
            for l, u in NAV_SERVICES)
        return f"""      <div class="nav-drop">
        {a}<button class="nav-drop-btn" id="nav-drop-btn" type="button" aria-expanded="false" aria-controls="nav-sub" aria-label="Zobrazit služby">{CHEVRON}</button>
        <div class="nav-sub" id="nav-sub">
{sub}
        </div>
      </div>"""
    links = "\n".join(link(*item) for item in NAV)
    return f"""<header class="topbar" id="topbar">
<div class="wrap wrap--wide">
  <nav class="nav" aria-label="Hlavní navigace">
    <a class="brand" href="/" aria-label="Advenue digital, úvod">
      <span>Advenue<small>digital</small></span>
    </a>
    <button class="menu-btn" id="menu-btn" type="button" aria-expanded="false" aria-controls="nav-links" aria-label="Otevřít menu"><span></span><span></span><span></span></button>
    <div class="nav-links" id="nav-links">
{links}
      <a class="btn btn--primary" href="/kontakt/">Chci audit zdarma</a>
    </div>
  </nav>
</div>
</header>"""


FOOTER = """<footer>
  <div class="wrap foot-grid">
    <div>
      <a class="brand" href="/"><span>Advenue<small>digital</small></span></a>
      <p>Kampaně pro e-shopy a generování leadů, náborový marketing, automatizace a AI.</p>
    </div>
    <div>
      <span class="label">Služby</span>
      <a href="/sprava-reklam-v-online-prostredi/">Správa reklam</a>
      <a href="/kampane-pro-e-shopy/">Kampaně pro e-shopy</a>
      <a href="/generovani-poptavek/">Generování poptávek</a>
      <a href="/naborovy-marketing/">Náborový marketing</a>
      <a href="/automatizace-a-ai/">Automatizace a AI</a>
      <a href="/ai-pro-stavebni-firmy/">AI pro stavební firmy</a>
      <a href="/e-mail-marketing/">E-mail marketing</a>
      <a href="/weby-e-shopy-vyvoj-aplikaci/">Weby a aplikace</a>
      <a href="/tvorba-crm-na-miru/">CRM na míru</a>
    </div>
    <div>
      <span class="label">Agentura</span>
      <a href="/o-nas/">O nás</a>
      <a href="/reference/">Reference</a>
      <a href="/cenik/">Ceník služeb</a>
      <a href="/caste-otazky/">Časté otázky</a>
      <a href="/navody/">Návody</a>
      <a href="/kontakt/">Kontakt</a>
      <a href="https://www.linkedin.com/company/advenue/" target="_blank" rel="noopener">LinkedIn</a>
      <a href="https://www.facebook.com/advenuedigi" target="_blank" rel="noopener">Facebook</a>
    </div>
    <div>
      <span class="label">Kontakt</span>
      <address>Advenue digital s.r.o.<br>Jičínská 226/17, 130 00 Praha 3<br>IČO: 14173921</address>
      <a href="/kontakt/">info@advenue.cz</a>
      <a href="/kontakt/">+420 603 765 797</a>
    </div>
  </div>
  <div class="wrap foot">
    <span>© 2026 Advenue digital s.r.o.</span>
    <span class="foot-links"><a href="/ochrana-osobnich-udaju/">Ochrana osobních údajů</a><button type="button" class="link-btn" data-cookie-settings>Nastavení cookies</button><a href="https://advenue.cz">advenue.cz</a></span>
  </div>
</footer>"""

# Consent Mode v2: everything except necessary storage is denied until the visitor decides.
# A stored choice (localStorage "advenue-consent") is applied before GTM loads.
CONSENT_HEAD = """<script>
window.dataLayer = window.dataLayer || [];
function gtag(){dataLayer.push(arguments);}
gtag("consent", "default", {ad_storage: "denied", ad_user_data: "denied", ad_personalization: "denied",
  analytics_storage: "denied", functionality_storage: "granted", security_storage: "granted", wait_for_update: 500});
(function () {
  try {
    var c = JSON.parse(localStorage.getItem("advenue-consent"));
    if (c && c.v === 1) {
      var ads = c.marketing ? "granted" : "denied";
      gtag("consent", "update", {ad_storage: ads, ad_user_data: ads, ad_personalization: ads,
        analytics_storage: c.analytics ? "granted" : "denied"});
      dataLayer.push({event: "consent_ready", consent_analytics: !!c.analytics, consent_marketing: !!c.marketing});
    }
  } catch (e) {}
})();
</script>
"""


def gtm_head():
    if not GTM_ID:
        return ""
    return ("<script>(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':new Date().getTime(),event:'gtm.js'});"
            "var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;"
            "j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);"
            f"}})(window,document,'script','dataLayer','{GTM_ID}');</script>\n")


def gtm_body():
    if not GTM_ID:
        return ""
    return (f'<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={GTM_ID}" '
            'height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>\n')


COOKIE_BAR = """<div class="cookies" id="cookies" role="dialog" aria-modal="false" aria-labelledby="cookies-title" hidden>
  <div class="cookies-box">
    <p class="cookies-title" id="cookies-title">Cookies na tomto webu</p>
    <p>Nezbytné cookies potřebujeme, aby web fungoval. Se statistickými a marketingovými cookies víme, které
      stránky a kampaně fungují. Ty ukládáme jen s vaším souhlasem. <a href="/ochrana-osobnich-udaju/#cookies">Více informací</a></p>
    <form class="cookies-pick" id="cookies-pick" hidden>
      <label><input type="checkbox" checked disabled> <span><b>Nezbytné</b> Bez nich web nefunguje. Vždy zapnuté.</span></label>
      <label><input type="checkbox" name="analytics"> <span><b>Statistické</b> Google Analytics: jak se web používá.</span></label>
      <label><input type="checkbox" name="marketing"> <span><b>Marketingové</b> Google Ads, Sklik a Meta: měření a cílení reklamy.</span></label>
    </form>
    <div class="cookies-actions">
      <button type="button" class="btn btn--primary" data-consent="all">Přijmout vše</button>
      <button type="button" class="btn btn--ghost" data-consent="none">Odmítnout</button>
      <button type="button" class="btn btn--ghost" data-consent="pick" id="cookies-pick-btn">Nastavení</button>
    </div>
  </div>
</div>"""

NOT_FOUND_BODY = f"""  <div class="wrap">
    <header class="page-head">
      <p class="label">Chyba 404</p>
      <h1>Tuhle stránku jsme nenašli</h1>
      <p class="lead">Adresa se mohla změnit, nebo v ní je překlep. Zkuste začít od úvodu, nebo nám rovnou napište.</p>
      <nav class="jump" aria-label="Kam dál">
        <a class="s-ppc" href="/sprava-reklam-v-online-prostredi/">Výkonnostní marketing</a>
        <a class="s-mail" href="/e-mail-marketing/">E-mail marketing</a>
        <a class="s-web" href="/weby-e-shopy-vyvoj-aplikaci/">Weby a aplikace</a>
        <a class="s-web" href="/navody/">Návody</a>
      </nav>
    </header>
    <div class="cta-band">
      <h2>Hledáte, jak získat víc poptávek? Začněte auditem zdarma.</h2>
      <a class="btn btn--primary" href="/kontakt/">Chci audit zdarma
        {ARROW}
      </a>
    </div>
    <p><a class="more" href="/">← Zpět na úvod</a></p>
  </div>
"""


def organization():
    return {
        "@type": "ProfessionalService",
        "@id": ORG_ID,
        "name": "Advenue digital s.r.o.",
        "alternateName": SITE_NAME,
        "description": "Kampaně pro e-shopy a generování leadů, náborový marketing, "
                       "automatizace a AI, e-mail marketing, weby a aplikace.",
        "url": DOMAIN + "/",
        "image": OG_IMAGE,
        "email": "info@advenue.cz",
        "telephone": "+420603765797",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": "Jičínská 226/17",
            "addressLocality": "Praha 3 – Žižkov",
            "postalCode": "130 00",
            "addressCountry": "CZ",
        },
        "identifier": {"@type": "PropertyValue", "propertyID": "IČO", "value": "14173921"},
        "areaServed": {"@type": "Country", "name": "Česká republika"},
        "sameAs": [LINKEDIN, FACEBOOK],
    }


def breadcrumbs(page, h1):
    trail = page.get("crumbs", []) + [(h1, page["path"])]
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "item": DOMAIN + path}
            for i, (name, path) in enumerate(trail, 1)
        ],
    }


def structured_data(page, body, h1):
    url = DOMAIN + page["path"]
    publisher = {"@type": "Organization", "@id": ORG_ID, "name": "Advenue digital s.r.o.",
                 "url": DOMAIN + "/"}
    kind = page["kind"]
    if kind == "404":
        return None
    if kind == "home":
        graph = [organization(), {
            "@type": "WebSite", "@id": DOMAIN + "/#web", "url": DOMAIN + "/", "name": SITE_NAME,
            "inLanguage": "cs", "publisher": {"@id": ORG_ID}}]
    else:
        graph = [breadcrumbs(page, h1)]
    if kind == "service":
        service = {"@type": "Service", "name": page["service"], "serviceType": page["service"],
                   "url": url, "description": page["description"], "provider": publisher,
                   "areaServed": {"@type": "Country", "name": "Česká republika"}}
        if page.get("min_price"):
            service["offers"] = {"@type": "Offer", "priceSpecification": {
                "@type": "PriceSpecification", "minPrice": page["min_price"], "priceCurrency": "CZK"}}
        graph.append(service)
    questions = re.findall(r"<summary>(.*?)</summary>\s*<p>(.*?)</p>", body, re.S)
    if kind == "faq" and not questions:
        sys.exit("FAQ page has no <summary>/<p> pairs")
    if questions and kind in ("faq", "service"):
        graph.append({"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": plain(q),
             "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in questions]})
    if kind == "article":
        graph.append({"@type": "Article", "headline": h1, "description": page["description"],
                      "image": OG_IMAGE, "datePublished": PUBLISHED, "dateModified": MODIFIED,
                      "inLanguage": "cs", "mainEntityOfPage": url,
                      "author": {"@type": "Organization", "name": SITE_NAME, "url": DOMAIN + "/"},
                      "publisher": publisher})
    data = {"@context": "https://schema.org", "@graph": graph}
    return json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")


def render(page, assets):
    body = NOT_FOUND_BODY if page["kind"] == "404" else (
        SRC / "pages" / f"{page['src']}.html").read_text(encoding="utf-8")
    body = body.replace("<!--JUMP-->", jump(page.get("jump", page["path"])))
    h1s = re.findall(r"<h1[^>]*>(.*?)</h1>", body, re.S)
    if len(h1s) != 1:
        sys.exit(f"{page['src']}: expected exactly one <h1>, found {len(h1s)}")
    h1 = plain(h1s[0])
    canonical = DOMAIN + page["path"]
    robots = ('<meta name="robots" content="noindex, nofollow">\n'
              if not INDEXABLE or page["kind"] == "404" else "")
    canonical_tag = "" if page["kind"] == "404" else f'<link rel="canonical" href="{canonical}">\n'
    og_type = "article" if page["kind"] == "article" else "website"
    preload = ('<link rel="preload" as="image" href="/assets/hero.jpg" fetchpriority="high">\n'
               if page["kind"] == "home" else "")
    ld = structured_data(page, body, h1)
    ld_tag = f'<script type="application/ld+json">\n{ld}\n</script>\n' if ld else ""
    out = f"""<!doctype html>
<html lang="cs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
{CONSENT_HEAD}{gtm_head()}<title>{esc(page['title'])}</title>
<meta name="description" content="{esc(page['description'])}">
{robots}{canonical_tag}<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:locale" content="cs_CZ">
<meta property="og:title" content="{esc(page['title'])}">
<meta property="og:description" content="{esc(page['description'])}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{OG_IMAGE}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Advenue digital – marketing, který se dá spočítat">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Rubik:wght@300;500;700&family=Roboto:wght@400;500&family=Roboto+Mono:wght@500&display=swap">
<link rel="stylesheet" href="{assets['site.css']}">
{preload}{ld_tag}</head>
<body>
{gtm_body()}{header(page['nav'], page['path'])}

<main>
{body.rstrip()}
</main>

{FOOTER}

{COOKIE_BAR}

<script src="{assets['site.js']}" defer></script>
</body>
</html>
"""
    if BASE:  # serve from a sub-folder: prefix every root-relative link and asset
        out = re.sub(r'((?:href|src)=")/(?!/)', rf"\1{BASE}/", out)
    return out


def write(rel, text):
    target = DIST / rel.lstrip("/")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def main():
    # Files are overwritten, never deleted: after renaming a page, build into a fresh
    # folder (OUT_DIR=...) so no stale copy of the old URL is left behind.
    shutil.copytree(SRC / "assets", DIST / "assets", dirs_exist_ok=True)
    shutil.copytree(SRC / "static", DIST, dirs_exist_ok=True)
    assets = asset_versions()
    for page in PAGES:
        if len(page["title"]) > 60:
            sys.exit(f"{page['path']}: title is {len(page['title'])} chars (max 60)")
        if len(page["description"]) > 155:
            sys.exit(f"{page['path']}: description is {len(page['description'])} chars (max 155)")
        write(page["path"] + "index.html", render(page, assets))
    write("/404.html", render(NOT_FOUND, assets))

    urls = "\n".join(f"  <url><loc>{DOMAIN}{p['path']}</loc></url>" for p in PAGES)
    write("/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "\n</urlset>\n")
    if INDEXABLE:
        robots = f"User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}/sitemap.xml\n"
    else:  # preview: crawlers may fetch pages, but every page carries noindex
        robots = "# Preview build: pages carry noindex. No sitemap on purpose.\nUser-agent: *\nAllow: /\n"
    write("/robots.txt", robots)
    print(f"Built {len(PAGES)} pages + 404 into dist/  |  SITE_ENV={SITE_ENV}  |  "
          f"{'INDEXABLE (production)' if INDEXABLE else 'NOINDEX (preview)'}"
          + (f"  |  BASE_PATH={BASE}" if BASE else ""))


if __name__ == "__main__":
    main()
