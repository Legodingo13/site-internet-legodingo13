import urllib.request
import json
import html
import os
import shutil
import re
import base64
import unicodedata
import xml.etree.ElementTree as ET
from urllib.parse import quote, urlsplit
from datetime import datetime, timezone


# =========================================================
# LIENS ET PARAMÈTRES
# =========================================================

DISCORD_INVITE = "ujHH2bNzhn"
YOUTUBE_URL = "https://www.youtube.com/@Legodingo13"
YOUTUBE_CHANNEL_ID = "UC_1T2zJa_uOU2xNeQHdPutQ"
YOUTUBE_FEED_URL = f"https://www.youtube.com/feeds/videos.xml?channel_id={YOUTUBE_CHANNEL_ID}"
SOCIALCOUNTS_URL = (
    "https://socialcounts.org/"
    "youtube-live-subscriber-count/"
    + YOUTUBE_CHANNEL_ID
)
FOE_URL = "https://fr0.forgeofempires.com/page/"
GUNS_URL = "https://guns.lol/legodingo13"
INSTAGRAM_URL = "https://www.instagram.com/legodingo13/"

# Sites tiers Forge of Empires
FOE_WIKI_URL = "https://fr.wiki.forgeofempires.com/index.php?title=Accueil"
FORGEDB_URL = "https://foestats.com/"
FOE_SCOREDB_URL = "https://foe.scoredb.io/Worlds"
FOE_DATA_URL = "https://foe-data.ovh/"
BANANA_FOE_URL = "https://foe-for-bananas.com/fr/"
BANANA_DB_URL = "https://foe-buildings-database.streamlit.app/"
FOE_TOOLS_URL = "https://foe.tools/fr/"
UNOFFICIAL_WIKI_URL = "https://forgeofempires.wiki/"
SATURNE_URL = "https://foe-saturne.jimdofree.com/"
FOE_OFFICIAL_DISCORD_URL = "https://discord.com/invite/EFcGBJcvGz"

# Extensions
FOE_HAMMER_URL = "https://chromewebstore.google.com/detail/forge-hammer/kmicglnhmpaebfcoiojigbnepklclboa?hl=fr"
FOE_HELPER_URL = "https://foe-helper.com/"

# Chaînes YouTube tierces
UBERNERD14_URL = "https://www.youtube.com/@UBERnerd14"
SENSHI_URL = "https://www.youtube.com/@drikanorrin9697"
PIXELPULSE_URL = "https://www.youtube.com/@PixelVibes63"
MOOINGCAT_URL = "https://www.youtube.com/@MooingCatFoE"
GUIGEEKS_URL = "https://www.youtube.com/@GuigeekX"
ZOUMA_URL = "https://www.youtube.com/@PassionFoeforgeofempire"
LINNUN_URL = "https://www.youtube.com/@LinnunFoE"

SITE_BASE = "https://legodingo13.github.io/site-internet-legodingo13/"

# Compteur de vues public et gratuit (Page Views API)
PAGEVIEWS_SITE = "legodingo13.github.io"
# Clé historique conservée volontairement pour ne pas remettre les compteurs à zéro après le renommage du dépôt.
PAGEVIEWS_BASE_PATH = "/serveur-discord-legodingo13"
PAGEVIEWS_INSTALL_PATH = PAGEVIEWS_BASE_PATH + "/__shortcut_installations__"
PAGEVIEWS_API_BASE = "https://page-views-api.ratneshc.com/api/v1"

# Cache en mémoire pendant la génération : évite de relire plusieurs fois le même compteur.
_PAGEVIEWS_BUILD_CACHE = {}
PAGEVIEWS_SNAPSHOT_FILE = "pageviews-snapshot.json"

def read_pageviews_config():
    if not os.path.isfile("pageviews-config.json"):
        return ""
    with open("pageviews-config.json", encoding="utf-8") as file:
        config = json.load(file)
    value = config.get("backend_url", "")
    if not isinstance(value, str):
        raise ValueError("backend_url doit être une chaîne")
    value = value.strip().rstrip("/")
    if value:
        url = urlsplit(value)
        if url.scheme != "https" or not url.netloc or url.path or url.query or url.fragment or url.username or url.password:
            raise ValueError("backend_url doit être l'origine HTTPS du Worker, sans chemin")
    return value

PAGEVIEWS_BACKEND = read_pageviews_config()
PAGEVIEWS_SOURCE = PAGEVIEWS_BACKEND or PAGEVIEWS_API_BASE

def valid_pageviews(value):
    return type(value) is int and 0 <= value <= 9007199254740991

def load_pageviews_snapshot():
    try:
        with open(PAGEVIEWS_SNAPSHOT_FILE, encoding="utf-8") as file:
            saved = json.load(file)
        if saved.get("source") == PAGEVIEWS_SOURCE and isinstance(saved.get("entries"), dict):
            return {k:v for k,v in saved["entries"].items() if isinstance(v,dict) and valid_pageviews(v.get("value")) and isinstance(v.get("at"),str)}
    except (OSError, ValueError, AttributeError):
        pass
    return {}

_PAGEVIEWS_SNAPSHOT = load_pageviews_snapshot()

# Google Search Console :
# - méthode recommandée avec ce site GitHub Pages : propriété « Préfixe d’URL » ;
# - soit définir GOOGLE_SITE_VERIFICATION dans l’environnement ;
# - soit créer un fichier google-site-verification.txt contenant uniquement le jeton ;
# - soit déposer directement le fichier HTML googleXXXXXXXX.html fourni par Google à côté de update.py
#   (il sera automatiquement copié dans _site plus bas).
def read_google_site_verification():
    value = str(os.environ.get("GOOGLE_SITE_VERIFICATION", "") or "").strip()
    if value:
        return value
    path = "google-site-verification.txt"
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as file:
                return file.read().strip()
        except Exception:
            pass
    return ""


GOOGLE_SITE_VERIFICATION = read_google_site_verification()
GOOGLE_META = (
    f'<meta name="google-site-verification" content="{html.escape(GOOGLE_SITE_VERIFICATION, quote=True)}">'
    if GOOGLE_SITE_VERIFICATION
    else "<!-- Google Search Console : vérification non encore configurée -->"
)


# =========================================================
# FONCTIONS DE DONNÉES
# =========================================================

def format_number(value):
    try:
        return f"{int(value):,}".replace(",", " ")
    except (TypeError, ValueError):
        return str(value)


def get_pageview_fallback(path):
    """Lecture sans incrément. Le dernier snapshot réussi survit aux builds en panne."""
    if path in _PAGEVIEWS_BUILD_CACHE:
        return _PAGEVIEWS_BUILD_CACHE[path]
    result = _PAGEVIEWS_SNAPSHOT.get(path)
    if os.environ.get("DISABLE_PAGEVIEWS_BUILD_FETCH", "").lower() not in {"1", "true", "yes", "on"}:
        query = "path=" + quote(path, safe="")
        if not PAGEVIEWS_BACKEND:
            query = "site=" + quote(PAGEVIEWS_SITE, safe="") + "&" + query
        request = urllib.request.Request(f"{PAGEVIEWS_SOURCE}/views?{query}", headers={"User-Agent":"Legodingo13-Site-Builder/5.0", "Accept":"application/json", "Cache-Control":"no-cache"})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                payload = json.loads(response.read().decode("utf-8"))
            value = payload.get("views")
            if not valid_pageviews(value):
                raise ValueError("Compteur invalide")
            result = {"value":value,"at":datetime.now(timezone.utc).isoformat()}
            _PAGEVIEWS_SNAPSHOT[path] = result
            print(f"PageViews LIVE {path}: {value}")
        except Exception as exc:
            print(f"PageViews FALLBACK {path}: {exc}; snapshot={'oui' if result else 'non'}")
    _PAGEVIEWS_BUILD_CACHE[path] = result
    return result

def save_pageviews_snapshot():
    with open(PAGEVIEWS_SNAPSHOT_FILE, "w", encoding="utf-8") as file:
        json.dump({"source":PAGEVIEWS_SOURCE,"entries":_PAGEVIEWS_SNAPSHOT},file,ensure_ascii=False,indent=2)

def pageviews_markup(path, extra_paths=()):
    item = get_pageview_fallback(path)
    for p in extra_paths:
        get_pageview_fallback(p)
    entries = {p:_PAGEVIEWS_SNAPSHOT[p] for p in (path,*extra_paths) if p in _PAGEVIEWS_SNAPSHOT}
    value = item["value"] if item else None
    attrs = {"view-site":PAGEVIEWS_SITE,"view-path":path,"view-backend":PAGEVIEWS_BACKEND,
             "view-fallback":"" if value is None else str(value),"view-fallback-at":item["at"] if item else "",
             "view-snapshot":json.dumps(entries,ensure_ascii=False,separators=(",",":"))}
    attributes = " ".join(f'data-{k}="{html.escape(v,quote=True)}"' for k,v in attrs.items())
    text = "…" if value is None else format_number(value)
    return f'''<div class="page-view-counter" {attributes} aria-label="Nombre de vues de cette page" title="Nombre de vues de cette page"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 5c-5.5 0-9.6 4.6-10.8 6.2a1.3 1.3 0 0 0 0 1.6C2.4 14.4 6.5 19 12 19s9.6-4.6 10.8-6.2a1.3 1.3 0 0 0 0-1.6C21.6 9.6 17.5 5 12 5Zm0 11a4 4 0 1 1 0-8 4 4 0 0 1 0 8Zm0-2.2a1.8 1.8 0 1 0 0-3.6 1.8 1.8 0 0 0 0 3.6Z"/></svg><span class="page-view-number">{text}</span></div>'''

def read_previous_youtube_count():
    if not os.path.exists("last-update.txt"):
        return None

    try:
        with open("last-update.txt", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("Abonnés YouTube :"):
                    value = line.split(":", 1)[1].strip()
                    if value not in ("", "indisponible", "inconnu"):
                        return value
    except Exception:
        pass

    return None


def get_youtube_subscribers():
    previous_count = read_previous_youtube_count()

    try:
        request = urllib.request.Request(
            SOCIALCOUNTS_URL,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/140.0 Safari/537.36"
                ),
                "Accept": (
                    "text/html,application/xhtml+xml,"
                    "application/xml;q=0.9,*/*;q=0.8"
                ),
                "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
            },
        )

        with urllib.request.urlopen(request, timeout=30) as response:
            page = response.read().decode("utf-8", errors="ignore")

        patterns = [
            r"Legodingo13(?:&#x27;|['’])s YouTube presence with\s*([\d,\s]+)\s*subscribers",
            r"Legodingo13.*?YouTube presence with\s*([\d,\s]+)\s*subscribers",
            r"with\s*([\d,\s]+)\s*subscribers\s+and\s+[\d,\s]+\s+videos",
        ]

        for pattern in patterns:
            match = re.search(pattern, page, flags=re.IGNORECASE | re.DOTALL)
            if match:
                number = re.sub(r"[^\d]", "", match.group(1))
                if number:
                    return format_number(int(number))

        json_patterns = [
            r'"subscriberCount"\s*:\s*"?(\d+)"?',
            r'"subscribers"\s*:\s*"?(\d+)"?',
            r'"subscriber_count"\s*:\s*"?(\d+)"?',
        ]

        for pattern in json_patterns:
            match = re.search(pattern, page, flags=re.IGNORECASE)
            if match:
                return format_number(int(match.group(1)))

        print("SocialCounts a répondu, mais le nombre d'abonnés n'a pas été trouvé.")

    except Exception as error:
        print("Impossible de lire SocialCounts :", error)

    if previous_count:
        return previous_count

    return "indisponible"


def get_latest_youtube_videos(limit=4):
    """Récupère automatiquement les dernières vidéos publiques de la chaîne via le flux RSS YouTube.

    Aucun token ni clé API n'est nécessaire. Le flux est lu au moment où update.py génère le site.
    En cas d'indisponibilité temporaire de YouTube, la page reste générée sans bloquer le reste du site.
    """
    try:
        request = urllib.request.Request(
            YOUTUBE_FEED_URL,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/140.0 Safari/537.36"
                ),
                "Accept": "application/atom+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
            },
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = response.read()

        root = ET.fromstring(payload)
        namespaces = {
            "atom": "http://www.w3.org/2005/Atom",
            "yt": "http://www.youtube.com/xml/schemas/2015",
        }

        videos = []
        for entry in root.findall("atom:entry", namespaces):
            video_id = (entry.findtext("yt:videoId", default="", namespaces=namespaces) or "").strip()
            title = (entry.findtext("atom:title", default="Vidéo YouTube", namespaces=namespaces) or "Vidéo YouTube").strip()
            published = (entry.findtext("atom:published", default="", namespaces=namespaces) or "").strip()
            if not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", video_id):
                continue
            videos.append({
                "id": video_id,
                "title": title,
                "published": published,
                "url": f"https://www.youtube.com/watch?v={video_id}",
            })
            if len(videos) >= max(1, int(limit)):
                break
        return videos
    except Exception as error:
        print("Impossible de lire le flux RSS YouTube :", error)
        return []


def youtube_video_id_from_url(value):
    """Extrait l'identifiant d'une vidéo depuis les formats d'URL YouTube habituels."""
    value = str(value or "").strip()
    if not value:
        return ""

    patterns = [
        r"(?:youtube\.com|youtube-nocookie\.com)/(?:watch\?(?:[^#\s]*&)?v=|shorts/|embed/|live/)([A-Za-z0-9_-]{6,20})",
        r"youtu\.be/([A-Za-z0-9_-]{6,20})",
        r"(?:^|[?&])v=([A-Za-z0-9_-]{6,20})(?:&|$)",
    ]

    for pattern in patterns:
        match = re.search(pattern, value, flags=re.IGNORECASE)
        if match:
            return match.group(1)

    if re.fullmatch(r"[A-Za-z0-9_-]{6,20}", value):
        return value

    return ""


def load_youtube_fallback_videos(limit=4):
    """Lit les 4 vidéos choisies manuellement comme solution de secours."""
    path = "youtube-fallbacks.json"
    if not os.path.exists(path):
        return []

    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
    except Exception as error:
        print("Impossible de lire youtube-fallbacks.json :", error)
        return []

    urls = data.get("videos", []) if isinstance(data, dict) else []
    if not isinstance(urls, list):
        return []

    result = []
    seen = set()

    for index, url in enumerate(urls[:max(1, int(limit))], start=1):
        video_id = youtube_video_id_from_url(url)
        if not video_id or video_id in seen:
            continue

        seen.add(video_id)
        result.append({
            "id": video_id,
            "title": f"Vidéo sélectionnée par Legodingo13 {index}",
            "published": "",
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "source": "fallback",
        })

    return result


def merge_youtube_videos(recent_videos, fallback_videos, limit=4):
    """Garde les vidéos récentes puis complète les places manquantes avec les secours."""
    result = []
    seen = set()

    for video in list(recent_videos or []) + list(fallback_videos or []):
        if not isinstance(video, dict):
            continue

        video_id = str(video.get("id", "") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", video_id):
            continue
        if video_id in seen:
            continue

        seen.add(video_id)
        clean = dict(video)
        clean.setdefault("source", "recent")
        result.append(clean)

        if len(result) >= max(1, int(limit)):
            break

    return result


# =========================================================
# STATISTIQUES DISCORD
# =========================================================

discord_url = (
    "https://discord.com/api/v10/invites/"
    + DISCORD_INVITE
    + "?with_counts=true"
)

discord_request = urllib.request.Request(
    discord_url,
    headers={"User-Agent": "Mozilla/5.0"},
)

try:
    with urllib.request.urlopen(discord_request, timeout=15) as response:
        discord_data = json.loads(response.read().decode("utf-8"))
except Exception as error:
    print("Discord indisponible ; conservation des dernières statistiques connues :", error)
    discord_data = {}
    try:
        with open("last-update.txt", encoding="utf-8") as file:
            for line in file:
                for label,key in (("Membres Discord :", "approximate_member_count"), ("En ligne Discord :", "approximate_presence_count")):
                    if line.startswith(label):
                        discord_data[key] = line.split(":",1)[1].strip()
    except OSError:
        pass

guild = discord_data.get("guild", {})
guild_name = html.escape(guild.get("name", "Legodingo13 - Serv FOE FR"))
member_count = format_number(discord_data.get("approximate_member_count", "inconnu"))
online_count = format_number(discord_data.get("approximate_presence_count", "inconnu"))


# =========================================================
# STATISTIQUES YOUTUBE
# =========================================================

youtube_subscribers = get_youtube_subscribers()
youtube_recent_videos = get_latest_youtube_videos(4)
youtube_fallback_videos = load_youtube_fallback_videos(4)
youtube_videos = merge_youtube_videos(youtube_recent_videos, youtube_fallback_videos, 4)
youtube_uses_fallback = any(video.get("source") == "fallback" for video in youtube_videos)
youtube_display = (
    "Compteur temporairement indisponible"
    if youtube_subscribers == "indisponible"
    else f"{youtube_subscribers} abonnés"
)


# =========================================================
# DATE
# =========================================================

updated = datetime.now(timezone.utc).strftime("%d/%m/%Y à %H:%M UTC")


# =========================================================
# STYLE COMMUN À TOUT LE SITE
# =========================================================

CSS = r"""
* { box-sizing: border-box; }
html { min-height: 100%; }
html, body { cursor: url("cursor_default.cur"), auto; }
body * { cursor: inherit; }
a, a *, button, button * { cursor: url("cursor_hover.cur"), pointer !important; }

body {
    margin: 0;
    min-height: 100vh;
    font-family: Arial, Helvetica, sans-serif;
    color: white;
    background:
        linear-gradient(rgba(6,10,18,.43), rgba(6,10,18,.76)),
        url("fond.png") center / cover no-repeat fixed;
    padding: 40px 20px;
}

.page { width: 100%; max-width: 1080px; margin: 0 auto; }
.card {
    position: relative;
    width: 100%;
    background: linear-gradient(145deg, rgba(17,21,31,.91), rgba(31,20,18,.87));
    border: 1px solid rgba(255,210,130,.23);
    border-radius: 28px;
    overflow: hidden;
    box-shadow: 0 30px 90px rgba(0,0,0,.58);
    backdrop-filter: blur(8px);
}
.card::before {
    content: "";
    position: absolute;
    top: 0; left: 10%; right: 10%; height: 2px;
    background: linear-gradient(90deg, transparent, rgba(255,177,73,.9), transparent);
}

.site-head { text-align: center; padding: 30px 32px 16px; }
.logo { width: 165px; max-width: 72%; height: auto; display: block; margin: 0 auto 14px; filter: drop-shadow(0 8px 15px rgba(0,0,0,.42)); }
.badge {
    display: inline-block;
    padding: 8px 17px;
    border-radius: 999px;
    background: rgba(202,112,33,.20);
    border: 1px solid rgba(255,183,82,.40);
    color: #ffd69a;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 1px;
}

.nav {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    justify-content: center;
    margin-top: 18px;
}
.nav a {
    text-decoration: none;
    color: #eceff5;
    padding: 10px 16px;
    border-radius: 11px;
    border: 1px solid rgba(255,255,255,.10);
    background: rgba(255,255,255,.055);
    font-weight: 700;
    font-size: 14px;
    transition: .2s ease;
}
.nav a:hover { transform: translateY(-2px); background: rgba(255,255,255,.10); border-color: rgba(255,210,130,.35); }
.nav a.active { color: #1d160f; background: linear-gradient(135deg,#ffd493,#e8a34b); border-color: transparent; }

.content { padding: 18px 38px 38px; text-align: center; }
h1 { margin: 8px 0 0; font-size: clamp(34px,5vw,56px); line-height: 1.05; text-shadow: 0 4px 20px rgba(0,0,0,.55); }
h2 { margin: 10px 0 16px; }
.gold { color: #ffd493; }
.lead { max-width: 820px; margin: 18px auto 28px; color: #e7e3df; font-size: 16px; line-height: 1.7; }

.discord-presentation-image {
    display: block;
    width: min(100%, 980px);
    height: auto;
    margin: 10px auto 28px;
    border-radius: 24px;
    box-shadow: 0 18px 45px rgba(0,0,0,.38);
}

.stats { display: grid; grid-template-columns: repeat(2,1fr); gap: 24px; margin: 26px 0; }
.stat {
    padding: 30px 20px;
    border-radius: 20px;
    background: linear-gradient(145deg,rgba(255,255,255,.075),rgba(255,255,255,.035));
    border: 1px solid rgba(255,255,255,.09);
}
.number { display: block; margin-bottom: 9px; font-size: clamp(42px,6vw,62px); line-height: 1; font-weight: 800; }
.label { color: #d4d7de; font-size: 16px; }
.online-dot { display:inline-block; width:10px; height:10px; margin-right:7px; border-radius:50%; background:#3ba55d; box-shadow:0 0 8px rgba(59,165,93,.8); }

.primary-button {
    display: inline-block;
    padding: 15px 27px;
    border-radius: 14px;
    text-decoration: none;
    color: white;
    font-size: 17px;
    font-weight: 700;
    background: linear-gradient(135deg,#5865F2,#7289da);
    box-shadow: 0 12px 30px rgba(88,101,242,.35);
    transition: .2s ease;
}
.primary-button:hover { transform: translateY(-3px); box-shadow:0 17px 35px rgba(88,101,242,.45); }

.youtube-summary {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 24px;
    align-items: stretch;
    margin: 26px 0 30px;
}
.youtube-summary .stat { margin: 0; }
.youtube-channel-action {
    margin: 0;
    min-height: 100%;
    padding: 30px 20px;
    border-radius: 20px;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    text-decoration: none;
    color: white;
    font-size: clamp(22px, 2.4vw, 28px);
    font-weight: 900;
    line-height: 1.2;
    background: linear-gradient(135deg,#5865F2,#7289da);
    border: 1px solid rgba(255,255,255,.14);
    box-shadow: 0 12px 30px rgba(88,101,242,.35);
    transition: transform .2s ease, border-color .2s ease, background .2s ease, box-shadow .2s ease;
}
.youtube-channel-action:hover {
    transform: translateY(-3px);
    border-color: rgba(255,255,255,.24);
    background: linear-gradient(135deg,#6571f4,#7d92df);
    box-shadow: 0 17px 35px rgba(88,101,242,.48);
}
.youtube-latest {
    margin: 10px 0 34px;
    text-align: left;
}
.youtube-latest-title {
    margin: 0 0 7px;
    text-align: center;
    font-size: 28px;
}
.youtube-latest-subtitle {
    margin: 0 auto 17px;
    text-align: center;
    color: #bfc5cf;
    font-size: 14px;
    line-height: 1.55;
}
.youtube-carousel {
    position: relative;
    padding: 0 64px;
}
.youtube-video-track {
    display: flex;
    gap: 16px;
    overflow-x: auto;
    scroll-snap-type: x mandatory;
    scroll-behavior: smooth;
    scrollbar-width: none;
    overscroll-behavior-x: contain;
    touch-action: pan-x pan-y;
}
.youtube-video-track::-webkit-scrollbar { display: none; }
.youtube-video-card {
    flex: 0 0 calc((100% - 16px) / 2);
    min-width: 0;
    scroll-snap-align: start;
    border-radius: 17px;
    overflow: hidden;
    background: rgba(255,255,255,.055);
    border: 1px solid rgba(255,255,255,.10);
}
.youtube-video-frame {
    position: relative;
    width: 100%;
    aspect-ratio: 16 / 9;
    background: #000;
}
.youtube-video-frame iframe {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    border: 0;
}
.youtube-video-title {
    display: block;
    padding: 12px 14px 14px;
    color: #f3f5f8;
    text-decoration: none;
    font-weight: 700;
    line-height: 1.35;
    min-height: 62px;
}
.youtube-video-title:hover { color: #ffd493; }
.youtube-video-empty {
    padding: 28px;
    border-radius: 16px;
    background: rgba(255,255,255,.04);
    border: 1px solid rgba(255,255,255,.09);
    color: #cbd0d8;
    text-align: center;
}

.gold-button { background: linear-gradient(135deg,#c47a2b,#f0b45c); color:#1b130d; box-shadow:0 12px 30px rgba(196,122,43,.25); }

.grid { display:grid; grid-template-columns:repeat(3,1fr); gap:18px; margin-top:24px; }
.grid.two { grid-template-columns: repeat(2,1fr); }
.tile {
    min-height: 185px;
    padding: 24px 18px;
    border-radius: 18px;
    text-decoration: none;
    color: white;
    display:flex;
    flex-direction:column;
    align-items:center;
    justify-content:center;
    background: rgba(255,255,255,.055);
    border: 1px solid rgba(255,255,255,.10);
    transition:.2s ease;
}
.tile:hover { transform:translateY(-4px); background:rgba(255,255,255,.09); border-color:rgba(255,210,130,.42); }
.tile-logo { display:block; object-fit:contain; margin:0 auto 12px; filter:drop-shadow(0 5px 10px rgba(0,0,0,.35)); transition:.2s; }
.tile:hover .tile-logo { transform:scale(1.07); }
.youtube-logo { width:92px; height:58px; }
.instagram-logo { width:92px; height:92px; }
.discord-official-logo { width:96px; height:96px; }
.foe-logo { width:90px; height:70px; }
.guns-logo { width:92px; height:92px; }
.server-logo-small { width:100px; height:auto; }
.profile-tableau-logo { width:110px; height:110px; object-fit:contain; }
.tutorials-logo { width:110px; height:110px; object-fit:contain; }

.section-block { margin-top: 44px; }
.section-block:first-of-type { margin-top: 30px; }
.section-title {
    margin: 0 0 8px;
    font-size: 28px;
    color: #ffffff;
}
.section-subtitle {
    max-width: 820px;
    margin: 0 auto 18px;
    color: #bfc5cf;
    font-size: 14px;
    line-height: 1.55;
}
.third-party-logo {
    width: 96px;
    height: 88px;
    object-fit: contain;
}
.third-party-logo.wide {
    width: 108px;
    height: 82px;
}
.third-party-logo.small {
    width: 82px;
    height: 82px;
}
.external-badge {
    display: inline-block;
    margin-top: 10px;
    padding: 5px 9px;
    border-radius: 999px;
    border: 1px solid rgba(255,212,147,.22);
    background: rgba(255,212,147,.07);
    color: #d9c39f;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: .35px;
}
.tile-title { font-size:19px; font-weight:700; margin-bottom:7px; }
.tile-detail { color:#c4c9d2; font-size:14px; line-height:1.45; }
.tile-count { color:#ffd493; font-size:25px; font-weight:800; margin-bottom:7px; }


/* =========================================================
   ACCUEIL — MENUS DEROULANTS À FOND CONTINU
   ========================================================= */

.home-menu-accordion {
    display: grid;
    gap: 0;
    width: 100%;
    margin-top: 30px;
    overflow: hidden;
    border-top: 1px solid rgba(255,255,255,.08);
    border-bottom: 1px solid rgba(255,255,255,.08);
}
.home-menu-section {
    border-top: 1px solid rgba(255,255,255,.04);
}
.home-menu-section:first-child {
    border-top: 0;
}
.home-menu-trigger {
    width: 100%;
    min-height: 108px;
    position: relative;
    overflow: hidden;
    border: 0;
    padding: 24px 22px;
    color: #fff;
    text-align: center;
    background: #17191d;
}
.home-menu-bg {
    position: absolute;
    inset: 0;
    background-repeat: no-repeat;
    transition: opacity 1.8s ease-in-out;
}
.home-menu-bg-a { opacity: 1; }
.home-menu-bg-b { opacity: 0; }
.home-menu-shade {
    position: absolute;
    inset: 0;
    z-index: 1;
    background:
        linear-gradient(90deg, rgba(19,19,19,.78), rgba(56,40,28,.20), rgba(19,19,19,.78)),
        linear-gradient(180deg, rgba(12,13,16,.22), rgba(12,13,16,.30));
}
.home-menu-section.is-open .home-menu-shade {
    background:
        linear-gradient(90deg, rgba(20,19,18,.73), rgba(97,68,43,.12), rgba(20,19,18,.73)),
        linear-gradient(180deg, rgba(12,13,16,.18), rgba(12,13,16,.24));
}
.home-menu-title {
    position: relative;
    z-index: 2;
    display: block;
    font-size: 29px;
    font-weight: 850;
    line-height: 1.15;
    text-shadow: 0 4px 16px rgba(0,0,0,.48);
}
.home-menu-title::before,
.home-menu-title::after {
    content: "";
    display: inline-block;
    width: 74px;
    max-width: 10vw;
    height: 1px;
    margin: 0 16px 9px;
    background: linear-gradient(90deg, transparent, #d9a35a);
}
.home-menu-title::after {
    background: linear-gradient(90deg, #d9a35a, transparent);
}
.home-menu-panel[hidden] { display: none; }
.home-menu-panel {
    padding: 16px 2px 24px;
}
.home-menu-description {
    margin: 0 0 18px;
    padding: 13px 15px;
    color: #d5dae0;
    line-height: 1.5;
    text-align: left;
    background: linear-gradient(90deg, rgba(255,212,147,.05), rgba(255,255,255,.02));
    border-left: 3px solid rgba(240,180,92,.55);
    border-radius: 12px;
}
.home-menu-panel .grid {
    margin-top: 0;
}

@media (max-width: 820px) {
    .home-menu-title { font-size: 24px; }
}

@media (max-width: 600px) {
    .home-menu-trigger {
        min-height: 84px;
        padding: 17px 8px;
        display: flex;
        align-items: center;
        justify-content: center;
    }
    .home-menu-title {
        width: 100%;
        font-size: clamp(15px, 4.6vw, 19px);
        white-space: nowrap;
        text-align: center;
        overflow: visible;
    }
    .home-menu-title::before,
    .home-menu-title::after {
        width: clamp(10px, 4vw, 24px);
        margin: 0 6px 6px;
    }
    .home-menu-section.is-open .home-menu-trigger {
        box-shadow: inset 0 -2px 0 rgba(217,163,90,.55);
    }
}

.table-frame {
    width: 100%;
    overflow: auto;
    background: rgba(255,255,255,.04);
    border: 1px solid rgba(255,255,255,.10);
    border-radius: 18px;
    padding: 16px;
    margin: 24px auto;
}
.table-image { display:block; max-width:none; width:auto; min-width:100%; height:auto; margin:0 auto; border-radius:8px; }
.notice { max-width:760px; margin:22px auto; padding:18px; border-radius:15px; background:rgba(255,212,147,.08); border:1px solid rgba(255,212,147,.20); color:#e6dccd; line-height:1.6; }

.footer {
    margin: 0 38px;
    padding: 23px 0 30px;
    border-top:1px solid rgba(255,255,255,.08);
    color:#aeb4bf;
    font-size:13px;
    display:grid;
    grid-template-columns:1fr auto 1fr;
    align-items:end;
    gap:16px;
}
.footer-copy { grid-column:2; text-align:center; }
.footer small { color:#7f8794; }
.page-view-counter {
    grid-column:1;
    justify-self:start;
    display:inline-flex;
    align-items:center;
    gap:7px;
    min-height:22px;
    color:#d9dce3;
    font-size:13px;
    font-weight:600;
    line-height:1;
    opacity:.92;
}
.page-view-counter svg {
    width:18px;
    height:18px;
    display:block;
    fill:currentColor;
}
.page-view-number { min-width:1.5em; text-align:left; }
.footer-spacer { grid-column:3; }

/* =========================================================
   LOGO CLIQUABLE + ROI QUI TOMBE
   ========================================================= */

.logo-zone {
    width: 100%;
    display: flex;
    justify-content: center;
    align-items: center;
    margin: 0 0 14px 0;
}

.logo-trigger {
    display: block;
    flex: 0 0 165px;
    width: 165px;
    max-width: 72%;
    padding: 0;
    margin: 0;
    border: 0;
    background: transparent;
    line-height: 0;
}

.logo-trigger .logo {
    display: block;
    width: 100%;
    max-width: none;
    height: auto;
    margin: 0;
    transition: transform .18s ease, filter .18s ease;
}

.logo-trigger:hover .logo {
    transform: scale(1.045);
    filter:
        drop-shadow(0 8px 15px rgba(0,0,0,.42))
        drop-shadow(0 0 12px rgba(255,184,82,.22));
}

.logo-trigger:active .logo {
    transform: scale(.98);
}

.falling-king {
    position: fixed;
    left: 0;
    top: 0;
    width: clamp(125px, 15vw, 230px);
    height: auto;
    z-index: 99999;
    pointer-events: none;
    user-select: none;
    -webkit-user-drag: none;
    will-change: transform, opacity;
    filter: drop-shadow(0 12px 18px rgba(0,0,0,.38));
}

@media (prefers-reduced-motion: reduce) {
    .falling-king {
        display: none;
    }
}

.discord-presentation-image { border-radius: 18px; }


/* =========================================================
   PAGE TUTORIELS DE JEU
   ========================================================= */

.tutorial-page-intro {
    max-width: 820px;
    margin: 0 auto 26px;
    color: #cfd3dc;
    line-height: 1.65;
}

.tutorial-accordion {
    width: 100%;
    max-width: 900px;
    margin: 22px auto 0;
    text-align: left;
}

.tutorial-empty {
    padding: 34px 24px;
    border: 1px dashed rgba(255,255,255,.16);
    border-radius: 16px;
    color: #aeb4bf;
    text-align: center;
    background: rgba(255,255,255,.025);
}

.tutorial-menu {
    position: relative;
    border-top: 1px solid rgba(255,255,255,.13);
    scroll-margin-top: 22px;
}
.tutorial-menu:last-child {
    border-bottom: 1px solid rgba(255,255,255,.13);
}

.tutorial-menu-header {
    width: 100%;
    border: 0;
    background: transparent;
    color: #f5f6f8;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
    padding: 17px 4px;
    font-size: 18px;
    font-weight: 700;
    text-align: left;
}

.tutorial-menu-header:hover {
    color: #ffd493;
}

.tutorial-anchor-link {
    position: absolute;
    top: 12px;
    right: 42px;
    width: 34px;
    height: 34px;
    border-radius: 9px;
    display: grid;
    place-items: center;
    color: #9fa8b7;
    text-decoration: none;
    font-size: 16px;
    opacity: .72;
    z-index: 2;
    transition: .18s ease;
}
.tutorial-anchor-link:hover,
.tutorial-anchor-link:focus-visible {
    color: #ffd493;
    background: rgba(255,212,147,.08);
    opacity: 1;
}

.tutorial-copy-toast {
    position: fixed;
    left: 50%;
    bottom: 26px;
    transform: translateX(-50%);
    z-index: 10020;
    max-width: calc(100vw - 32px);
    padding: 11px 16px;
    border-radius: 12px;
    border: 1px solid rgba(255,212,147,.28);
    background: rgba(22,23,29,.96);
    color: #f4f4f6;
    box-shadow: 0 10px 30px rgba(0,0,0,.35);
    font-size: 14px;
    font-weight: 700;
    text-align: center;
}
.tutorial-menu-header { padding-right: 82px; }

.tutorial-menu-updated {
    margin: 0 0 16px;
    color: #8f98a7;
    font-size: 12px;
    line-height: 1.4;
}

.tutorial-menu-arrow {
    flex: 0 0 auto;
    font-size: 24px;
    line-height: 1;
    color: #bcc2cd;
    transition: transform .18s ease;
}
.tutorial-menu.open .tutorial-menu-arrow { transform: rotate(90deg); }

.tutorial-menu-panel {
    display: none;
    padding: 0 4px 24px;
}
.tutorial-menu.open .tutorial-menu-panel { display: block; }

.tutorial-public-block + .tutorial-public-block { margin-top: 18px; }
.tutorial-text {
    color: #e5e8ee;
    font-size: 16px;
    line-height: 1.7;
    overflow-wrap: anywhere;
}
.tutorial-text p { margin: 0 0 10px; }
.tutorial-text a.tutorial-link {
    color: #8eb8ff;
    text-decoration: underline;
    text-underline-offset: 3px;
    font-weight: 600;
}
.tutorial-text a.tutorial-link:hover {
    color: #b9d2ff;
}
.tutorial-text img.tutorial-inline-emoji {
    width: 1.25em;
    height: 1.25em;
    object-fit: contain;
    vertical-align: -.23em;
}
.tutorial-content-image {
    display: block;
    max-width: 100%;
    height: auto;
    margin: 0 auto;
    border-radius: 14px;
    box-shadow: 0 12px 30px rgba(0,0,0,.28);
}

.tutorial-single-image { text-align: center; }
.tutorial-image-figure { margin: 0; min-width: 0; }
.tutorial-image-caption {
    margin-top: 8px;
    color: #d9dde5;
    font-size: 14px;
    line-height: 1.4;
    text-align: center;
    overflow-wrap: anywhere;
}

/* Parties Image : galerie côte à côte */
.tutorial-image-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(230px, 100%), 1fr));
    gap: 12px;
    align-items: start;
}
.tutorial-image-open {
    display: block;
    width: 100%;
    padding: 0;
    border: 0;
    border-radius: 14px;
    overflow: hidden;
    background: rgba(255,255,255,.035);
    cursor: zoom-in !important;
}
.tutorial-image-grid .tutorial-image-open {
    min-height: 180px;
    display: flex;
    align-items: center;
    justify-content: center;
}
.tutorial-image-grid .tutorial-content-image {
    /* Garde la définition naturelle : une petite image n'est jamais étirée. */
    width: auto;
    max-width: 100%;
    height: auto;
    min-height: 0;
    max-height: 430px;
    object-fit: contain;
    box-shadow: none;
}

/* Parties Image : carrousel */
.tutorial-carousel {
    position: relative;
    width: 100%;
    min-height: 220px;
    border-radius: 16px;
    overflow: hidden;
    background: rgba(0,0,0,.18);
    border: 1px solid rgba(255,255,255,.08);
    touch-action: pan-y;
}
.tutorial-carousel-stage {
    position: relative;
    width: 100%;
    min-height: 220px;
}
.tutorial-carousel-slide {
    display: none;
    width: 100%;
    padding: 10px 58px 42px;
}
.tutorial-carousel-slide.active { display: block; }
.tutorial-carousel-slide .tutorial-image-open {
    background: transparent;
    display: flex;
    align-items: center;
    justify-content: center;
}
.tutorial-carousel-slide .tutorial-content-image {
    /* Ne jamais agrandir artificiellement une petite image sur PC. */
    width: auto;
    max-width: 100%;
    max-height: 650px;
    object-fit: contain;
    box-shadow: none;
}

/*
   Taille d'affichage choisie dans la gestion des tutoriels.
   Ce réglage vise uniquement les écrans d'ordinateur/tablette larges :
   sur téléphone on conserve volontairement l'affichage plein largeur actuel.
*/
@media (min-width: 761px) {
    /* Déroulant d'images */
    .tutorial-carousel.tutorial-image-size-large .tutorial-carousel-slide .tutorial-content-image {
        max-width: min(100%, 1050px);
    }
    .tutorial-carousel.tutorial-image-size-medium .tutorial-carousel-slide .tutorial-content-image {
        max-width: min(72%, 720px);
    }
    .tutorial-carousel.tutorial-image-size-small .tutorial-carousel-slide .tutorial-content-image {
        max-width: min(48%, 460px);
    }

    /* Image seule : la taille choisie agit directement sur l'image. */
    .tutorial-single-image.tutorial-image-size-large .tutorial-content-image {
        width: auto;
        max-width: min(100%, 980px);
    }
    .tutorial-single-image.tutorial-image-size-medium .tutorial-content-image {
        width: auto;
        max-width: min(72%, 680px);
    }
    .tutorial-single-image.tutorial-image-size-small .tutorial-content-image {
        width: auto;
        max-width: min(46%, 420px);
    }

    /*
       Photos côte à côte : on dimensionne chaque vignette, pas seulement
       le conteneur de la galerie. Ainsi "Petite" produit réellement de
       petites images même lorsque plusieurs photos sont affichées.
    */
    .tutorial-image-grid.tutorial-image-size-large {
        grid-template-columns: repeat(auto-fit, minmax(min(230px, 100%), 1fr));
    }
    .tutorial-image-grid.tutorial-image-size-medium {
        grid-template-columns: repeat(auto-fit, minmax(190px, 320px));
        justify-content: center;
    }
    .tutorial-image-grid.tutorial-image-size-small {
        grid-template-columns: repeat(auto-fit, minmax(130px, 220px));
        justify-content: center;
    }

    .tutorial-image-grid.tutorial-image-size-medium .tutorial-image-open {
        min-height: 140px;
    }
    .tutorial-image-grid.tutorial-image-size-small .tutorial-image-open {
        min-height: 105px;
    }
    .tutorial-image-grid.tutorial-image-size-medium .tutorial-content-image {
        max-height: 320px;
    }
    .tutorial-image-grid.tutorial-image-size-small .tutorial-content-image {
        max-height: 220px;
    }
}
.tutorial-carousel-arrow,
.youtube-carousel-arrow {
    position: absolute;
    top: 50%;
    transform: translateY(-50%);
    z-index: 15;
    width: 54px;
    height: 54px;
    padding: 0;
    border: 0;
    border-radius: 50%;
    background: transparent !important;
    filter: drop-shadow(0 5px 8px rgba(0,0,0,.65));
    overflow: visible;
}
.tutorial-carousel-arrow img,
.youtube-carousel-arrow img {
    display: block;
    width: 54px;
    height: 54px;
    max-width: none;
    pointer-events: none;
    user-select: none;
}
.tutorial-carousel-prev,
.youtube-carousel-prev { left: 10px; }
.tutorial-carousel-next,
.youtube-carousel-next { right: 10px; }
.tutorial-carousel-position {
    position: absolute;
    left: 50%;
    bottom: 9px;
    transform: translateX(-50%);
    z-index: 3;
    padding: 4px 9px;
    border-radius: 999px;
    background: rgba(8,10,14,.75);
    color: #dfe3eb;
    font-size: 12px;
    pointer-events: none;
}

/* Agrandissement d'une image sans changer de page */
.tutorial-lightbox {
    position: fixed;
    inset: 0;
    z-index: 100300;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
    background: rgba(2,4,8,.88);
    backdrop-filter: blur(7px);
}
.tutorial-lightbox[hidden] { display: none; }
.tutorial-lightbox-image {
    display: block;
    max-width: min(96vw, 1500px);
    max-height: 91vh;
    width: auto;
    height: auto;
    object-fit: contain;
    border-radius: 12px;
    box-shadow: 0 24px 80px rgba(0,0,0,.58);
}
.tutorial-lightbox-close {
    position: absolute;
    top: 18px;
    right: 18px;
    width: 42px;
    height: 42px;
    border-radius: 12px;
    border: 1px solid rgba(255,255,255,.18);
    background: rgba(20,22,29,.86);
    color: white;
    font-size: 26px;
    line-height: 1;
}
.tutorial-video-block {
    width: 100%;
}
.tutorial-video-wrap {
    position: relative;
    width: 100%;
    aspect-ratio: 16 / 9;
    border-radius: 14px;
    overflow: hidden;
    background: #000;
}
.tutorial-video-caption {
    margin-top: 9px;
    color: #cfd4dc;
    font-size: 14px;
    line-height: 1.5;
    text-align: center;
    white-space: pre-wrap;
}
.tutorial-video-wrap iframe,
.tutorial-video-wrap video {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    border: 0;
    object-fit: contain;
    background: #000;
}

.tutorial-settings-wrap {
    position: relative;
    width: 100%;
    max-width: 900px;
    margin: 34px auto 0;
    min-height: 42px;
    display: flex;
    justify-content: flex-end;
    align-items: flex-end;
}
.tutorial-settings-button {
    width: 34px;
    height: 34px;
    border-radius: 10px;
    border: 1px solid rgba(255,255,255,.10);
    background: rgba(255,255,255,.035);
    color: #9098a5;
    font-size: 17px;
    display: grid;
    place-items: center;
    padding: 0;
    opacity: .70;
    transition: .18s ease;
}
.tutorial-settings-button:hover {
    opacity: 1;
    color: #ffd493;
    border-color: transparent;
    background: transparent;
}

/* Même bouton Paramètres FOE sur Tutoriels et YouTube */
.tutorial-settings-button,
.youtube-settings-button {
    width: 36px;
    height: 36px;
    border: 0;
    border-radius: 8px;
    background: transparent;
    padding: 6px;
    opacity: .88;
    display: grid;
    place-items: center;
    transition: opacity .15s ease, transform .15s ease;
}
.tutorial-settings-button:hover,
.youtube-settings-button:hover {
    opacity: 1;
    transform: scale(1.06);
    border: 0;
    background: transparent;
}
.tutorial-settings-button img,
.youtube-settings-button img {
    display: block;
    width: 24px;
    height: 24px;
    object-fit: contain;
    pointer-events: none;
}

.youtube-settings-wrap {
    position: relative;
    width: 100%;
    max-width: 900px;
    margin: 34px auto 0;
    min-height: 42px;
    display: flex;
    justify-content: flex-end;
    align-items: flex-end;
}
.youtube-settings-popover {
    position: absolute;
    right: 0;
    bottom: 42px;
    min-width: 235px;
    padding: 8px;
    border-radius: 12px;
    border: 1px solid rgba(255,255,255,.12);
    background: rgba(24,26,33,.98);
    box-shadow: 0 15px 35px rgba(0,0,0,.45);
    z-index: 30;
}
.youtube-settings-popover[hidden] { display: none; }
.youtube-settings-popover button {
    width: 100%;
    padding: 10px 12px;
    border-radius: 9px;
    border: 0;
    background: rgba(255,255,255,.06);
    color: white;
    font-weight: 700;
}
.youtube-settings-popover button:hover { background: rgba(255,255,255,.11); }

.youtube-fallback-fields {
    display: grid;
    gap: 13px;
    margin-top: 15px;
}
.youtube-fallback-field {
    display: grid;
    gap: 6px;
}
.youtube-fallback-field label {
    color: #e8ebef;
    font-size: 14px;
    font-weight: 700;
}
.youtube-fallback-field input {
    width: 100%;
    min-height: 42px;
    border-radius: 10px;
    border: 1px solid rgba(255,255,255,.16);
    background: rgba(0,0,0,.22);
    color: #fff;
    padding: 10px 12px;
    outline: none;
}
.youtube-fallback-field input:focus {
    border-color: rgba(255,196,108,.58);
}
.youtube-admin-help {
    margin: 4px 0 0;
    color: #c7cdd6;
    font-size: 13px;
    line-height: 1.5;
}

.tutorial-settings-popover {
    position: absolute;
    right: 0;
    bottom: 42px;
    min-width: 170px;
    padding: 8px;
    border-radius: 12px;
    border: 1px solid rgba(255,255,255,.12);
    background: rgba(24,26,33,.98);
    box-shadow: 0 15px 35px rgba(0,0,0,.45);
    z-index: 30;
}
.tutorial-settings-popover[hidden] { display: none; }
.tutorial-settings-popover button {
    width: 100%;
    padding: 10px 12px;
    border-radius: 9px;
    border: 0;
    background: rgba(255,255,255,.06);
    color: white;
    font-weight: 700;
}
.tutorial-settings-popover button:hover { background: rgba(255,255,255,.11); }

.tutorial-admin-toolbar {
    width: 100%;
    max-width: 900px;
    margin: 0 auto 22px;
    padding: 14px;
    display: flex;
    flex-wrap: wrap;
    gap: 9px;
    justify-content: center;
    border-radius: 16px;
    border: 1px solid rgba(255,196,108,.20);
    background: rgba(255,196,108,.055);
}
.tutorial-admin-toolbar[hidden] { display: none; }
.tutorial-admin-toolbar button {
    border: 1px solid rgba(255,255,255,.12);
    background: rgba(255,255,255,.065);
    color: white;
    border-radius: 10px;
    padding: 10px 13px;
    font-weight: 700;
}
.tutorial-admin-toolbar button:hover {
    border-color: rgba(255,212,147,.38);
    background: rgba(255,212,147,.09);
}
.tutorial-admin-toolbar .tutorial-save-button {
    background: linear-gradient(135deg,#c47a2b,#f0b45c);
    color: #1b130d;
    border-color: transparent;
}
.tutorial-admin-status {
    flex: 1 1 100%;
    min-height: 18px;
    color: #c8ced8;
    font-size: 13px;
    text-align: center;
}
.tutorial-admin-status.error { color: #ff9c9c; }
.tutorial-admin-status.success { color: #8fe0a6; }

.tutorial-title-input {
    width: 100%;
    padding: 12px 13px;
    margin: 2px 0 12px;
    border: 1px solid rgba(255,255,255,.15);
    border-radius: 10px;
    background: rgba(0,0,0,.19);
    color: white;
    font-size: 17px;
    font-weight: 700;
    outline: none;
}
.tutorial-title-input:focus { border-color: rgba(255,196,108,.55); }

.tutorial-add-blocks {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin: 4px 0 18px;
}
.tutorial-add-blocks button {
    padding: 9px 12px;
    border-radius: 9px;
    border: 1px solid rgba(255,255,255,.12);
    background: rgba(255,255,255,.06);
    color: white;
    font-weight: 700;
}

.tutorial-add-blocks.bottom {
    margin: 20px 0 4px;
    padding-top: 16px;
    border-top: 1px solid rgba(255,255,255,.09);
}

.tutorial-admin-block {
    position: relative;
    padding: 13px;
    margin-top: 13px;
    border: 1px solid rgba(255,255,255,.10);
    border-radius: 13px;
    background: rgba(255,255,255,.035);
}
.tutorial-block-controls {
    position: absolute;
    top: 7px;
    right: 7px;
    display: flex;
    align-items: center;
    gap: 5px;
    z-index: 4;
}
.tutorial-block-move,
.tutorial-block-remove {
    width: 28px;
    height: 28px;
    padding: 0;
    border-radius: 8px;
    border: 1px solid rgba(255,255,255,.12);
    background: rgba(0,0,0,.28);
    color: #d9dde5;
    font-size: 15px;
    line-height: 1;
}
.tutorial-block-move:hover:not(:disabled) {
    color: #ffffff;
    border-color: rgba(255,196,108,.42);
    background: rgba(255,196,108,.10);
}
.tutorial-block-move:disabled {
    opacity: .30;
    cursor: default !important;
}
.tutorial-block-remove:hover { color: #ffaaaa; border-color: rgba(255,120,120,.35); }

.tutorial-editor-toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    padding-right: 105px;
    margin-bottom: 9px;
}
.tutorial-editor-toolbar button,
.tutorial-editor-toolbar select {
    min-height: 32px;
    border-radius: 8px;
    border: 1px solid rgba(255,255,255,.12);
    background: rgba(0,0,0,.24);
    color: white;
    padding: 5px 9px;
}
.tutorial-editor {
    min-height: 105px;
    padding: 12px;
    border-radius: 9px;
    border: 1px solid rgba(255,255,255,.11);
    background: rgba(0,0,0,.17);
    color: #eef0f4;
    line-height: 1.65;
    outline: none;
}
.tutorial-editor:focus { border-color: rgba(255,196,108,.42); }
.tutorial-editor img.tutorial-inline-emoji {
    width: 1.25em;
    height: 1.25em;
    object-fit: contain;
    vertical-align: -.23em;
}

.tutorial-emoji-picker {
    margin-top: 8px;
    padding: 10px;
    border-radius: 11px;
    border: 1px solid rgba(255,255,255,.11);
    background: rgba(15,17,23,.98);
    display: flex;
    flex-wrap: wrap;
    gap: 7px;
}
.tutorial-emoji-picker[hidden] { display: none; }
.tutorial-emoji-button {
    min-width: 34px;
    height: 34px;
    padding: 4px;
    border-radius: 8px;
    border: 1px solid rgba(255,255,255,.09);
    background: rgba(255,255,255,.05);
    font-size: 20px;
    display: grid;
    place-items: center;
}
.tutorial-emoji-button img {
    width: 24px;
    height: 24px;
    object-fit: contain;
}
.tutorial-emoji-import {
    width: auto;
    padding: 6px 10px;
    font-size: 12px;
    font-weight: 700;
    color: #ffd493;
}

.tutorial-admin-image-preview {
    display: block;
    width: 100%;
    height: 150px;
    object-fit: contain;
    margin: 0;
    border-radius: 9px;
    background: rgba(0,0,0,.12);
}
.tutorial-admin-image-list.single-image {
    display: block;
}
.tutorial-admin-image-list.single-image .tutorial-admin-image-item {
    width: 100%;
}
.tutorial-admin-image-list.single-image .tutorial-admin-image-preview {
    width: auto;
    max-width: 100%;
    height: auto;
    max-height: 540px;
    margin: 4px auto 0;
    background: transparent;
}
.tutorial-image-admin-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 9px;
    padding-right: 105px;
    margin-bottom: 12px;
}
.tutorial-image-admin-head strong { margin-right: auto; }
.tutorial-image-layout-select,
.tutorial-image-size-select,
.tutorial-image-add-more {
    min-height: 34px;
    border-radius: 8px;
    border: 1px solid rgba(255,255,255,.13);
    background: rgba(0,0,0,.24);
    color: white;
    padding: 6px 9px;
}
.tutorial-image-add-more { font-weight: 700; }
.tutorial-admin-image-list {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
    gap: 10px;
}
.tutorial-admin-image-item {
    position: relative;
    min-width: 0;
    padding: 46px 7px 7px;
    border-radius: 11px;
    border: 1px solid rgba(255,255,255,.10);
    background: rgba(0,0,0,.14);
}
.tutorial-admin-image-actions {
    position: absolute;
    top: 10px;
    right: 10px;
    z-index: 3;
    display: flex;
    gap: 5px;
}
.tutorial-admin-image-move,
.tutorial-admin-image-remove {
    width: 28px;
    height: 28px;
    padding: 0;
    border-radius: 8px;
    background: rgba(15,15,19,.88);
    line-height: 1;
}
.tutorial-admin-image-move {
    border: 1px solid rgba(255,255,255,.16);
    color: #e4e7ed;
    font-size: 15px;
}
.tutorial-admin-image-move:hover:not(:disabled) {
    border-color: rgba(255,196,108,.42);
    background: rgba(255,196,108,.12);
}
.tutorial-admin-image-move:disabled {
    opacity: .30;
    cursor: default !important;
}
.tutorial-admin-image-remove {
    border: 1px solid rgba(255,150,150,.25);
    color: #ffb0b0;
    font-size: 18px;
}
.tutorial-admin-image-title-label {
    display: block;
    margin-top: 8px;
    color: #c9ced7;
    font-size: 12px;
    text-align: left;
}
.tutorial-admin-image-title-label > span {
    display: block;
    margin-bottom: 5px;
}
.tutorial-admin-image-title-input {
    width: 100%;
    min-height: 34px;
    padding: 7px 9px;
    border-radius: 8px;
    border: 1px solid rgba(255,255,255,.12);
    background: rgba(0,0,0,.24);
    color: white;
    font-size: 14px;
    outline: none;
}
.tutorial-admin-image-title-input:focus {
    border-color: rgba(255,196,108,.48);
}
.tutorial-admin-image-name {
    display: block;
    margin-top: 6px;
    color: #aeb5c1;
    font-size: 11px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}
.tutorial-admin-image-empty {
    padding: 18px;
    border: 1px dashed rgba(255,255,255,.13);
    border-radius: 10px;
    color: #aeb5c1;
    text-align: center;
}
.tutorial-admin-video-preview {
    color: #cbd1da;
    padding: 8px 34px 3px 0;
    overflow-wrap: anywhere;
}
.tutorial-admin-video-preview video {
    display: block;
    width: min(720px, 100%);
    max-height: 405px;
    margin-top: 10px;
    border-radius: 12px;
    background: #000;
}
.tutorial-admin-video-description-label {
    display: grid;
    gap: 6px;
    width: min(720px, 100%);
    margin-top: 12px;
}
.tutorial-admin-video-description-label > span {
    color: #d7dce4;
    font-size: 12px;
    font-weight: 800;
}
.tutorial-admin-video-description-input,
.tutorial-video-description-input {
    width: 100%;
    min-height: 72px;
    resize: vertical;
    border: 1px solid rgba(255,255,255,.13);
    border-radius: 10px;
    background: rgba(8,10,15,.56);
    color: #f2f4f7;
    padding: 10px 11px;
    font: inherit;
    line-height: 1.45;
}
.tutorial-admin-video-description-input:focus,
.tutorial-video-description-input:focus {
    outline: none;
    border-color: rgba(255,196,108,.48);
}
.tutorial-video-source-tabs {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    margin: 14px 0 16px;
}
.tutorial-video-source-tab {
    border: 1px solid rgba(255,255,255,.13);
    background: rgba(255,255,255,.045);
    color: #d9dde4;
    border-radius: 10px;
    padding: 11px 12px;
    font-weight: 800;
    cursor: pointer;
}
.tutorial-video-source-tab.active {
    border-color: rgba(255,196,108,.55);
    background: rgba(255,196,108,.12);
    color: #ffd493;
}
.tutorial-video-source-panel[hidden] { display: none !important; }
.tutorial-video-upload-box {
    display: grid;
    gap: 9px;
    padding: 15px;
    border: 1px dashed rgba(255,255,255,.17);
    border-radius: 12px;
    background: rgba(255,255,255,.025);
}
.tutorial-video-upload-box input[type="file"] {
    width: 100%;
    color: #d7dce4;
}
.tutorial-video-upload-info {
    color: #aeb5c1;
    font-size: 12px;
    line-height: 1.45;
}
.tutorial-video-upload-selected {
    color: #dce2eb;
    font-size: 13px;
    overflow-wrap: anywhere;
}
.tutorial-video-upload-warning {
    margin-top: 12px;
    padding: 10px 12px;
    border-radius: 10px;
    background: rgba(255,190,93,.075);
    border: 1px solid rgba(255,190,93,.16);
    color: #d7c39f;
    font-size: 12px;
    line-height: 1.45;
}
.tutorial-video-existing-box {
    display: grid;
    gap: 10px;
    padding: 15px;
    border: 1px dashed rgba(255,255,255,.17);
    border-radius: 12px;
    background: rgba(255,255,255,.025);
}
.tutorial-video-existing-row {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 8px;
    align-items: center;
}
.tutorial-video-existing-select {
    width: 100%;
    min-width: 0;
    border: 1px solid rgba(255,255,255,.13);
    border-radius: 10px;
    background: rgba(8,10,15,.56);
    color: #f2f4f7;
    padding: 10px 11px;
    font: inherit;
}
.tutorial-video-existing-refresh {
    min-height: 40px;
    border: 1px solid rgba(255,255,255,.13);
    border-radius: 10px;
    background: rgba(255,255,255,.05);
    color: #e8ebf0;
    padding: 8px 11px;
    font-weight: 700;
    cursor: pointer;
}
.tutorial-video-existing-status {
    color: #aeb5c1;
    font-size: 12px;
    line-height: 1.45;
}
.tutorial-video-existing-preview {
    display: block;
    width: 100%;
    max-height: 300px;
    border-radius: 10px;
    background: #000;
}
.tutorial-video-description-field {
    display: grid;
    gap: 6px;
    margin-top: 14px;
}
.tutorial-video-description-field > span {
    color: #d7dce4;
    font-size: 12px;
    font-weight: 800;
}
@media (max-width: 560px) {
    .tutorial-video-source-tabs { grid-template-columns: 1fr; }
    .tutorial-video-existing-row { grid-template-columns: 1fr; }
}

.tutorial-modal-overlay {
    position: fixed !important;
    top: 0 !important;
    right: 0 !important;
    bottom: 0 !important;
    left: 0 !important;
    width: 100vw;
    height: 100vh;
    height: 100dvh;
    background: rgba(3,5,9,.72);
    backdrop-filter: blur(5px);
    z-index: 100100;
    display: grid;
    place-items: center;
    padding: 18px;
    overflow: auto;
}
.tutorial-modal-overlay[hidden] { display: none; }
.tutorial-modal {
    position: relative;
    width: min(100%, 480px);
    max-height: calc(100dvh - 36px);
    margin: auto;
    overflow: auto;
    overscroll-behavior: contain;
    border-radius: 18px;
    border: 1px solid rgba(255,210,130,.24);
    background: linear-gradient(145deg, rgba(26,29,38,.99), rgba(34,23,21,.99));
    box-shadow: 0 30px 80px rgba(0,0,0,.64);
    padding: 25px;
    text-align: left;
}
.tutorial-modal h3 { margin: 0 40px 18px 0; font-size: 22px; }
.tutorial-modal-close {
    position: absolute;
    top: 11px;
    right: 11px;
    width: 32px;
    height: 32px;
    border-radius: 9px;
    border: 1px solid rgba(255,255,255,.10);
    background: rgba(255,255,255,.04);
    color: white;
    font-size: 19px;
}
.tutorial-modal-close.foe-modal-close {
    width: 34px;
    height: 34px;
    padding: 5px;
    border: 0;
    background: transparent;
    display: grid;
    place-items: center;
    line-height: 0;
}
.tutorial-modal-close.foe-modal-close img {
    display: block;
    width: 24px;
    height: 24px;
    object-fit: contain;
    pointer-events: none;
}
.tutorial-modal-close.foe-modal-close:focus-visible {
    outline: 2px solid rgba(255,218,152,.9);
    outline-offset: 2px;
}
.tutorial-modal label { display:block; margin-bottom:7px; color:#dfe2e8; }
.tutorial-modal input[type="password"],
.tutorial-modal input[type="text"],
.tutorial-modal input[type="url"],
.tutorial-modal select {
    width: 100%;
    padding: 11px 12px;
    border: 1px solid rgba(255,255,255,.15);
    border-radius: 9px;
    background: rgba(0,0,0,.23);
    color: white;
    outline: none;
}
.tutorial-modal select option {
    background: #20232b;
    color: white;
}
.tutorial-order-list {
    display: grid;
    gap: 8px;
    max-height: min(52vh, 440px);
    overflow: auto;
    padding-right: 3px;
}
.tutorial-order-row {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 10px;
    align-items: center;
    padding: 10px 11px;
    border-radius: 10px;
    border: 1px solid rgba(255,255,255,.10);
    background: rgba(255,255,255,.035);
}
.tutorial-order-name {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: #eef0f4;
    font-weight: 700;
}
.tutorial-order-buttons {
    display: flex;
    gap: 6px;
}
.tutorial-order-buttons button {
    width: 34px;
    height: 34px;
    padding: 0;
    border-radius: 8px;
    border: 1px solid rgba(255,255,255,.12);
    background: rgba(255,255,255,.06);
    color: white;
    font-size: 18px;
    font-weight: 800;
}
.tutorial-order-buttons button:hover:not(:disabled) {
    border-color: rgba(255,212,147,.38);
    background: rgba(255,212,147,.09);
}
.tutorial-order-buttons button:disabled {
    opacity: .28;
    cursor: default !important;
}
.tutorial-order-help {
    margin: -5px 0 14px;
    color: #aeb4bf;
    font-size: 13px;
    line-height: 1.5;
}
.tutorial-modal-actions {
    display: flex;
    gap: 9px;
    justify-content: flex-end;
    margin-top: 18px;
}
.tutorial-modal-actions button {
    padding: 10px 14px;
    border-radius: 9px;
    border: 1px solid rgba(255,255,255,.12);
    background: rgba(255,255,255,.06);
    color: white;
    font-weight: 700;
}
.tutorial-modal-actions .primary {
    background: linear-gradient(135deg,#c47a2b,#f0b45c);
    color: #1b130d;
    border-color: transparent;
}
.tutorial-modal-message {
    color: #cbd0d9;
    line-height: 1.55;
}
.tutorial-modal-error {
    min-height: 18px;
    margin-top: 9px;
    color: #ff9e9e;
    font-size: 13px;
}


/* =========================================================
   APERÇU DES LIENS PARTAGÉS - ADMIN TUTORIELS
   ========================================================= */
.tutorial-share-settings {
    margin: 14px 0 18px;
    padding: 15px;
    border: 1px solid rgba(255,210,130,.18);
    border-radius: 14px;
    background: rgba(12,14,20,.46);
}
.tutorial-share-settings-head {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 7px 12px;
    margin-bottom: 12px;
}
.tutorial-share-settings-head strong { color: #ffd493; }
.tutorial-share-settings-head span {
    color: #aeb5c0;
    font-size: 12px;
    line-height: 1.45;
}
.tutorial-share-field {
    display: grid;
    gap: 6px;
    margin-top: 10px;
    color: #d8dce3;
    font-size: 13px;
    font-weight: 700;
}
.tutorial-share-field input,
.tutorial-share-field textarea {
    width: 100%;
    border: 1px solid rgba(255,255,255,.14);
    border-radius: 9px;
    background: rgba(0,0,0,.24);
    color: white;
    padding: 10px 11px;
    font: inherit;
    font-weight: 400;
    outline: none;
}
.tutorial-share-field textarea {
    min-height: 78px;
    resize: vertical;
    line-height: 1.45;
}
.tutorial-share-field input:focus,
.tutorial-share-field textarea:focus {
    border-color: rgba(240,180,92,.65);
    box-shadow: 0 0 0 2px rgba(240,180,92,.10);
}
.tutorial-share-image-row {
    margin-top: 12px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
}
.tutorial-share-image-preview {
    width: 150px;
    max-width: 42vw;
    aspect-ratio: 1.91 / 1;
    object-fit: cover;
    border-radius: 10px;
    border: 1px solid rgba(255,255,255,.14);
    background: rgba(0,0,0,.25);
}
.tutorial-share-image-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
}
.tutorial-share-image-actions button {
    border: 1px solid rgba(255,255,255,.14);
    border-radius: 9px;
    background: rgba(255,255,255,.055);
    color: white;
    padding: 9px 11px;
    font-weight: 700;
}
.tutorial-share-image-actions button:hover { background: rgba(255,255,255,.10); }
.tutorial-share-image-actions .danger { color: #ffb1b1; }
.tutorial-share-auto-note {
    margin-top: 8px;
    color: #9fa6b1;
    font-size: 12px;
    line-height: 1.45;
}


/* =========================================================
   PAGE 404
   ========================================================= */
.error-page {
    max-width: 760px;
    margin: 4px auto 10px;
    padding: 16px 8px 12px;
    text-align: center;
}
.error-king {
    display: block;
    width: min(230px, 56vw);
    height: auto;
    margin: 0 auto 8px;
    filter: drop-shadow(0 15px 28px rgba(0,0,0,.38));
}
.error-code {
    margin: 0;
    font-size: clamp(76px, 16vw, 145px);
    line-height: .9;
    font-weight: 900;
    letter-spacing: -5px;
    color: #ffd493;
    text-shadow: 0 8px 30px rgba(0,0,0,.4);
}
.error-page h1 { margin-top: 15px; }
.error-actions {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 12px;
    margin-top: 24px;
}
.error-actions a { min-width: 180px; }



/* Bouton flottant — retour en haut de page */
.back-to-top {
    position: fixed;
    right: max(20px, env(safe-area-inset-right));
    bottom: max(20px, env(safe-area-inset-bottom));
    z-index: 9000;
    width: 50px;
    height: 50px;
    display: grid;
    place-items: center;
    padding: 0;
    border-radius: 15px;
    border: 1px solid rgba(255,210,130,.42);
    background: linear-gradient(145deg, rgba(29,32,42,.94), rgba(47,30,22,.94));
    color: #ffd493;
    box-shadow: 0 10px 28px rgba(0,0,0,.42), inset 0 1px 0 rgba(255,255,255,.06);
    backdrop-filter: blur(8px);
    opacity: 0;
    visibility: hidden;
    pointer-events: none;
    transform: translateY(10px) scale(.94);
    transition: opacity .18s ease, visibility .18s ease, transform .18s ease, background .18s ease, border-color .18s ease;
    cursor: url("cursor_hover.cur"), pointer !important;
}
.back-to-top.visible {
    opacity: 1;
    visibility: visible;
    pointer-events: auto;
    transform: translateY(0) scale(1);
}
.back-to-top:hover,
.back-to-top:focus-visible {
    background: linear-gradient(145deg, rgba(48,51,62,.98), rgba(64,40,25,.98));
    border-color: rgba(255,210,130,.78);
    transform: translateY(-2px) scale(1.03);
}
.back-to-top:focus-visible {
    outline: 3px solid rgba(255,212,147,.45);
    outline-offset: 3px;
}
.back-to-top svg {
    width: 24px;
    height: 24px;
    fill: none;
    stroke: currentColor;
    stroke-width: 2.5;
    stroke-linecap: round;
    stroke-linejoin: round;
    pointer-events: none;
}

@media (max-width:760px) {
    .tutorial-menu-header { font-size: 16px; }
    .tutorial-admin-toolbar button { flex: 1 1 calc(50% - 9px); }
    .tutorial-modal { padding: 21px 18px; }
}



/* =========================================================
   PROFIL — MINI-JEU : CHASSE AUX RELIQUES EG
   Version intégrée à partir de la mécanique V5 validée.
   ========================================================= */
.eg-hunt-section {
    margin: 54px auto 8px;
    width: 100%;
    text-align: center;
}
.eg-hunt-title {
    margin: 0 0 10px;
    font-size: clamp(25px, 3.6vw, 36px);
    color: #fff;
    text-shadow: 0 4px 18px rgba(0,0,0,.52);
}
.eg-hunt-subtitle {
    margin: 0 auto 8px;
    max-width: 820px;
    color: #cbd0d8;
    line-height: 1.55;
    font-size: 14px;
}
.eg-hunt-count-row {
    margin: 0 auto 16px;
    display: flex;
    align-items: baseline;
    justify-content: center;
    gap: 8px;
    color: #f1f3f5;
    font-size: clamp(16px, 2.2vw, 20px);
    font-weight: 700;
    text-align: center;
}
.eg-hunt-count {
    color: #ffd493;
    font-weight: 900;
    white-space: nowrap;
}
.eg-hunt-shell {
    position: relative;
    width: 100%;
    margin: 0 auto;
    border-radius: 20px;
    overflow: hidden;
    border: 1px solid rgba(255,212,147,.24);
    background: rgba(3,8,8,.85);
    box-shadow: 0 18px 46px rgba(0,0,0,.42);
}
.eg-map-viewport {
    position: relative;
    width: 100%;
    height: clamp(330px, 44vw, 480px);
    overflow: hidden;
    background: #0d1711;
    touch-action: none;
    user-select: none;
    cursor: url("cursor_default.cur"), auto !important;
}
.eg-map-viewport.dragging,
.eg-map-viewport.dragging * {
    cursor: url("cursor_drag.cur"), move !important;
}
.eg-map-world {
    position: absolute;
    left: 0;
    top: 0;
    width: 3000px;
    height: 1200px;
    transform-origin: 0 0;
    will-change: transform;
}
.eg-map-image {
    position: absolute;
    inset: 0;
    display: block;
    width: 3000px;
    height: 1200px;
    object-fit: fill;
    pointer-events: none;
    -webkit-user-drag: none;
}
.eg-relic {
    position: absolute;
    width: 75px;
    height: 75px;
    padding: 0;
    border: 0;
    background: transparent;
    transform: translate(-50%, -50%);
    transform-origin: 50% 50%;
    display: grid;
    place-items: center;
    filter: drop-shadow(0 7px 8px rgba(0,0,0,.75));
    transition: transform .14s ease, filter .14s ease, opacity .18s ease;
    z-index: 5;
    cursor: url("cursor_hover.cur"), pointer !important;
}
.eg-relic img {
    display: block;
    width: 100%;
    height: 100%;
    object-fit: contain;
    pointer-events: none;
}
.eg-relic:hover,
.eg-relic:focus-visible {
    transform: translate(-50%, -50%) scale(1.12);
    filter: drop-shadow(0 8px 10px rgba(0,0,0,.85)) drop-shadow(0 0 8px rgba(255,222,145,.65));
    outline: none;
}
.eg-relic.collected {
    opacity: 0;
    pointer-events: none;
    transform: translate(-50%, -50%) scale(.55);
}
.eg-hunt-finished {
    position: absolute;
    inset: 0;
    z-index: 12;
    display: grid;
    place-items: center;
    background: rgba(7,10,8,.30);
    backdrop-filter: blur(1.5px);
}
.eg-hunt-finished[hidden] { display:none; }
.eg-restart-button {
    border: 1px solid rgba(255,230,181,.55);
    border-radius: 14px;
    padding: 15px 25px;
    color: #24160b;
    background: linear-gradient(135deg,#ffd493,#e8a34b);
    box-shadow: 0 12px 34px rgba(0,0,0,.48);
    font-size: 18px;
    font-weight: 900;
}

/* Popup FOE recomposé uniquement avec les assets officiels récupérés. */
.eg-popup-overlay {
    position: fixed;
    z-index: 20050;
    inset: 0;
    display: grid;
    place-items: center;
    padding: 18px;
    background: rgba(0,0,0,.70);
    backdrop-filter: blur(4px);
}
.eg-popup-overlay[hidden] { display:none; }
.foe-popup-root { display:flex; align-items:center; justify-content:center; }
.foe-popup-shell {
    --foe-popup-scale: 1;
    position: relative;
    width: min(546px, 96vw);
    aspect-ratio: 546 / 527;
    filter: drop-shadow(0 24px 34px rgba(0,0,0,.58));
}
.foe-popup-canvas {
    position: absolute;
    left: 0;
    top: 0;
    width: 546px;
    height: 527px;
    transform-origin: 0 0;
    transform: scale(var(--foe-popup-scale));
    font-family: Arial, Helvetica, sans-serif;
    color: #402410;
}
.foe-popup-skin {
    position: absolute;
    left: 45px;
    top: 0;
    width: 456px;
    height: 462px;
    user-select: none;
    pointer-events: none;
}
.foe-popup-title {
    position: absolute;
    left: 100px;
    top: 74px;
    width: 346px;
    height: 32px;
    display: flex;
    align-items: center;
    justify-content: center;
    white-space: nowrap;
    overflow: hidden;
    text-align: center;
    color: #f3d6a0;
    font-family: Arial, Helvetica, sans-serif;
    font-weight: 700;
    font-size: 21px;
    line-height: 1;
    text-shadow: 0 1px 0 #3a1508, 0 1px 3px rgba(0,0,0,.70);
}
.foe-popup-logo-box {
    position: absolute;
    left: 195px;
    top: 132px;
    width: 156px;
    height: 154px;
    display: flex;
    align-items: center;
    justify-content: center;
}
.foe-popup-logo {
    display: block;
    width: auto;
    height: auto;
    max-width: 143px;
    max-height: 143px;
    object-fit: contain;
    filter: drop-shadow(0 2px 3px rgba(0,0,0,.25));
}
.foe-popup-banner {
    position: absolute;
    left: .5px;
    top: 258px;
    width: 545px;
    height: 153px;
    user-select: none;
    pointer-events: none;
}
.foe-popup-prize {
    position: absolute;
    left: 60px;
    top: 282px;
    width: 426px;
    min-height: 32px;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    font-family: Arial, Helvetica, sans-serif;
    font-weight: 700;
    font-size: 22px;
    line-height: 1;
    color: #402410;
    white-space: nowrap;
}
.foe-popup-message {
    position: absolute;
    left: 90px;
    top: 347px;
    width: 366px;
    height: 48px;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    font-family: Arial, Helvetica, sans-serif;
    font-weight: 400;
    font-size: 13px;
    line-height: 15px;
    color: #402410;
    overflow: hidden;
}
.foe-popup-button {
    position: absolute;
    left: 207.5px;
    top: 401px;
    width: 131px;
    height: 23px;
    border: 0;
    padding: 0;
    margin: 0;
    background: url("eg_popup_button.png") center / 100% 100% no-repeat;
    color: #ffd9c2;
    font-family: Arial, Helvetica, sans-serif;
    font-size: 13px;
    font-weight: 700;
    line-height: 23px;
    text-align: center;
    cursor: url("cursor_hover.cur"), pointer !important;
    text-shadow: 0 1px 0 #5e2d16;
}
.foe-popup-button:focus-visible {
    outline: 2px solid #ffe0a0;
    outline-offset: 2px;
}

@media (max-width:760px) {
    .back-to-top {
        right: max(14px, env(safe-area-inset-right));
        bottom: max(14px, env(safe-area-inset-bottom));
        width: 46px;
        height: 46px;
        border-radius: 14px;
    }
    .eg-map-viewport { height:330px; }
    .eg-relic { width:69px; height:69px; }
}

@media (max-width:760px) {
    body { padding:18px 10px; background-attachment:scroll; }
    .tutorial-carousel-slide { padding: 8px 48px 34px; }
    .tutorial-carousel-slide .tutorial-content-image { width: 100%; max-width: 100%; }
    /* Sur téléphone, on conserve le rendu historique des galeries. */
    .tutorial-image-grid { align-items: stretch; }
    .tutorial-image-grid .tutorial-content-image {
        width: 100%;
        height: 100%;
        min-height: 180px;
        max-height: 430px;
    }
    .tutorial-carousel-arrow, .youtube-carousel-arrow { width: 46px; height: 46px; }
    .youtube-summary { grid-template-columns: 1fr; gap: 14px; }
    .youtube-carousel { padding: 0 48px; }
    .youtube-video-card { flex-basis: 100%; }
    .tutorial-image-admin-head { padding-right: 0; padding-top: 34px; }
    .card { border-radius:20px; }
    .site-head { padding:25px 16px 12px; }
    .logo { width:145px; }
    .logo-trigger { flex-basis:145px; width:145px; }
    .nav { gap:7px; }
    .nav a { flex:1 1 calc(50% - 8px); padding:10px 8px; }
    .content { padding:15px 18px 28px; }
    .stats, .grid, .grid.two { grid-template-columns:1fr; gap:15px; }
    .tile { min-height:155px; }
    .footer {
        margin:0 18px;
        display:flex;
        flex-direction:column;
        align-items:center;
        gap:13px;
    }
    .footer-copy { order:1; text-align:center; }
    .page-view-counter { order:2; align-self:flex-start; }
    .footer-spacer { display:none; }
}

/* =========================================================
   ACCÈS DIRECT / INSTALLATION PWA — ACCUEIL
   ========================================================= */
.install-shortcut-strip {
    display: flex;
    align-items: center;
    gap: 15px;
    padding: 14px 16px;
    margin: 0 0 23px;
    border-radius: 15px;
    background: rgba(13,16,22,.82);
    border: 1px solid rgba(255,201,121,.25);
    box-shadow: inset 0 1px 0 rgba(255,255,255,.025);
}
.install-shortcut-strip .shortcut-icon {
    width: 64px;
    height: 64px;
    flex: 0 0 auto;
    border-radius: 15px;
    object-fit: cover;
    box-shadow: 0 6px 14px rgba(0,0,0,.38);
}
.install-shortcut-copy {
    flex: 1 1 auto;
    min-width: 0;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    justify-content: center;
    text-align: left;
}
.install-shortcut-title {
    display: block;
    width: 100%;
    color: #fff;
    font-size: 18px;
    font-weight: 800;
    line-height: 1.25;
}
.install-shortcut-subtitle {
    display: block;
    width: 100%;
    color: #bdc5cf;
    margin-top: 5px;
    font-size: 13px;
    line-height: 1.45;
}
.install-shortcut-strip .shortcut-install-button {
    flex: 0 0 auto;
    min-width: 120px;
}
.shortcut-install-modal {
    position: fixed !important;
    top: 0 !important;
    right: 0 !important;
    bottom: 0 !important;
    left: 0 !important;
    width: 100vw;
    height: 100vh;
    height: 100dvh;
    z-index: 25000;
    display: grid;
    place-items: center;
    padding: 18px;
    overflow: auto;
    background: rgba(0,0,0,.72);
    backdrop-filter: blur(5px);
}
.shortcut-install-modal[hidden] { display: none; }
.shortcut-install-dialog {
    position: relative;
    width: min(620px, 96vw);
    max-height: calc(100dvh - 36px);
    margin: auto;
    overflow: auto;
    overscroll-behavior: contain;
    border-radius: 20px;
    padding: 22px;
    background: #1b2028;
    border: 1px solid #66717e;
    box-shadow: 0 24px 70px rgba(0,0,0,.58);
}
.shortcut-install-dialog-head {
    display: flex;
    align-items: center;
    gap: 16px;
    padding-right: 62px;
}
.shortcut-install-dialog-head img {
    width: 76px;
    height: 76px;
    border-radius: 18px;
    flex: 0 0 auto;
}
.shortcut-install-dialog h2 {
    margin: 0 0 6px;
}
.shortcut-install-dialog p {
    color: #cbd2dc;
    line-height: 1.55;
}
.shortcut-platforms {
    display: grid;
    grid-template-columns: repeat(3, minmax(0,1fr));
    gap: 10px;
    margin-top: 18px;
}
.shortcut-platform {
    padding: 14px;
    border-radius: 13px;
    background: #232a34;
    border: 1px solid #424d59;
}
.shortcut-platform strong {
    display: block;
    margin-bottom: 7px;
    color: #ffd79a;
}
.shortcut-platform p {
    margin: 0;
    font-size: 13px;
}
.shortcut-modal-close {
    position: absolute;
    top: 12px;
    right: 12px;
    z-index: 2;
    width: 34px;
    height: 34px;
    padding: 5px;
    margin: 0;
    border: 0;
    border-radius: 8px;
    background: transparent;
    display: grid;
    place-items: center;
    line-height: 0;
}
.shortcut-modal-close img {
    display: block;
    width: 24px;
    height: 24px;
    object-fit: contain;
    pointer-events: none;
}
.shortcut-modal-close:focus-visible {
    outline: 2px solid rgba(255,218,152,.9);
    outline-offset: 2px;
}

@media (max-width: 650px) {
    .install-shortcut-strip {
        align-items: flex-start;
        flex-wrap: wrap;
    }
    .install-shortcut-strip .shortcut-install-button {
        width: 100%;
    }
    .shortcut-platforms {
        grid-template-columns: 1fr;
    }
}



/* =========================================================
   CHOIX DES SITES — BORN TO BE A BANANA
   Style « cartes premium »
   ========================================================= */
.banana-sites-trigger {
    width: 100%;
    appearance: none;
    -webkit-appearance: none;
    font: inherit;
    text-align: center;
    cursor: url("cursor_hover.cur"), pointer !important;
}
.banana-sites-modal {
    width: min(100%, 760px);
    padding: 28px;
}
.banana-sites-premium-head {
    display: flex;
    align-items: center;
    gap: 16px;
    padding-right: 42px;
    margin-bottom: 22px;
}
.banana-sites-premium-head > img {
    width: 84px;
    height: 78px;
    object-fit: contain;
    flex: 0 0 auto;
}
.banana-sites-premium-head h3 {
    margin: 0 0 5px;
    font-size: 25px;
}
.banana-sites-modal-intro {
    margin: 0;
    color: #bfc5cf;
    line-height: 1.5;
}
.banana-sites-actions {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 14px;
}
.banana-site-choice {
    min-height: 220px;
    padding: 20px;
    border-radius: 17px;
    border: 1px solid rgba(255,255,255,.11);
    background: linear-gradient(145deg, rgba(255,255,255,.07), rgba(255,255,255,.035));
    color: #f5f6f8;
    text-decoration: none;
    display: flex;
    flex-direction: column;
    text-align: left;
    line-height: 1.4;
    transition: transform .18s ease, background .18s ease, border-color .18s ease;
}
.banana-site-choice:hover,
.banana-site-choice:focus-visible {
    transform: translateY(-3px);
    background: rgba(255,212,147,.075);
    border-color: rgba(255,210,130,.48);
    color: #f5f6f8;
}
.banana-site-choice:focus-visible {
    outline: 2px solid rgba(255,218,152,.88);
    outline-offset: 2px;
}
.banana-site-choice-topline {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
}
.banana-site-badge {
    display: inline-flex;
    align-items: center;
    min-height: 25px;
    padding: 5px 9px;
    border-radius: 999px;
    border: 1px solid rgba(255,212,147,.22);
    background: rgba(255,212,147,.07);
    color: #d9c39f;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: .3px;
}
.banana-site-iconbox {
    width: 54px;
    height: 54px;
    border-radius: 14px;
    display: grid;
    place-items: center;
    background: rgba(255,212,147,.10);
    border: 1px solid rgba(255,212,147,.18);
    overflow: hidden;
    flex: 0 0 auto;
}
.banana-site-iconbox img {
    width: 100%;
    height: 100%;
    object-fit: cover;
}
.banana-site-iconbox.banana-emoji {
    font-size: 31px;
    line-height: 1;
}
.banana-site-choice h4 {
    margin: 18px 0 8px;
    font-size: 20px;
    color: #f5f6f8;
}
.banana-site-choice p {
    margin: 0;
    color: #c7ccd5;
    line-height: 1.5;
    font-size: 14px;
}
.banana-site-cta {
    margin-top: auto;
    padding-top: 20px;
    color: #ffd493;
    font-weight: 800;
}
@media (max-width: 650px) {
    .banana-sites-modal { padding: 22px 18px; }
    .banana-sites-premium-head { align-items: flex-start; }
    .banana-sites-premium-head > img { width: 68px; height: 64px; }
    .banana-sites-premium-head h3 { font-size: 22px; }
    .banana-sites-actions { grid-template-columns: 1fr; }
    .banana-site-choice { min-height: 170px; }
}

/* =========================================================
   STATISTIQUES ADMINISTRATEUR — ACCUEIL
   ========================================================= */
.home-settings-wrap {
    position: relative;
    width: 100%;
    max-width: 900px;
    margin: 34px auto 0;
    min-height: 42px;
    display: flex;
    justify-content: flex-end;
    align-items: flex-end;
}
.home-settings-button {
    width: 36px;
    height: 36px;
    border: 0;
    border-radius: 8px;
    background: transparent;
    padding: 6px;
    opacity: .88;
    display: grid;
    place-items: center;
    transition: opacity .15s ease, transform .15s ease;
}
.home-settings-button:hover {
    opacity: 1;
    transform: scale(1.06);
    border: 0;
    background: transparent;
}
.home-settings-button img {
    display: block;
    width: 24px;
    height: 24px;
    object-fit: contain;
    pointer-events: none;
}
.home-settings-popover {
    position: absolute;
    right: 0;
    bottom: 42px;
    min-width: 205px;
    padding: 8px;
    border-radius: 12px;
    border: 1px solid rgba(255,255,255,.12);
    background: rgba(24,26,33,.98);
    box-shadow: 0 15px 35px rgba(0,0,0,.45);
    z-index: 30;
}
.home-settings-popover[hidden] { display: none; }
.home-settings-popover button {
    width: 100%;
    padding: 10px 12px;
    border-radius: 9px;
    border: 0;
    background: rgba(255,255,255,.06);
    color: white;
    font-weight: 700;
}
.home-settings-popover button:hover { background: rgba(255,255,255,.11); }

.home-stats-modal {
    width: min(100%, 820px);
}
.home-stats-dashboard {
    display: grid;
    gap: 16px;
}
.home-stats-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 14px;
    padding-right: 44px;
}
.home-stats-head h3 {
    margin: 0;
}
.home-stats-admin-pill {
    flex: 0 0 auto;
    padding: 6px 9px;
    border-radius: 999px;
    border: 1px solid rgba(143,224,166,.25);
    background: rgba(143,224,166,.08);
    color: #8fe0a6;
    font-size: 11px;
    font-weight: 700;
    white-space: nowrap;
}
.home-install-metric {
    padding: 20px;
    border-radius: 15px;
    border: 1px solid rgba(255,212,147,.18);
    background: rgba(255,212,147,.055);
}
.home-install-metric-label {
    display: block;
    color: #b6bdc8;
    font-size: 13px;
    font-weight: 700;
    margin-bottom: 7px;
}
.home-install-metric-value {
    display: block;
    color: #ffd493;
    font-size: clamp(38px, 6vw, 54px);
    line-height: 1;
    font-weight: 900;
}
.home-install-metric-detail {
    display: block;
    margin-top: 8px;
    color: #929aa7;
    font-size: 12px;
    line-height: 1.45;
}
.home-stats-section-title {
    margin: 2px 0 0;
    color: #f3f4f7;
    font-size: 17px;
}
.home-page-stats-list {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 9px;
}
.home-page-stat {
    min-width: 0;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 12px 13px;
    border-radius: 11px;
    border: 1px solid rgba(255,255,255,.09);
    background: rgba(255,255,255,.04);
}
.home-page-stat-name {
    min-width: 0;
    color: #dfe3e9;
    font-size: 13px;
    font-weight: 700;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}
.home-page-stat-value {
    flex: 0 0 auto;
    color: #fff;
    font-size: 18px;
    font-weight: 900;
}
.home-page-stats-total {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    padding: 12px 13px;
    border-radius: 11px;
    border: 1px solid rgba(255,212,147,.18);
    background: rgba(255,212,147,.045);
}
.home-page-stats-total span { color: #c8ced7; font-size: 13px; font-weight: 700; }
.home-page-stats-total strong { color: #ffd493; font-size: 20px; }
.home-stats-note {
    margin: 0;
    color: #9da5b0;
    font-size: 12px;
    line-height: 1.55;
}
.home-stats-error {
    margin: 0;
    min-height: 18px;
    color: #ff9e9e;
    font-size: 13px;
}
@media (max-width: 650px) {
    .home-stats-head { flex-direction: column; padding-right: 42px; }
    .home-page-stats-list { grid-template-columns: 1fr; }
}

/* Historique des visites — proposition A */
#homeStatsModal .home-stats-modal{width:min(100%,1040px);padding:26px;scrollbar-color:#786044 #211c20;}
#homeStatsModal .home-stats-head{align-items:center;margin-bottom:0;}
#homeStatsModal .home-stats-head h3{margin:0;font-size:23px;}
.pv-history{--line:#7b83ff;--bars:#43c58b;--panel:#1b1e26;--muted:#a9b0c1;--grid:#ffffff18;color:#f1f0f3;min-width:0;border:1px solid #ffffff13;border-radius:15px;background:var(--panel);padding:20px;}
.pv-top{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;flex-wrap:wrap;}
.pv-kicker{font-size:10px;font-weight:800;letter-spacing:.13em;text-transform:uppercase;color:var(--muted);margin:0 0 7px;}
.pv-heading{font-size:20px;line-height:1.2;font-weight:800;margin:0 0 6px;}
.pv-sub{font-size:12px;color:var(--muted);margin:0;line-height:1.5;}
.pv-ranges{display:flex;gap:3px;padding:4px;background:#0003;border:1px solid #ffffff10;border-radius:10px;flex-wrap:nowrap;}
.pv-ranges button{font:inherit;font-weight:700;font-size:12px;padding:8px 11px;background:transparent;color:var(--muted);border:1px solid transparent;border-radius:7px;white-space:nowrap;}
.pv-ranges button:hover{background:#ffffff0b;transform:none;}
.pv-ranges button[aria-pressed=true]{background:color-mix(in srgb,var(--line) 17%,#1b1b20);border-color:color-mix(in srgb,var(--line) 38%,transparent);color:var(--line);}
.pv-kpis{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:17px 0;}
.pv-kpi{min-width:0;border:1px solid #ffffff10;border-radius:10px;padding:12px 14px;background:#ffffff04;}
.pv-kpi span{display:block;color:var(--muted);font-size:11px;font-weight:700;margin-bottom:5px;line-height:1.35;}
.pv-kpi strong{display:block;font-size:clamp(19px,3vw,30px);letter-spacing:-.03em;font-variant-numeric:tabular-nums;line-height:1.2;}
.pv-kpi:nth-child(1) strong{color:var(--bars)}.pv-kpi:nth-child(2) strong{color:var(--line)}
.pv-kpi small{display:block;font-size:10px;color:var(--muted);margin-top:5px;line-height:1.35;}
.pv-legend{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;color:var(--muted);font-size:11px;font-weight:650;margin:10px 0 3px;}
.pv-key{display:inline-flex;align-items:center;gap:6px;}
.pv-dot{display:inline-block;width:10px;height:10px;border-radius:2px;background:var(--bars);}
.pv-dot.line{background:var(--line);height:3px;width:18px;border-radius:4px;}
.pv-plot{position:relative;min-width:0;outline:none;border-radius:8px;touch-action:pan-y;}
.pv-plot:focus-visible{outline:2px solid var(--line);outline-offset:3px;}
.pv-plot svg{display:block;width:100%;height:auto;overflow:visible;user-select:none;}
.pv-plot svg text{font-family:Arial,Helvetica,sans-serif;fill:var(--muted);font-size:11px;font-variant-numeric:tabular-nums;}
.pv-plot svg .pv-grid{stroke:var(--grid);stroke-width:1;}
.pv-plot svg .pv-cum{stroke:var(--line);stroke-width:2.5;fill:none;stroke-linecap:round;stroke-linejoin:round;}
.pv-plot svg .pv-bars{fill:var(--bars);opacity:.88;}
.pv-plot svg .pv-guide{stroke:#eee9;stroke-width:1;stroke-dasharray:4 4;}
.pv-plot svg .pv-marker{fill:var(--line);stroke:#222;stroke-width:2;}
.pv-tooltip{pointer-events:none;position:absolute;z-index:5;min-width:160px;max-width:215px;padding:10px 12px;border:1px solid #ffffff29;background:#12151df5;box-shadow:0 8px 25px #0006;border-radius:9px;color:white;font-size:12px;line-height:1.5;}
.pv-tooltip[hidden]{display:none;}.pv-tooltip b{font-size:12px;display:block;margin-bottom:5px;text-transform:capitalize;}.pv-tooltip div{display:flex;justify-content:space-between;gap:15px;color:#cbd0da;}.pv-tooltip strong{color:white;}
.pv-selected{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;padding:10px 12px;background:#0002;border:1px solid #ffffff0d;border-radius:9px;color:var(--muted);font-size:11px;line-height:1.5;margin:8px 0;}
.pv-selected strong{color:#f3f1f4;font-size:12px;}.pv-foot{display:flex;justify-content:space-between;gap:9px;flex-wrap:wrap;color:var(--muted);font-size:10px;line-height:1.5;margin-top:8px;}
#homeStatsModal .home-stats-note{margin-top:2px;}#homeStatsModal .home-stats-error:empty{display:none;}
@media(max-width:650px){#homeStatsModal{padding:9px;}#homeStatsModal .home-stats-modal{padding:15px;max-height:calc(100dvh - 18px);border-radius:14px;}#homeStatsModal .home-stats-head{gap:7px;align-items:flex-start;padding-right:25px;}#homeStatsModal .home-stats-head h3{font-size:20px;}.pv-history{padding:12px;}.pv-top{gap:10px;}.pv-heading{font-size:17px;}.pv-ranges{width:100%;}.pv-ranges button{flex:1;padding:8px 4px;font-size:11px;}.pv-kpis{gap:5px;margin:12px 0;}.pv-kpi{padding:9px 7px;}.pv-kpi span{font-size:10px;}.pv-kpi small{font-size:9px;}.pv-legend{font-size:10px;}.pv-tooltip{min-width:140px;padding:8px;font-size:11px;}.pv-foot{font-size:10px;}.pv-open-preview{left:6px;bottom:6px;padding:7px 9px;font-size:11px;}}
.pv-status{font-size:12px;color:var(--muted);line-height:1.55;margin:10px 0;} .pv-reload{font-size:11px;padding:5px 9px;border:1px solid #ffffff20;background:#ffffff09;color:#ddd;border-radius:6px;cursor:pointer;} .pv-reload:disabled{opacity:.5;} .pv-history [hidden]{display:none!important;}

"""

SCRIPT = r"""
<script>
(function () {
    const trigger = document.getElementById("logoKingTrigger");

    if (!trigger) return;

    trigger.addEventListener("click", function () {
        if (document.querySelector(".falling-king")) return;

        if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

        const king = document.createElement("img");
        king.src = "roi_chute.png";
        king.alt = "";
        king.className = "falling-king";
        king.setAttribute("aria-hidden", "true");
        document.body.appendChild(king);

        const vw = window.innerWidth;
        const vh = window.innerHeight;
        const size = Math.min(230, Math.max(125, vw * 0.15));

        const animation = king.animate(
            [
                {
                    transform: `translate(${-size * 0.85}px, ${-size * 1.15}px) rotate(-28deg)`,
                    opacity: 0,
                    offset: 0
                },
                {
                    transform: `translate(${vw * 0.02}px, ${vh * 0.02}px) rotate(18deg)`,
                    opacity: 1,
                    offset: 0.08
                },
                {
                    transform: `translate(${vw * 0.16}px, ${vh * 0.17}px) rotate(-22deg)`,
                    opacity: 1,
                    offset: 0.20
                },
                {
                    transform: `translate(${vw * 0.25}px, ${vh * 0.31}px) rotate(25deg)`,
                    opacity: 1,
                    offset: 0.34
                },
                {
                    transform: `translate(${vw * 0.43}px, ${vh * 0.43}px) rotate(-20deg)`,
                    opacity: 1,
                    offset: 0.48
                },
                {
                    transform: `translate(${vw * 0.53}px, ${vh * 0.58}px) rotate(21deg)`,
                    opacity: 1,
                    offset: 0.62
                },
                {
                    transform: `translate(${vw * 0.71}px, ${vh * 0.70}px) rotate(-17deg)`,
                    opacity: 1,
                    offset: 0.76
                },
                {
                    transform: `translate(${vw * 0.82}px, ${vh * 0.87}px) rotate(19deg)`,
                    opacity: 1,
                    offset: 0.89
                },
                {
                    transform: `translate(${vw + size * 0.85}px, ${vh + size * 0.65}px) rotate(-12deg)`,
                    opacity: 0,
                    offset: 1
                }
            ],
            {
                duration: 5200,
                easing: "ease-in-out",
                fill: "forwards"
            }
        );

        animation.onfinish = function () {
            king.remove();
        };

        animation.oncancel = function () {
            king.remove();
        };
    });
})();

(function () {
    const button = document.getElementById("backToTop");
    if (!button) return;

    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let ticking = false;

    function updateVisibility() {
        const shouldShow = window.scrollY > 420;
        button.classList.toggle("visible", shouldShow);
        button.tabIndex = shouldShow ? 0 : -1;
        button.setAttribute("aria-hidden", shouldShow ? "false" : "true");
        ticking = false;
    }

    window.addEventListener("scroll", function () {
        if (ticking) return;
        ticking = true;
        window.requestAnimationFrame(updateVisibility);
    }, { passive: true });

    button.addEventListener("click", function () {
        window.scrollTo({
            top: 0,
            left: 0,
            behavior: reduceMotion.matches ? "auto" : "smooth"
        });
    });

    updateVisibility();
})();

function bindFoeArrowStates(root) {
    (root || document).querySelectorAll("[data-foe-arrow]").forEach(function (button) {
        if (button.dataset.foeArrowBound === "1") return;
        button.dataset.foeArrowBound = "1";
        const image = button.querySelector("img");
        if (!image) return;
        const setState = function (state) {
            const src = button.dataset[state];
            if (src) image.src = src;
        };
        button.addEventListener("pointerenter", function () { setState("hover"); });
        button.addEventListener("pointerleave", function () { setState("normal"); });
        button.addEventListener("pointerdown", function () { setState("down"); });
        button.addEventListener("pointerup", function () { setState("hover"); });
        button.addEventListener("pointercancel", function () { setState("normal"); });
        button.addEventListener("focus", function () { setState("hover"); });
        button.addEventListener("blur", function () { setState("normal"); });
    });
}

bindFoeArrowStates(document);

(function () {
    document.querySelectorAll("[data-youtube-carousel]").forEach(function (carousel) {
        const track = carousel.querySelector("[data-youtube-track]");
        const previous = carousel.querySelector("[data-youtube-prev]");
        const next = carousel.querySelector("[data-youtube-next]");
        if (!track || !previous || !next) return;

        function cardStep() {
            const card = track.querySelector(".youtube-video-card");
            if (!card) return track.clientWidth;
            const styles = window.getComputedStyle(track);
            const gap = parseFloat(styles.columnGap || styles.gap || "0") || 0;
            return card.getBoundingClientRect().width + gap;
        }

        function move(direction) {
            const step = cardStep();
            const maxScroll = Math.max(0, track.scrollWidth - track.clientWidth);
            const tolerance = Math.max(4, step * 0.12);

            if (direction > 0) {
                if (track.scrollLeft >= maxScroll - tolerance) {
                    track.scrollTo({ left: 0, behavior: "smooth" });
                    return;
                }
                track.scrollBy({ left: step, behavior: "smooth" });
                return;
            }

            if (track.scrollLeft <= tolerance) {
                track.scrollTo({ left: maxScroll, behavior: "smooth" });
                return;
            }
            track.scrollBy({ left: -step, behavior: "smooth" });
        }

        previous.addEventListener("click", function () { move(-1); });
        next.addEventListener("click", function () { move(1); });
    });
})();


(function () {
    const SITE_SCOPE = "/site-internet-legodingo13/";
    const installButton = document.getElementById("installShortcutButton");
    const modal = document.getElementById("shortcutInstallModal");
    const closeButton = document.getElementById("shortcutInstallClose");
    const status = document.getElementById("shortcutInstallStatus");

    // IMPORTANT :
    // .card utilise backdrop-filter, ce qui peut transformer un élément
    // position:fixed enfant en élément "fixé" par rapport à la carte/page.
    // On déplace donc la modale directement sous <body> pour qu'elle soit
    // toujours centrée par rapport à l'écran visible, quelle que soit
    // la position de défilement dans la page.
    if (modal && modal.parentElement !== document.body) {
        document.body.appendChild(modal);
    }

    let deferredInstallPrompt = window.__legodingoInstallPrompt || null;

    if ("serviceWorker" in navigator) {
        window.addEventListener("load", function () {
            navigator.serviceWorker
                .register(SITE_SCOPE + "sw.js?v=5", { scope: SITE_SCOPE, updateViaCache: "none" })
                .catch(function (error) {
                    console.warn("Service worker Legodingo13 non enregistré :", error);
                });
        });
    }

    if (!installButton && !modal) return;

    function isStandalone() {
        return window.matchMedia("(display-mode: standalone)").matches ||
            window.navigator.standalone === true;
    }

    function isIOS() {
        return /iphone|ipad|ipod/i.test(navigator.userAgent);
    }

    function isFirefox() {
        return /firefox/i.test(navigator.userAgent);
    }

    function openInfo(message) {
        if (!modal) return;
        if (status) status.textContent = message;
        modal.hidden = false;
        document.documentElement.style.overflow = "hidden";
    }

    function closeInfo() {
        if (!modal) return;
        modal.hidden = true;
        document.documentElement.style.overflow = "";
    }

    window.addEventListener("beforeinstallprompt", function (event) {
        event.preventDefault();
        deferredInstallPrompt = event;
        window.__legodingoInstallPrompt = event;
        if (installButton) {
            installButton.disabled = false;
            installButton.setAttribute("aria-label", "Installer Legodingo13");
        }
    });

    async function trackShortcutInstallation() {
        const strip = document.getElementById("installShortcutStrip");
        if (!strip || !window.LegodingoViews) return;
        if (location.origin !== "https://legodingo13.github.io") return;
        try { await window.LegodingoViews.track(strip.dataset.installViewPath); }
        catch (error) { console.warn("Compteur d'installations indisponible :", error); }
    }

    window.addEventListener("appinstalled", function () {
        deferredInstallPrompt = null;
        window.__legodingoInstallPrompt = null;
        if (installButton) installButton.textContent = "Installé";
        trackShortcutInstallation();
        openInfo("Legodingo13 a bien été installé. Tu peux maintenant l'ouvrir directement depuis ton bureau ou ton écran d'accueil.");
    });

    if (installButton) {
        installButton.addEventListener("click", async function () {
            if (isStandalone()) {
                openInfo("Legodingo13 est déjà installé et ouvert depuis son accès direct.");
                return;
            }

            const promptEvent = deferredInstallPrompt || window.__legodingoInstallPrompt;

            if (promptEvent) {
                try {
                    promptEvent.prompt();
                    const choice = await promptEvent.userChoice;

                    if (choice && choice.outcome === "accepted") {
                        installButton.textContent = "Installation…";
                    }

                    deferredInstallPrompt = null;
                    window.__legodingoInstallPrompt = null;
                    return;
                } catch (error) {
                    console.warn("Fenêtre d'installation non disponible :", error);
                }
            }

            if (isIOS()) {
                openInfo("Sur iPhone ou iPad, Apple ne permet pas au site de lancer automatiquement l'installation. Dans Safari : touche Partager, puis « Ajouter à l'écran d'accueil ».");
                return;
            }

            if (isFirefox()) {
                openInfo("Firefox sur ordinateur ne propose pas l'installation de ce type d'application web. Ouvre le site avec Chrome ou Edge pour utiliser le bouton Installer.");
                return;
            }

            openInfo("L'installation automatique n'est pas encore proposée par le navigateur. Recharge une fois cette page après la mise à jour du site. Avec Chrome ou Edge, tu peux aussi ouvrir le menu du navigateur puis choisir « Installer Legodingo13 ».");
        });
    }

    if (closeButton) closeButton.addEventListener("click", closeInfo);

    if (modal) {
        modal.addEventListener("click", function (event) {
            if (event.target === modal) closeInfo();
        });
    }
})()

</script>
"""


TUTORIALS_SCRIPT = r'''<script src="admin-config.js"></script>
<script>
(function () {
    const DATA_URL = "tutoriels-data.json";
    const REPO_OWNER = "Legodingo13";
    const REPO_NAME = "site-internet-legodingo13";
    const REPO_BRANCH = "main";
    const DATA_PATH = "tutoriels-data.json";
    const API_URL = `https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/contents/${DATA_PATH}`;
    const SHARE_BASE_URL = "https://legodingo13.github.io/site-internet-legodingo13/t/";

    const builtinEmojis = ["😀","😄","😂","❤️","👍","🎉","🔥","👑","🏰","⚔️","💬","📢","✅","❗","❓","🎯","🛠️","📷","🎬","🌟"];

    let tutorialData = { version: 1, menus: [], customEmojis: [] };
    let savedDataSnapshot = "";
    let adminMode = false;
    let adminToken = null;
    let openMenuId = null;
    let activeEditor = null;
    const editorRanges = new Map();

    const accordion = document.getElementById("tutorialAccordion");
    const adminToolbar = document.getElementById("tutorialAdminToolbar");
    const adminStatus = document.getElementById("tutorialAdminStatus");
    const backupRestoreInput = document.getElementById("tutorialRestoreBackupInput");
    const copyToast = document.getElementById("tutorialCopyToast");
    const settingsButton = document.getElementById("tutorialSettingsButton");
    const settingsPopover = document.getElementById("tutorialSettingsPopover");
    const editPageButton = document.getElementById("tutorialEditPageButton");

    const passwordModal = document.getElementById("tutorialPasswordModal");
    const passwordInput = document.getElementById("tutorialPasswordInput");
    const passwordError = document.getElementById("tutorialPasswordError");
    const passwordValidate = document.getElementById("tutorialPasswordValidate");

    const confirmModal = document.getElementById("tutorialConfirmModal");
    const confirmTitle = document.getElementById("tutorialConfirmTitle");
    const confirmText = document.getElementById("tutorialConfirmText");
    const confirmAccept = document.getElementById("tutorialConfirmAccept");
    const confirmCancel = document.getElementById("tutorialConfirmCancel");
    let confirmCallback = null;

    const videoModal = document.getElementById("tutorialVideoModal");
    const videoUrlInput = document.getElementById("tutorialVideoUrlInput");
    const videoUploadInput = document.getElementById("tutorialVideoUploadInput");
    const videoUploadSelected = document.getElementById("tutorialVideoUploadSelected");
    const videoExistingSelect = document.getElementById("tutorialVideoExistingSelect");
    const videoExistingRefresh = document.getElementById("tutorialVideoExistingRefresh");
    const videoExistingStatus = document.getElementById("tutorialVideoExistingStatus");
    const videoExistingPreview = document.getElementById("tutorialVideoExistingPreview");
    const videoDescriptionInput = document.getElementById("tutorialVideoDescriptionInput");
    const videoError = document.getElementById("tutorialVideoError");
    const videoAddButton = document.getElementById("tutorialVideoAdd");
    const videoSourceTabs = [...document.querySelectorAll("[data-video-source-mode]")];
    const videoSourcePanels = [...document.querySelectorAll("[data-video-source-panel]")];
    const VIDEO_UPLOAD_MAX_BYTES = 25 * 1024 * 1024;
    const VIDEO_UPLOAD_DIR = "tutorial-videos";
    const pendingVideoFiles = new Map();
    const pendingVideoPreviewUrls = new Map();
    let videoTargetMenuId = null;
    let videoInputMode = "youtube";
    let selectedVideoFile = null;
    let existingGithubVideos = null;

    const deleteMenuModal = document.getElementById("tutorialDeleteMenuModal");
    const deleteMenuSelect = document.getElementById("tutorialDeleteMenuSelect");
    const deleteMenuContinue = document.getElementById("tutorialDeleteMenuContinue");

    const orderMenuModal = document.getElementById("tutorialOrderMenuModal");
    const orderMenuList = document.getElementById("tutorialOrderMenuList");

    // Toutes les fenêtres de gestion des tutoriels doivent être de vraies
    // fenêtres liées au viewport. La grande carte du site utilise backdrop-filter,
    // ce qui crée un containing block pour les descendants position:fixed dans
    // certains navigateurs. Si une modale reste dans .card, elle peut donc être
    // centrée par rapport à la carte (ou décalée après défilement) au lieu de
    // l'écran visible. On rattache systématiquement chaque overlay directement
    // à <body>, comme c'est déjà le cas pour les fenêtres YouTube et PWA.
    const tutorialViewportModals = [
        passwordModal,
        confirmModal,
        videoModal,
        deleteMenuModal,
        orderMenuModal
    ];

    tutorialViewportModals.forEach(function (modal) {
        if (modal && modal.parentElement !== document.body) {
            document.body.appendChild(modal);
        }
    });

    function uid(prefix) {
        return prefix + "_" + Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 8);
    }

    function deepClone(value) {
        return JSON.parse(JSON.stringify(value));
    }

    function setStatus(message, kind) {
        if (!adminStatus) return;
        adminStatus.textContent = message || "";
        adminStatus.className = "tutorial-admin-status" + (kind ? " " + kind : "");
    }

    function dataChanged() {
        return JSON.stringify(tutorialData) !== savedDataSnapshot;
    }

    function sanitizeShareDescriptionValue(value) {
        return String(value || "")
            .replace(/(?:^|\s)(?:[^\s<>"'\\/]+[\\/])*[A-Za-z0-9][A-Za-z0-9._-]*\.(?:png|jpe?g|gif|webp|svg|avif|bmp|ico)(?:[?#][^\s<>]*)?(?=\s|$)/gi, " ")
            .replace(/\s+/g, " ")
            .trim();
    }

    function normalizeData(data) {
        if (!data || typeof data !== "object") data = {};
        if (!Array.isArray(data.menus)) data.menus = [];
        if (!Array.isArray(data.customEmojis)) data.customEmojis = [];
        data.version = 1;
        data.menus.forEach(menu => {
            if (!menu.id) menu.id = uid("menu");
            if (typeof menu.title !== "string") menu.title = "";
            if (typeof menu.slug !== "string") menu.slug = "";
            if (typeof menu.updatedAt !== "string") menu.updatedAt = "";
            if (typeof menu.shareTitle !== "string") menu.shareTitle = "";
            if (typeof menu.shareDescription !== "string") menu.shareDescription = "";
            menu.shareDescription = sanitizeShareDescriptionValue(menu.shareDescription);
            if (typeof menu.shareImage !== "string" || !menu.shareImage.startsWith("data:image/")) menu.shareImage = "";
            if (!Array.isArray(menu.blocks)) menu.blocks = [];
            menu.blocks.forEach(block => {
                if (!block.id) block.id = uid("block");
                if (block.type === "image") {
                    if (!Array.isArray(block.images)) {
                        block.images = [];
                        if (String(block.data || "").startsWith("data:image/")) {
                            block.images.push({
                                id: uid("img"),
                                data: block.data,
                                alt: block.alt || "Image du tutoriel",
                                title: typeof block.title === "string" ? block.title : ""
                            });
                        }
                    }
                    block.images = block.images.filter(image => image && String(image.data || "").startsWith("data:image/")).map(image => ({
                        id: image.id || uid("img"),
                        data: image.data,
                        alt: image.alt || "Image du tutoriel",
                        title: typeof image.title === "string" ? image.title : ""
                    }));
                    block.layout = block.layout === "carousel" ? "carousel" : "grid";
                    block.displaySize = ["large", "medium", "small"].includes(block.displaySize) ? block.displaySize : "large";
                    delete block.data;
                    delete block.alt;
                    delete block.title;
                }
                if (block.type === "video") {
                    block.description = typeof block.description === "string" ? block.description : "";
                    const uploaded = block.source === "upload" || String(block.src || "").startsWith("tutorial-videos/");
                    if (uploaded) {
                        block.source = "upload";
                        block.src = String(block.src || "");
                        block.name = String(block.name || block.src.split("/").pop() || "Vidéo importée");
                        block.mime = String(block.mime || "video/mp4");
                        block.size = Number(block.size || 0) || 0;
                        block.pending = Boolean(block.pending && !block.src);
                        delete block.url;
                    } else {
                        block.source = "youtube";
                        block.url = String(block.url || "");
                        delete block.src;
                        delete block.name;
                        delete block.mime;
                        delete block.size;
                        delete block.pending;
                    }
                }
            });
        });
        return data;
    }

    async function loadTutorialData() {
        try {
            const response = await fetch(DATA_URL + "?v=" + Date.now(), { cache: "no-store" });
            if (!response.ok) throw new Error("HTTP " + response.status);
            tutorialData = normalizeData(await response.json());
        } catch (error) {
            console.warn("Impossible de charger les tutoriels :", error);
            tutorialData = normalizeData({ version: 1, menus: [], customEmojis: [] });
        }
        savedDataSnapshot = JSON.stringify(tutorialData);
        if (!openTutorialFromHash(false)) render();
        else requestAnimationFrame(() => {
            const hash = decodeURIComponent(String(location.hash || "").replace(/^#/, ""));
            const target = hash ? document.getElementById(hash) : null;
            if (target) target.scrollIntoView({ behavior: "auto", block: "start" });
        });
    }

    function escapeHtml(value) {
        return String(value ?? "")
            .replaceAll("&", "&amp;")
            .replaceAll("<", "&lt;")
            .replaceAll(">", "&gt;")
            .replaceAll('"', "&quot;")
            .replaceAll("'", "&#039;");
    }

    function sanitizeRichHtml(htmlValue) {
        const template = document.createElement("template");
        template.innerHTML = String(htmlValue || "");

        /*
           Les anciennes versions de l'éditeur utilisaient parfois <font size="…">.
           On les convertit en spans avec une taille CSS exacte afin de conserver
           les tailles différentes déjà enregistrées dans les tutoriels.
        */
        const legacyFontSizes = {
            "1": "10px",
            "2": "13px",
            "3": "16px",
            "4": "18px",
            "5": "24px",
            "6": "32px",
            "7": "40px"
        };
        template.content.querySelectorAll("font").forEach(font => {
            const span = document.createElement("span");
            const legacySize = font.getAttribute("size");
            const inlineSize = font.style && font.style.fontSize ? font.style.fontSize : "";
            const size = inlineSize || legacyFontSizes[legacySize] || "";
            if (size) span.style.fontSize = size;
            while (font.firstChild) span.appendChild(font.firstChild);
            font.replaceWith(span);
        });

        const allowed = new Set(["B","STRONG","I","EM","U","SPAN","BR","DIV","P","IMG"]);
        const allowedStyles = new Set(["font-size","font-weight","font-style","text-decoration","text-align"]);

        function clean(node) {
            [...node.childNodes].forEach(child => {
                if (child.nodeType === Node.ELEMENT_NODE) {
                    if (!allowed.has(child.tagName)) {
                        child.replaceWith(document.createTextNode(child.textContent || ""));
                        return;
                    }
                    [...child.attributes].forEach(attr => {
                        const name = attr.name.toLowerCase();
                        if (child.tagName === "IMG") {
                            if (name === "src") {
                                if (!attr.value.startsWith("data:image/")) child.removeAttribute(attr.name);
                            } else if (name === "class") {
                                if (!attr.value.includes("tutorial-inline-emoji")) child.removeAttribute(attr.name);
                            } else if (name !== "alt") {
                                child.removeAttribute(attr.name);
                            }
                        } else if (name === "style") {
                            const safe = [];
                            attr.value.split(";").forEach(rule => {
                                const parts = rule.split(":");
                                if (parts.length < 2) return;
                                const prop = parts.shift().trim().toLowerCase();
                                const val = parts.join(":").trim();
                                if (allowedStyles.has(prop)) safe.push(prop + ":" + val);
                            });
                            if (safe.length) child.setAttribute("style", safe.join(";"));
                            else child.removeAttribute("style");
                        } else {
                            child.removeAttribute(attr.name);
                        }
                    });
                    clean(child);
                }
            });
        }
        clean(template.content);
        return template.innerHTML;
    }

    function normalizeTutorialLink(urlValue) {
        try {
            const parsed = new URL(String(urlValue || "").trim());
            if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return null;
            return parsed.href;
        } catch (error) {
            return null;
        }
    }

    function linkifyTutorialSyntax(htmlValue) {
        const template = document.createElement("template");
        template.innerHTML = sanitizeRichHtml(htmlValue);

        const walker = document.createTreeWalker(template.content, NodeFilter.SHOW_TEXT);
        const textNodes = [];
        while (walker.nextNode()) textNodes.push(walker.currentNode);

        /*
           Syntaxe de lien utilisée dans les tutoriels :
           (Nom du lien)[https://exemple.com/]
        */
        const linkPattern = /\(([^()\[\]\n]{1,200})\)\[(https?:\/\/[^\]\s]+)\]/g;

        textNodes.forEach(node => {
            const value = node.nodeValue || "";
            linkPattern.lastIndex = 0;

            let match;
            let lastIndex = 0;
            let hasLink = false;
            const fragment = document.createDocumentFragment();

            while ((match = linkPattern.exec(value)) !== null) {
                const href = normalizeTutorialLink(match[2]);
                if (!href) continue;

                fragment.appendChild(document.createTextNode(value.slice(lastIndex, match.index)));

                const link = document.createElement("a");
                link.className = "tutorial-link";
                link.href = href;
                link.target = "_blank";
                link.rel = "noopener noreferrer";
                link.textContent = match[1];
                fragment.appendChild(link);

                lastIndex = linkPattern.lastIndex;
                hasLink = true;
            }

            if (!hasLink) return;

            fragment.appendChild(document.createTextNode(value.slice(lastIndex)));
            node.replaceWith(fragment);
        });

        return template.innerHTML;
    }

    function youtubeId(url) {
        const value = String(url || "").trim();
        const patterns = [
            /youtu\.be\/([A-Za-z0-9_-]{6,})/,
            /youtube\.com\/watch\?[^#]*v=([A-Za-z0-9_-]{6,})/,
            /youtube\.com\/shorts\/([A-Za-z0-9_-]{6,})/,
            /youtube\.com\/embed\/([A-Za-z0-9_-]{6,})/
        ];
        for (const pattern of patterns) {
            const match = value.match(pattern);
            if (match) return match[1];
        }
        return null;
    }

    function formatBytes(value) {
        const bytes = Number(value || 0);
        if (!Number.isFinite(bytes) || bytes <= 0) return "0 octet";
        const units = ["octets", "Ko", "Mo", "Go"];
        let amount = bytes;
        let unit = 0;
        while (amount >= 1024 && unit < units.length - 1) {
            amount /= 1024;
            unit += 1;
        }
        return `${amount >= 10 || unit === 0 ? amount.toFixed(0) : amount.toFixed(1)} ${units[unit]}`;
    }

    function isSupportedUploadedVideo(file) {
        if (!file) return false;
        const type = String(file.type || "").toLowerCase();
        const name = String(file.name || "").toLowerCase();
        return type === "video/mp4" || type === "video/webm" || name.endsWith(".mp4") || name.endsWith(".webm");
    }

    function safeVideoFileName(name) {
        const raw = String(name || "video.mp4");
        const dot = raw.lastIndexOf(".");
        let stem = dot > 0 ? raw.slice(0, dot) : raw;
        let ext = dot > 0 ? raw.slice(dot).toLowerCase() : ".mp4";
        if (![".mp4", ".webm"].includes(ext)) ext = ".mp4";
        stem = stem.normalize("NFD").replace(/[\u0300-\u036f]/g, "")
            .replace(/[^A-Za-z0-9_-]+/g, "-")
            .replace(/^-+|-+$/g, "")
            .slice(0, 64) || "video";
        return stem + ext;
    }

    function videoApiUrl(path) {
        const encoded = String(path || "").split("/").filter(Boolean).map(encodeURIComponent).join("/");
        return `https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/contents/${encoded}`;
    }

    function videoRawGithubUrl(path) {
        const encoded = String(path || "").split("/").filter(Boolean).map(encodeURIComponent).join("/");
        return `https://raw.githubusercontent.com/${REPO_OWNER}/${REPO_NAME}/${encodeURIComponent(REPO_BRANCH)}/${encoded}`;
    }

    function renderExistingGithubVideos() {
        if (!videoExistingSelect) return;
        const items = Array.isArray(existingGithubVideos) ? existingGithubVideos : [];
        const previous = videoExistingSelect.value;
        videoExistingSelect.innerHTML = '<option value="">Choisir une vidéo déjà importée…</option>' + items.map(item =>
            `<option value="${escapeHtml(item.path)}">${escapeHtml(item.name)} · ${escapeHtml(formatBytes(item.size))}</option>`
        ).join("");
        if (items.some(item => item.path === previous)) videoExistingSelect.value = previous;
        if (videoExistingStatus) {
            videoExistingStatus.textContent = items.length
                ? `${items.length} vidéo${items.length > 1 ? "s" : ""} disponible${items.length > 1 ? "s" : ""} dans GitHub.`
                : "Aucune vidéo MP4/WebM n'est encore disponible dans tutorial-videos/.";
        }
        refreshExistingVideoPreview();
    }

    function refreshExistingVideoPreview() {
        if (!videoExistingPreview || !videoExistingSelect) return;
        const path = String(videoExistingSelect.value || "");
        if (!path) {
            videoExistingPreview.hidden = true;
            videoExistingPreview.removeAttribute("src");
            return;
        }
        videoExistingPreview.src = videoRawGithubUrl(path);
        videoExistingPreview.hidden = false;
    }

    async function loadExistingGithubVideos(force = false) {
        if (!force && Array.isArray(existingGithubVideos)) {
            renderExistingGithubVideos();
            return;
        }
        if (videoExistingStatus) videoExistingStatus.textContent = "Chargement des vidéos présentes sur GitHub…";
        if (videoExistingSelect) {
            videoExistingSelect.disabled = true;
            videoExistingSelect.innerHTML = '<option value="">Chargement…</option>';
        }
        try {
            const response = await githubRequest(videoApiUrl(VIDEO_UPLOAD_DIR) + `?ref=${encodeURIComponent(REPO_BRANCH)}`);
            const items = Array.isArray(response) ? response : [];
            existingGithubVideos = items
                .filter(item => item && item.type === "file" && /\.(?:mp4|webm)$/i.test(String(item.name || "")))
                .map(item => ({
                    name: String(item.name || "Vidéo"),
                    path: String(item.path || ""),
                    size: Number(item.size || 0) || 0,
                    mime: String(item.name || "").toLowerCase().endsWith(".webm") ? "video/webm" : "video/mp4"
                }))
                .filter(item => item.path.startsWith(VIDEO_UPLOAD_DIR + "/"))
                .sort((a, b) => a.name.localeCompare(b.name, "fr", { sensitivity: "base" }));
        } catch (error) {
            const message = String(error?.message || error || "");
            if (message.includes("GitHub 404")) {
                existingGithubVideos = [];
            } else {
                console.error(error);
                existingGithubVideos = [];
                if (videoExistingStatus) videoExistingStatus.textContent = "Impossible de charger la bibliothèque GitHub pour le moment.";
            }
        } finally {
            if (videoExistingSelect) videoExistingSelect.disabled = false;
            renderExistingGithubVideos();
        }
    }

    function fileToBase64(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => {
                const value = String(reader.result || "");
                const comma = value.indexOf(",");
                resolve(comma >= 0 ? value.slice(comma + 1) : value);
            };
            reader.onerror = () => reject(reader.error || new Error("Lecture du fichier impossible."));
            reader.readAsDataURL(file);
        });
    }

    function getPendingVideoPreviewUrl(blockId) {
        const file = pendingVideoFiles.get(blockId);
        if (!file) return "";
        if (!pendingVideoPreviewUrls.has(blockId)) {
            pendingVideoPreviewUrls.set(blockId, URL.createObjectURL(file));
        }
        return pendingVideoPreviewUrls.get(blockId);
    }

    function releasePendingVideo(blockId) {
        const url = pendingVideoPreviewUrls.get(blockId);
        if (url) URL.revokeObjectURL(url);
        pendingVideoPreviewUrls.delete(blockId);
        pendingVideoFiles.delete(blockId);
    }

    function collectUploadedVideoPaths(data) {
        const paths = new Set();
        (data?.menus || []).forEach(menu => (menu.blocks || []).forEach(block => {
            if (block?.type === "video" && block?.source === "upload" && String(block.src || "").startsWith(VIDEO_UPLOAD_DIR + "/")) {
                paths.add(String(block.src));
            }
        }));
        return paths;
    }

    function slugifyTutorialTitle(value) {
        const base = String(value || "")
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .toLowerCase()
            .replace(/[^a-z0-9]+/g, "-")
            .replace(/^-+|-+$/g, "")
            .slice(0, 72);
        return base || "tutoriel";
    }

    function menuAnchor(menu) {
        if (menu && String(menu.slug || "").trim()) return String(menu.slug).trim();
        const suffix = String(menu?.id || "menu").replace(/[^a-zA-Z0-9]/g, "").slice(-6).toLowerCase();
        return slugifyTutorialTitle(menu?.title || "tutoriel") + (suffix ? "-" + suffix : "");
    }

    function tutorialShareVersion(menu) {
        const raw = String(menu?.updatedAt || "").trim();
        if (!raw) return "1";
        const date = new Date(raw);
        if (!Number.isNaN(date.getTime())) return String(date.getTime());
        return raw.replace(/[^0-9A-Za-z_-]+/g, "").slice(0, 32) || "1";
    }

    function tutorialShareUrl(menu) {
        const anchor = menuAnchor(menu);
        return SHARE_BASE_URL + encodeURIComponent(anchor) + ".html?v=" + encodeURIComponent(tutorialShareVersion(menu));
    }

    function ensureUniqueMenuSlugs(menus) {
        const used = new Set();
        (menus || []).forEach(menu => {
            let slug = String(menu.slug || "").trim();
            if (!slug) slug = slugifyTutorialTitle(menu.title);
            let candidate = slug;
            let index = 2;
            while (used.has(candidate)) {
                candidate = slug + "-" + index;
                index += 1;
            }
            menu.slug = candidate;
            used.add(candidate);
        });
    }

    function formatTutorialDate(value) {
        if (!value) return "";
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return "";
        return new Intl.DateTimeFormat("fr-FR", {
            day: "numeric",
            month: "long",
            year: "numeric"
        }).format(date);
    }

    function comparableMenu(menu) {
        const copy = deepClone(menu || {});
        delete copy.updatedAt;
        return copy;
    }

    function renderPublicBlock(block) {
        if (block.type === "text") {
            return `<div class="tutorial-public-block tutorial-text">${linkifyTutorialSyntax(block.html || "")}</div>`;
        }
        if (block.type === "image") {
            const images = Array.isArray(block.images) ? block.images.filter(image => String(image?.data || "").startsWith("data:image/")) : [];
            if (!images.length) return "";
            const displaySize = ["large", "medium", "small"].includes(block.displaySize) ? block.displaySize : "large";
            const displaySizeClass = `tutorial-image-size-${displaySize}`;

            /*
               Avec une seule image, on conserve volontairement l'affichage
               historique : une grande image seule, centrée, sans galerie ni
               carrousel autour d'elle.
            */
            if (images.length === 1) {
                const image = images[0];
                const title = String(image.title || "").trim();
                const alt = title || image.alt || "Image du tutoriel";
                return `<div class="tutorial-public-block tutorial-single-image ${displaySizeClass}">
                    <img class="tutorial-content-image" src="${escapeHtml(image.data)}" alt="${escapeHtml(alt)}" loading="lazy" decoding="async">
                    ${title ? `<div class="tutorial-image-caption">${escapeHtml(title)}</div>` : ""}
                </div>`;
            }

            if (block.layout === "carousel") {
                const slides = images.map((image, index) => {
                    const title = String(image.title || "").trim();
                    const alt = title || image.alt || "Image du tutoriel";
                    return `<div class="tutorial-carousel-slide${index === 0 ? " active" : ""}" data-carousel-index="${index}">
                        <button type="button" class="tutorial-image-open" data-image-src="${escapeHtml(image.data)}" data-image-alt="${escapeHtml(alt)}" aria-label="Agrandir l'image ${index + 1}">
                            <img class="tutorial-content-image" src="${escapeHtml(image.data)}" alt="${escapeHtml(alt)}" loading="lazy" decoding="async">
                        </button>
                        ${title ? `<div class="tutorial-image-caption">${escapeHtml(title)}</div>` : ""}
                    </div>`;
                }).join("");
                return `<div class="tutorial-public-block tutorial-carousel ${displaySizeClass}" data-carousel data-carousel-current="0">
                    <div class="tutorial-carousel-stage">${slides}</div>
                    <button type="button" class="tutorial-carousel-arrow tutorial-carousel-prev" data-carousel-prev data-foe-arrow data-normal="foe_carousel_left_normal.png" data-hover="foe_carousel_left_hover.png" data-down="foe_carousel_left_push.png" aria-label="Image précédente" title="Image précédente"><img src="foe_carousel_left_normal.png" alt=""></button>
                    <button type="button" class="tutorial-carousel-arrow tutorial-carousel-next" data-carousel-next data-foe-arrow data-normal="foe_carousel_right_normal.png" data-hover="foe_carousel_right_hover.png" data-down="foe_carousel_right_push.png" aria-label="Image suivante" title="Image suivante"><img src="foe_carousel_right_normal.png" alt=""></button>
                    <div class="tutorial-carousel-position"><span data-carousel-position>1</span> / ${images.length}</div>
                </div>`;
            }

            const cells = images.map((image, index) => {
                const title = String(image.title || "").trim();
                const alt = title || image.alt || "Image du tutoriel";
                return `<figure class="tutorial-image-figure">
                    <button type="button" class="tutorial-image-open" data-image-src="${escapeHtml(image.data)}" data-image-alt="${escapeHtml(alt)}" aria-label="Agrandir l'image ${index + 1}">
                        <img class="tutorial-content-image" src="${escapeHtml(image.data)}" alt="${escapeHtml(alt)}" loading="lazy" decoding="async">
                    </button>
                    ${title ? `<figcaption class="tutorial-image-caption">${escapeHtml(title)}</figcaption>` : ""}
                </figure>`;
            }).join("");
            return `<div class="tutorial-public-block tutorial-image-grid ${displaySizeClass}">${cells}</div>`;
        }
        if (block.type === "video") {
            const description = String(block.description || "").trim();
            const caption = description ? `<div class="tutorial-video-caption">${escapeHtml(description)}</div>` : "";
            if (block.source === "upload") {
                const src = String(block.src || "");
                if (!src.startsWith(VIDEO_UPLOAD_DIR + "/")) return "";
                const mime = String(block.mime || (src.toLowerCase().endsWith(".webm") ? "video/webm" : "video/mp4"));
                return `<div class="tutorial-public-block tutorial-video-block"><div class="tutorial-video-wrap"><video controls playsinline preload="metadata" loading="lazy" aria-label="Vidéo du tutoriel"><source src="${escapeHtml(src)}" type="${escapeHtml(mime)}">Ton navigateur ne peut pas lire cette vidéo.</video></div>${caption}</div>`;
            }
            const id = youtubeId(block.url);
            if (!id) return "";
            return `<div class="tutorial-public-block tutorial-video-block"><div class="tutorial-video-wrap"><iframe src="https://www.youtube-nocookie.com/embed/${encodeURIComponent(id)}" title="Vidéo YouTube" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" allowfullscreen></iframe></div>${caption}</div>`;
        }
        return "";
    }

    function renderPublic() {
        if (!tutorialData.menus.length) {
            accordion.innerHTML = '<div class="tutorial-empty">Les tutoriels seront ajoutés prochainement.</div>';
            return;
        }
        accordion.innerHTML = tutorialData.menus.map(menu => {
            const isOpen = menu.id === openMenuId;
            const blocks = menu.blocks.map(renderPublicBlock).join("");
            const anchor = menuAnchor(menu);
            const shareUrl = tutorialShareUrl(menu);
            const updatedLabel = formatTutorialDate(menu.updatedAt);
            const updatedHtml = updatedLabel ? `<div class="tutorial-menu-updated">Dernière mise à jour : ${escapeHtml(updatedLabel)}</div>` : "";
            return `<section id="${escapeHtml(anchor)}" class="tutorial-menu${isOpen ? " open" : ""}" data-menu-id="${escapeHtml(menu.id)}">
                <a class="tutorial-anchor-link" href="${escapeHtml(shareUrl)}" title="Copier le lien de partage de ce tutoriel" aria-label="Copier le lien de partage de ${escapeHtml(menu.title)}">🔗</a>
                <button type="button" class="tutorial-menu-header" data-action="toggle-menu" data-menu-id="${escapeHtml(menu.id)}" aria-expanded="${isOpen ? "true" : "false"}">
                    <span>${escapeHtml(menu.title)}</span><span class="tutorial-menu-arrow">›</span>
                </button>
                <div class="tutorial-menu-panel">${updatedHtml}${blocks}</div>
            </section>`;
        }).join("");
        bindAccordionEvents();
        bindAnchorEvents();
        bindTutorialImageEvents();
    }

    function renderAdminBlock(menu, block, blockIndex) {
        const controls = `<div class="tutorial-block-controls">
            <button type="button" class="tutorial-block-move" data-action="move-block-up" data-menu-id="${menu.id}" data-block-id="${block.id}" title="Monter cet élément" aria-label="Monter cet élément" ${blockIndex === 0 ? "disabled" : ""}>↑</button>
            <button type="button" class="tutorial-block-move" data-action="move-block-down" data-menu-id="${menu.id}" data-block-id="${block.id}" title="Descendre cet élément" aria-label="Descendre cet élément" ${blockIndex === menu.blocks.length - 1 ? "disabled" : ""}>↓</button>
            <button type="button" class="tutorial-block-remove" data-action="remove-block" data-menu-id="${menu.id}" data-block-id="${block.id}" title="Supprimer ce contenu" aria-label="Supprimer cet élément">×</button>
        </div>`;
        if (block.type === "text") {
            return `<div class="tutorial-admin-block" data-block-id="${block.id}">
                ${controls}
                <div class="tutorial-editor-toolbar" data-editor-id="editor_${block.id}">
                    <button type="button" data-command="bold"><strong>G</strong></button>
                    <button type="button" data-command="italic"><em>I</em></button>
                    <button type="button" data-command="underline"><u>S</u></button>
                    <select data-action="font-size" title="Taille de la police" aria-label="Taille de la police">
                        <option value="">Taille</option>
                        <option value="10">10 px</option>
                        <option value="11">11 px</option>
                        <option value="12">12 px</option>
                        <option value="13">13 px</option>
                        <option value="14">14 px</option>
                        <option value="15">15 px</option>
                        <option value="16">16 px</option>
                        <option value="18">18 px</option>
                        <option value="20">20 px</option>
                        <option value="22">22 px</option>
                        <option value="24">24 px</option>
                        <option value="26">26 px</option>
                        <option value="28">28 px</option>
                        <option value="32">32 px</option>
                        <option value="36">36 px</option>
                        <option value="40">40 px</option>
                        <option value="48">48 px</option>
                        <option value="56">56 px</option>
                        <option value="64">64 px</option>
                        <option value="72">72 px</option>
                    </select>
                    <button type="button" data-command="justifyLeft">↤</button>
                    <button type="button" data-command="justifyCenter">↔</button>
                    <button type="button" data-command="justifyRight">↦</button>
                    <button type="button" data-action="toggle-emoji" data-editor-id="editor_${block.id}">Emoji</button>
                </div>
                <div id="editor_${block.id}" class="tutorial-editor" contenteditable="true" data-menu-id="${menu.id}" data-block-id="${block.id}">${sanitizeRichHtml(block.html || "")}</div>
                <div class="tutorial-emoji-picker" data-emoji-picker-for="editor_${block.id}" hidden></div>
            </div>`;
        }
        if (block.type === "image") {
            const images = Array.isArray(block.images) ? block.images : [];
            const isSingleImage = images.length === 1;
            const previews = images.length ? images.map((image, imageIndex) => `<div class="tutorial-admin-image-item">
                <div class="tutorial-admin-image-actions">
                    <button type="button" class="tutorial-admin-image-move" data-action="move-image-up" data-menu-id="${menu.id}" data-block-id="${block.id}" data-image-id="${image.id}" title="Déplacer cette image vers la gauche / avant" aria-label="Monter cette image dans l'ordre" ${imageIndex === 0 ? "disabled" : ""}>↑</button>
                    <button type="button" class="tutorial-admin-image-move" data-action="move-image-down" data-menu-id="${menu.id}" data-block-id="${block.id}" data-image-id="${image.id}" title="Déplacer cette image vers la droite / après" aria-label="Descendre cette image dans l'ordre" ${imageIndex === images.length - 1 ? "disabled" : ""}>↓</button>
                    <button type="button" class="tutorial-admin-image-remove" data-action="remove-image-from-block" data-menu-id="${menu.id}" data-block-id="${block.id}" data-image-id="${image.id}" title="Retirer cette image" aria-label="Retirer cette image">×</button>
                </div>
                <img class="tutorial-admin-image-preview" src="${escapeHtml(image.data || "")}" alt="Aperçu de l'image ${imageIndex + 1}">
                <label class="tutorial-admin-image-title-label">
                    <span>Titre de l'image</span>
                    <input class="tutorial-admin-image-title-input" type="text" maxlength="180" placeholder="Titre facultatif" value="${escapeHtml(image.title || "")}" data-action="image-title" data-menu-id="${menu.id}" data-block-id="${block.id}" data-image-id="${image.id}">
                </label>
                <span class="tutorial-admin-image-name">${escapeHtml(image.alt || `Image ${imageIndex + 1}`)}</span>
            </div>`).join("") : '<div class="tutorial-admin-image-empty">Aucune image dans cette partie.</div>';
            return `<div class="tutorial-admin-block" data-block-id="${block.id}">
                ${controls}
                <div class="tutorial-image-admin-head">
                    <strong>Partie image</strong>
                    <select class="tutorial-image-layout-select" data-action="image-layout" data-menu-id="${menu.id}" data-block-id="${block.id}" title="Mode d'affichage">
                        <option value="grid" ${block.layout !== "carousel" ? "selected" : ""}>Photos côte à côte</option>
                        <option value="carousel" ${block.layout === "carousel" ? "selected" : ""}>Déroulant d'images</option>
                    </select>
                    <select class="tutorial-image-size-select" data-action="image-display-size" data-menu-id="${menu.id}" data-block-id="${block.id}" title="Taille des images sur PC (image seule, côte à côte ou déroulant). Sur téléphone, l'affichage reste adapté à la largeur disponible.">
                        <option value="large" ${(block.displaySize || "large") === "large" ? "selected" : ""}>Taille PC : grande</option>
                        <option value="medium" ${block.displaySize === "medium" ? "selected" : ""}>Taille PC : moyenne</option>
                        <option value="small" ${block.displaySize === "small" ? "selected" : ""}>Taille PC : petite</option>
                    </select>
                    <button type="button" class="tutorial-image-add-more" data-action="add-images-to-block" data-menu-id="${menu.id}" data-block-id="${block.id}">+ Ajouter des images</button>
                    <input type="file" accept="image/*" multiple data-image-block-input="${block.id}" data-menu-id="${menu.id}" hidden>
                </div>
                <div class="tutorial-admin-image-list${isSingleImage ? " single-image" : ""}">${previews}</div>
            </div>`;
        }
        if (block.type === "video") {
            const descriptionField = `<label class="tutorial-admin-video-description-label"><span>Description de la vidéo</span><textarea class="tutorial-admin-video-description-input" maxlength="500" placeholder="Description facultative affichée sous la vidéo" data-action="video-description" data-menu-id="${menu.id}" data-block-id="${block.id}">${escapeHtml(block.description || "")}</textarea></label>`;
            if (block.source === "upload") {
                const pendingSrc = getPendingVideoPreviewUrl(block.id);
                const src = pendingSrc || String(block.src || "");
                const label = block.pending ? "Vidéo locale prête à être envoyée" : "Vidéo GitHub";
                return `<div class="tutorial-admin-block" data-block-id="${block.id}">${controls}<div class="tutorial-admin-video-preview"><strong>${label}</strong><br>${escapeHtml(block.name || block.src || "Vidéo")} · ${escapeHtml(formatBytes(block.size || pendingVideoFiles.get(block.id)?.size || 0))}${src ? `<video controls playsinline preload="metadata" src="${escapeHtml(src)}"></video>` : ""}${descriptionField}</div></div>`;
            }
            return `<div class="tutorial-admin-block" data-block-id="${block.id}">${controls}<div class="tutorial-admin-video-preview"><strong>Vidéo YouTube</strong><br>${escapeHtml(block.url || "")}${descriptionField}</div></div>`;
        }
        return "";
    }

    function renderAdmin() {
        if (!tutorialData.menus.length) {
            accordion.innerHTML = '<div class="tutorial-empty">Aucun menu déroulant. Utilise « Créer un menu déroulant » pour commencer.</div>';
            return;
        }
        accordion.innerHTML = tutorialData.menus.map(menu => {
            const isOpen = menu.id === openMenuId;
            const blocks = menu.blocks.map((block, blockIndex) => renderAdminBlock(menu, block, blockIndex)).join("");
            return `<section class="tutorial-menu${isOpen ? " open" : ""}" data-menu-id="${menu.id}">
                <button type="button" class="tutorial-menu-header" data-action="toggle-menu" data-menu-id="${menu.id}" aria-expanded="${isOpen ? "true" : "false"}">
                    <span>${escapeHtml(menu.title || "Menu sans titre")}</span><span class="tutorial-menu-arrow">›</span>
                </button>
                <div class="tutorial-menu-panel">
                    ${formatTutorialDate(menu.updatedAt) ? `<div class="tutorial-menu-updated">Dernière mise à jour : ${escapeHtml(formatTutorialDate(menu.updatedAt))}</div>` : ""}
                    <input class="tutorial-title-input" type="text" maxlength="140" placeholder="Titre du menu déroulant" value="${escapeHtml(menu.title)}" data-action="menu-title" data-menu-id="${menu.id}">
                    <div class="tutorial-share-settings">
                        <div class="tutorial-share-settings-head">
                            <strong>Aperçu du lien partagé</strong>
                            <span>Facultatif : si tu laisses un champ vide, le site crée automatiquement l’aperçu à partir du tutoriel.</span>
                        </div>
                        <label class="tutorial-share-field">
                            <span>Titre de l’aperçu Discord</span>
                            <input type="text" maxlength="140" placeholder="Automatique : ${escapeHtml(menu.title || "titre du tutoriel")}" value="${escapeHtml(menu.shareTitle || "")}" data-action="share-title" data-menu-id="${menu.id}">
                        </label>
                        <label class="tutorial-share-field">
                            <span>Description de l’aperçu Discord</span>
                            <textarea maxlength="300" placeholder="Automatique : le début du premier texte du tutoriel" data-action="share-description" data-menu-id="${menu.id}">${escapeHtml(menu.shareDescription || "")}</textarea>
                        </label>
                        <div class="tutorial-share-image-row">
                            ${menu.shareImage ? `<img class="tutorial-share-image-preview" src="${escapeHtml(menu.shareImage)}" alt="Image d’aperçu personnalisée">` : ""}
                            <div>
                                <div class="tutorial-share-image-actions">
                                    <button type="button" data-action="choose-share-image" data-menu-id="${menu.id}">${menu.shareImage ? "Changer l’image d’aperçu" : "Choisir une image d’aperçu"}</button>
                                    ${menu.shareImage ? `<button type="button" class="danger" data-action="remove-share-image" data-menu-id="${menu.id}">Retirer l’image personnalisée</button>` : ""}
                                </div>
                                <div class="tutorial-share-auto-note">Sans image personnalisée, la première image du tutoriel est utilisée automatiquement. S’il n’y en a aucune, le logo Legodingo13 est utilisé.</div>
                                <input type="file" accept="image/*" data-share-image-input="${menu.id}" hidden>
                            </div>
                        </div>
                    </div>
                    <div class="tutorial-add-blocks">
                        <button type="button" data-action="add-text" data-menu-id="${menu.id}">Texte</button>
                        <button type="button" data-action="add-image" data-menu-id="${menu.id}">Image</button>
                        <button type="button" data-action="add-video" data-menu-id="${menu.id}">Vidéo</button>
                    </div>
                    <input type="file" accept="image/*" multiple data-image-input-for="${menu.id}" hidden>
                    ${blocks}
                    <div class="tutorial-add-blocks bottom" aria-label="Ajouter une partie en bas du tutoriel">
                        <button type="button" data-action="add-text" data-menu-id="${menu.id}">Texte</button>
                        <button type="button" data-action="add-image" data-menu-id="${menu.id}">Image</button>
                        <button type="button" data-action="add-video" data-menu-id="${menu.id}">Vidéo</button>
                    </div>
                </div>
            </section>`;
        }).join("");
        bindAccordionEvents();
        bindAdminEvents();
    }

    function render() {
        if (adminMode) renderAdmin();
        else renderPublic();
    }

    function bindAccordionEvents() {
        accordion.querySelectorAll('[data-action="toggle-menu"]').forEach(button => {
            button.addEventListener("click", () => {
                const id = button.dataset.menuId;
                openMenuId = openMenuId === id ? null : id;
                render();
            });
        });
    }

    let copyToastTimer = null;

    function showCopyToast(message) {
        if (!copyToast) return;
        if (copyToastTimer) window.clearTimeout(copyToastTimer);
        copyToast.textContent = message;
        copyToast.hidden = false;
        copyToastTimer = window.setTimeout(() => {
            copyToast.hidden = true;
        }, 2200);
    }

    async function copyTextToClipboard(value) {
        const text = String(value || "");
        if (!text) return false;

        if (navigator.clipboard && window.isSecureContext) {
            try {
                await navigator.clipboard.writeText(text);
                return true;
            } catch (error) {
                // On tente ensuite la méthode de secours.
            }
        }

        const helper = document.createElement("textarea");
        helper.value = text;
        helper.setAttribute("readonly", "");
        helper.style.position = "fixed";
        helper.style.opacity = "0";
        helper.style.pointerEvents = "none";
        document.body.appendChild(helper);
        helper.select();
        helper.setSelectionRange(0, helper.value.length);
        let copied = false;
        try {
            copied = document.execCommand("copy");
        } catch (error) {
            copied = false;
        }
        helper.remove();
        return copied;
    }

    function bindAnchorEvents() {
        accordion.querySelectorAll(".tutorial-anchor-link").forEach(link => {
            link.addEventListener("click", async event => {
                event.preventDefault();
                const section = link.closest(".tutorial-menu");
                if (!section) return;
                const anchor = section.id;
                const directUrl = link.href || tutorialShareUrl(tutorialData.menus.find(menu => menuAnchor(menu) === anchor) || {});

                const copied = await copyTextToClipboard(directUrl);
                showCopyToast(copied ? "Lien du tutoriel copié dans le presse-papiers." : "Impossible de copier automatiquement le lien.");

                openMenuId = section.dataset.menuId || null;
                history.pushState(null, "", "#" + encodeURIComponent(anchor));
                renderPublic();
                requestAnimationFrame(() => {
                    const target = document.getElementById(anchor);
                    if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
                });
            });
        });
    }

    function ensureTutorialLightbox() {
        let lightbox = document.getElementById("tutorialImageLightbox");
        if (lightbox) return lightbox;
        lightbox = document.createElement("div");
        lightbox.id = "tutorialImageLightbox";
        lightbox.className = "tutorial-lightbox";
        lightbox.hidden = true;
        lightbox.innerHTML = `<button type="button" class="tutorial-lightbox-close" aria-label="Fermer l'image agrandie">×</button><img class="tutorial-lightbox-image" alt="Image agrandie">`;
        document.body.appendChild(lightbox);
        const close = () => {
            lightbox.hidden = true;
            const image = lightbox.querySelector(".tutorial-lightbox-image");
            if (image) image.removeAttribute("src");
        };
        lightbox.querySelector(".tutorial-lightbox-close").addEventListener("click", close);
        lightbox.addEventListener("click", event => {
            if (event.target === lightbox) close();
        });
        document.addEventListener("keydown", event => {
            if (event.key === "Escape" && !lightbox.hidden) close();
        });
        return lightbox;
    }

    function openTutorialLightbox(src, alt) {
        const lightbox = ensureTutorialLightbox();
        const image = lightbox.querySelector(".tutorial-lightbox-image");
        image.src = src;
        image.alt = alt || "Image du tutoriel agrandie";
        lightbox.hidden = false;
    }

    function updateCarousel(carousel, nextIndex) {
        const slides = [...carousel.querySelectorAll(".tutorial-carousel-slide")];
        if (!slides.length) return;
        let index = Number(nextIndex);
        if (!Number.isFinite(index)) index = 0;
        index = (index % slides.length + slides.length) % slides.length;
        slides.forEach((slide, slideIndex) => slide.classList.toggle("active", slideIndex === index));
        carousel.dataset.carouselCurrent = String(index);
        const position = carousel.querySelector("[data-carousel-position]");
        if (position) position.textContent = String(index + 1);
    }

    function bindTutorialFoeArrows(root) {
        (root || accordion).querySelectorAll("[data-foe-arrow]").forEach(button => {
            if (button.dataset.foeArrowBound === "1") return;
            button.dataset.foeArrowBound = "1";
            const image = button.querySelector("img");
            if (!image) return;
            const setState = state => {
                const src = button.dataset[state];
                if (src) image.src = src;
            };
            button.addEventListener("pointerenter", () => setState("hover"));
            button.addEventListener("pointerleave", () => setState("normal"));
            button.addEventListener("pointerdown", () => setState("down"));
            button.addEventListener("pointerup", () => setState("hover"));
            button.addEventListener("pointercancel", () => setState("normal"));
            button.addEventListener("focus", () => setState("hover"));
            button.addEventListener("blur", () => setState("normal"));
        });
    }

    function bindTutorialImageEvents() {
        bindTutorialFoeArrows(accordion);
        accordion.querySelectorAll(".tutorial-image-open").forEach(button => {
            button.addEventListener("click", event => {
                const carousel = button.closest("[data-carousel]");
                if (carousel && carousel.dataset.carouselSwiped === "1") {
                    carousel.dataset.carouselSwiped = "0";
                    event.preventDefault();
                    return;
                }
                openTutorialLightbox(button.dataset.imageSrc || "", button.dataset.imageAlt || "Image du tutoriel");
            });
        });

        accordion.querySelectorAll("[data-carousel]").forEach(carousel => {
            const previous = carousel.querySelector("[data-carousel-prev]");
            const next = carousel.querySelector("[data-carousel-next]");
            const move = direction => {
                const current = Number(carousel.dataset.carouselCurrent || 0);
                updateCarousel(carousel, current + direction);
            };
            if (previous) previous.addEventListener("click", () => move(-1));
            if (next) next.addEventListener("click", () => move(1));

            let startX = null;
            carousel.addEventListener("pointerdown", event => {
                if (event.pointerType === "mouse" && event.button !== 0) return;
                carousel.dataset.carouselSwiped = "0";
                startX = event.clientX;
            });
            carousel.addEventListener("pointerup", event => {
                if (startX === null) return;
                const delta = event.clientX - startX;
                startX = null;
                if (Math.abs(delta) < 45) return;
                carousel.dataset.carouselSwiped = "1";
                move(delta < 0 ? 1 : -1);
            });
            carousel.addEventListener("pointercancel", () => { startX = null; });
        });
    }

    function openTutorialFromHash(scroll = true) {
        const hash = decodeURIComponent(String(location.hash || "").replace(/^#/, ""));
        if (!hash) return false;
        const menu = tutorialData.menus.find(item => menuAnchor(item) === hash);
        if (!menu) return false;
        openMenuId = menu.id;
        render();
        if (scroll) {
            requestAnimationFrame(() => {
                const target = document.getElementById(hash);
                if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
            });
        }
        return true;
    }

    function findMenu(menuId) {
        return tutorialData.menus.find(menu => menu.id === menuId);
    }

    function findBlock(menu, blockId) {
        return menu ? menu.blocks.find(block => block.id === blockId) : null;
    }

    function markDirty() {
        setStatus(dataChanged() ? "Modifications non enregistrées." : "", "");
    }

    function rememberEditorSelection(editor) {
        if (!editor) return;
        const selection = window.getSelection();
        if (!selection || !selection.rangeCount) return;
        const range = selection.getRangeAt(0);
        if (!editor.contains(range.commonAncestorContainer)) return;
        editorRanges.set(editor.id, range.cloneRange());
    }

    function restoreEditorSelection(editor) {
        if (!editor) return false;
        const range = editorRanges.get(editor.id);
        editor.focus();
        if (!range) return false;
        const selection = window.getSelection();
        if (!selection) return false;
        selection.removeAllRanges();
        selection.addRange(range);
        return true;
    }

    function applyExactFontSize(editor, sizeValue) {
        const px = Number(sizeValue);
        if (!editor || !Number.isFinite(px) || px < 8 || px > 96) return;

        restoreEditorSelection(editor);

        /*
           execCommand reste utile pour envelopper correctement une sélection riche,
           mais sa taille 1-7 est trop limitée. On crée temporairement une balise FONT
           taille 7, puis on la remplace immédiatement par un SPAN CSS en pixels.
           Ainsi chaque portion de texte garde sa propre taille après sauvegarde.
        */
        document.execCommand("styleWithCSS", false, false);
        document.execCommand("fontSize", false, "7");

        editor.querySelectorAll('font[size="7"]').forEach(font => {
            const span = document.createElement("span");
            span.style.fontSize = px + "px";
            while (font.firstChild) span.appendChild(font.firstChild);
            font.replaceWith(span);
        });

        syncEditor(editor);
        rememberEditorSelection(editor);
    }

    function bindAdminEvents() {
        accordion.querySelectorAll('[data-action="menu-title"]').forEach(input => {
            input.addEventListener("input", () => {
                const menu = findMenu(input.dataset.menuId);
                if (menu) menu.title = input.value;
                const header = input.closest(".tutorial-menu").querySelector(".tutorial-menu-header span:first-child");
                if (header) header.textContent = input.value || "Menu sans titre";
                markDirty();
            });
        });

        accordion.querySelectorAll('[data-action="share-title"]').forEach(input => {
            input.addEventListener("input", () => {
                const menu = findMenu(input.dataset.menuId);
                if (!menu) return;
                menu.shareTitle = input.value;
                markDirty();
            });
        });

        accordion.querySelectorAll('[data-action="share-description"]').forEach(input => {
            input.addEventListener("input", () => {
                const menu = findMenu(input.dataset.menuId);
                if (!menu) return;
                menu.shareDescription = input.value;
                markDirty();
            });
        });

        accordion.querySelectorAll('[data-action="choose-share-image"]').forEach(button => {
            button.addEventListener("click", () => {
                const input = accordion.querySelector(`[data-share-image-input="${CSS.escape(button.dataset.menuId)}"]`);
                if (input) input.click();
            });
        });

        accordion.querySelectorAll('[data-share-image-input]').forEach(input => {
            input.addEventListener("change", async () => {
                const file = input.files && input.files[0];
                if (!file) return;
                const menu = findMenu(input.dataset.shareImageInput);
                if (!menu) return;
                try {
                    setStatus("Préparation de l’image d’aperçu…", "");
                    menu.shareImage = await compressImage(file, 1200, 630, .84, 500 * 1024);
                    openMenuId = menu.id;
                    renderAdmin();
                    markDirty();
                } catch (error) {
                    console.error(error);
                    setStatus("Impossible de préparer l’image d’aperçu.", "error");
                }
                input.value = "";
            });
        });

        accordion.querySelectorAll('[data-action="remove-share-image"]').forEach(button => {
            button.addEventListener("click", () => {
                const menu = findMenu(button.dataset.menuId);
                if (!menu) return;
                menu.shareImage = "";
                openMenuId = menu.id;
                renderAdmin();
                markDirty();
            });
        });

        accordion.querySelectorAll('[data-action="add-text"]').forEach(button => {
            button.addEventListener("click", () => {
                const menu = findMenu(button.dataset.menuId);
                if (!menu) return;
                menu.blocks.push({ id: uid("text"), type: "text", html: "" });
                openMenuId = menu.id;
                renderAdmin();
                markDirty();
            });
        });

        accordion.querySelectorAll('[data-action="add-image"]').forEach(button => {
            button.addEventListener("click", () => {
                const input = accordion.querySelector(`[data-image-input-for="${CSS.escape(button.dataset.menuId)}"]`);
                if (input) input.click();
            });
        });

        accordion.querySelectorAll('[data-image-input-for]').forEach(input => {
            input.addEventListener("change", async () => {
                const files = [...(input.files || [])];
                if (!files.length) return;
                try {
                    const menu = findMenu(input.dataset.imageInputFor);
                    if (!menu) return;
                    setStatus(`Préparation de ${files.length} image${files.length > 1 ? "s" : ""}…`, "");
                    const images = [];
                    for (const file of files) {
                        const data = await compressImage(file, 1600, 1600, .84, 650 * 1024);
                        images.push({ id: uid("img"), data, alt: file.name || "Image du tutoriel", title: "" });
                    }
                    menu.blocks.push({ id: uid("image"), type: "image", layout: "grid", displaySize: "large", images });
                    openMenuId = menu.id;
                    renderAdmin();
                    markDirty();
                } catch (error) {
                    console.error(error);
                    setStatus("Impossible d'importer une ou plusieurs images.", "error");
                }
                input.value = "";
            });
        });

        accordion.querySelectorAll('[data-action="add-images-to-block"]').forEach(button => {
            button.addEventListener("click", () => {
                const selector = `[data-image-block-input="${CSS.escape(button.dataset.blockId)}"]`;
                const input = accordion.querySelector(selector);
                if (input) input.click();
            });
        });

        accordion.querySelectorAll('[data-image-block-input]').forEach(input => {
            input.addEventListener("change", async () => {
                const files = [...(input.files || [])];
                if (!files.length) return;
                const menu = findMenu(input.dataset.menuId);
                const block = findBlock(menu, input.dataset.imageBlockInput);
                if (!menu || !block || block.type !== "image") return;
                try {
                    setStatus(`Ajout de ${files.length} image${files.length > 1 ? "s" : ""}…`, "");
                    if (!Array.isArray(block.images)) block.images = [];
                    for (const file of files) {
                        const data = await compressImage(file, 1600, 1600, .84, 650 * 1024);
                        block.images.push({ id: uid("img"), data, alt: file.name || "Image du tutoriel", title: "" });
                    }
                    openMenuId = menu.id;
                    renderAdmin();
                    markDirty();
                } catch (error) {
                    console.error(error);
                    setStatus("Impossible d'ajouter une ou plusieurs images.", "error");
                }
                input.value = "";
            });
        });

        accordion.querySelectorAll('[data-action="image-title"]').forEach(input => {
            input.addEventListener("input", () => {
                const menu = findMenu(input.dataset.menuId);
                const block = findBlock(menu, input.dataset.blockId);
                if (!menu || !block || block.type !== "image" || !Array.isArray(block.images)) return;
                const image = block.images.find(item => item.id === input.dataset.imageId);
                if (!image) return;
                image.title = input.value;
                markDirty();
            });
        });

        accordion.querySelectorAll('[data-action="video-description"]').forEach(input => {
            input.addEventListener("input", () => {
                const menu = findMenu(input.dataset.menuId);
                const block = findBlock(menu, input.dataset.blockId);
                if (!menu || !block || block.type !== "video") return;
                block.description = input.value;
                markDirty();
            });
        });

        accordion.querySelectorAll('[data-action="move-image-up"], [data-action="move-image-down"]').forEach(button => {
            button.addEventListener("click", () => {
                const menu = findMenu(button.dataset.menuId);
                const block = findBlock(menu, button.dataset.blockId);
                if (!menu || !block || block.type !== "image" || !Array.isArray(block.images)) return;

                const currentIndex = block.images.findIndex(image => image.id === button.dataset.imageId);
                if (currentIndex < 0) return;
                const direction = button.dataset.action === "move-image-up" ? -1 : 1;
                const targetIndex = currentIndex + direction;
                if (targetIndex < 0 || targetIndex >= block.images.length) return;

                [block.images[currentIndex], block.images[targetIndex]] = [block.images[targetIndex], block.images[currentIndex]];
                openMenuId = menu.id;
                renderAdmin();
                markDirty();
            });
        });

        accordion.querySelectorAll('[data-action="remove-image-from-block"]').forEach(button => {
            button.addEventListener("click", () => {
                const menu = findMenu(button.dataset.menuId);
                const block = findBlock(menu, button.dataset.blockId);
                if (!menu || !block || !Array.isArray(block.images)) return;
                block.images = block.images.filter(image => image.id !== button.dataset.imageId);
                openMenuId = menu.id;
                renderAdmin();
                markDirty();
            });
        });

        accordion.querySelectorAll('[data-action="image-layout"]').forEach(select => {
            select.addEventListener("change", () => {
                const menu = findMenu(select.dataset.menuId);
                const block = findBlock(menu, select.dataset.blockId);
                if (!block || block.type !== "image") return;
                block.layout = select.value === "carousel" ? "carousel" : "grid";
                markDirty();
            });
        });

        accordion.querySelectorAll('[data-action="image-display-size"]').forEach(select => {
            select.addEventListener("change", () => {
                const menu = findMenu(select.dataset.menuId);
                const block = findBlock(menu, select.dataset.blockId);
                if (!block || block.type !== "image") return;
                block.displaySize = ["large", "medium", "small"].includes(select.value) ? select.value : "large";
                markDirty();
            });
        });

        accordion.querySelectorAll('[data-action="add-video"]').forEach(button => {
            button.addEventListener("click", () => openVideoModal(button.dataset.menuId));
        });

        accordion.querySelectorAll('[data-action="move-block-up"], [data-action="move-block-down"]').forEach(button => {
            button.addEventListener("click", () => {
                const menu = findMenu(button.dataset.menuId);
                if (!menu) return;

                const currentIndex = menu.blocks.findIndex(block => block.id === button.dataset.blockId);
                if (currentIndex < 0) return;

                const direction = button.dataset.action === "move-block-up" ? -1 : 1;
                const targetIndex = currentIndex + direction;
                if (targetIndex < 0 || targetIndex >= menu.blocks.length) return;

                [menu.blocks[currentIndex], menu.blocks[targetIndex]] = [menu.blocks[targetIndex], menu.blocks[currentIndex]];
                openMenuId = menu.id;
                renderAdmin();
                markDirty();
            });
        });

        accordion.querySelectorAll('[data-action="remove-block"]').forEach(button => {
            button.addEventListener("click", () => {
                const menu = findMenu(button.dataset.menuId);
                if (!menu) return;
                const blockId = button.dataset.blockId;
                releasePendingVideo(blockId);
                menu.blocks = menu.blocks.filter(block => block.id !== blockId);
                renderAdmin();
                markDirty();
            });
        });

        accordion.querySelectorAll(".tutorial-editor").forEach(editor => {
            editor.addEventListener("focus", () => {
                activeEditor = editor;
                rememberEditorSelection(editor);
            });
            editor.addEventListener("mouseup", () => rememberEditorSelection(editor));
            editor.addEventListener("keyup", () => rememberEditorSelection(editor));
            editor.addEventListener("input", () => {
                const menu = findMenu(editor.dataset.menuId);
                const block = findBlock(menu, editor.dataset.blockId);
                if (block) block.html = editor.innerHTML;
                rememberEditorSelection(editor);
                markDirty();
            });
        });

        accordion.querySelectorAll(".tutorial-editor-toolbar").forEach(toolbar => {
            toolbar.querySelectorAll("button[data-command]").forEach(button => {
                button.addEventListener("mousedown", event => event.preventDefault());
                button.addEventListener("click", () => {
                    const editor = document.getElementById(toolbar.dataset.editorId);
                    if (!editor) return;
                    editor.focus();
                    document.execCommand("styleWithCSS", false, true);
                    document.execCommand(button.dataset.command, false, null);
                    syncEditor(editor);
                });
            });
            const size = toolbar.querySelector('select[data-action="font-size"]');
            if (size) {
                size.addEventListener("mousedown", () => {
                    const editor = document.getElementById(toolbar.dataset.editorId);
                    if (editor) rememberEditorSelection(editor);
                });
                size.addEventListener("change", () => {
                    const editor = document.getElementById(toolbar.dataset.editorId);
                    if (!editor || !size.value) return;
                    applyExactFontSize(editor, size.value);
                    size.value = "";
                });
            }
        });

        accordion.querySelectorAll('[data-action="toggle-emoji"]').forEach(button => {
            button.addEventListener("mousedown", event => event.preventDefault());
            button.addEventListener("click", () => {
                const picker = accordion.querySelector(`[data-emoji-picker-for="${CSS.escape(button.dataset.editorId)}"]`);
                if (!picker) return;
                const willOpen = picker.hidden;
                accordion.querySelectorAll(".tutorial-emoji-picker").forEach(p => p.hidden = true);
                if (willOpen) {
                    renderEmojiPicker(picker, button.dataset.editorId);
                    picker.hidden = false;
                }
            });
        });
    }

    function syncEditor(editor) {
        const menu = findMenu(editor.dataset.menuId);
        const block = findBlock(menu, editor.dataset.blockId);
        if (block) block.html = editor.innerHTML;
        markDirty();
    }

    function renderEmojiPicker(picker, editorId) {
        const nativeButtons = builtinEmojis.map(emoji => `<button type="button" class="tutorial-emoji-button" data-native-emoji="${escapeHtml(emoji)}">${emoji}</button>`).join("");
        const customButtons = tutorialData.customEmojis.map(emoji => `<button type="button" class="tutorial-emoji-button" data-custom-emoji-id="${escapeHtml(emoji.id)}" title="${escapeHtml(emoji.name || "Emoji personnalisé")}"><img src="${escapeHtml(emoji.data)}" alt=""></button>`).join("");
        picker.innerHTML = nativeButtons + customButtons + `<button type="button" class="tutorial-emoji-button tutorial-emoji-import" data-action="import-emoji">+ Ajouter un emoji</button><input type="file" accept="image/*" data-emoji-file hidden>`;

        picker.querySelectorAll("[data-native-emoji]").forEach(button => {
            button.addEventListener("mousedown", event => event.preventDefault());
            button.addEventListener("click", () => insertEmoji(editorId, button.dataset.nativeEmoji, false));
        });
        picker.querySelectorAll("[data-custom-emoji-id]").forEach(button => {
            button.addEventListener("mousedown", event => event.preventDefault());
            button.addEventListener("click", () => {
                const emoji = tutorialData.customEmojis.find(item => item.id === button.dataset.customEmojiId);
                if (emoji) insertEmoji(editorId, emoji, true);
            });
        });
        const importButton = picker.querySelector('[data-action="import-emoji"]');
        const fileInput = picker.querySelector("[data-emoji-file]");
        importButton.addEventListener("click", () => fileInput.click());
        fileInput.addEventListener("change", async () => {
            const file = fileInput.files && fileInput.files[0];
            if (!file) return;
            try {
                const data = await compressImage(file, 128, 128, .88, 55 * 1024);
                tutorialData.customEmojis.push({ id: uid("emoji"), name: file.name || "Emoji personnalisé", data });
                renderEmojiPicker(picker, editorId);
                markDirty();
            } catch (error) {
                setStatus("Impossible d'importer cet emoji.", "error");
            }
        });
    }

    function insertEmoji(editorId, emoji, custom) {
        const editor = document.getElementById(editorId);
        if (!editor) return;
        editor.focus();
        if (custom) {
            const htmlCode = `<img class="tutorial-inline-emoji" src="${emoji.data}" alt="${escapeHtml(emoji.name || "emoji")}">`;
            document.execCommand("insertHTML", false, htmlCode);
        } else {
            document.execCommand("insertText", false, emoji);
        }
        syncEditor(editor);
    }

    function dataUrlApproxBytes(dataUrl) {
        const comma = String(dataUrl || "").indexOf(",");
        const base64 = comma >= 0 ? String(dataUrl).slice(comma + 1) : String(dataUrl || "");
        return Math.ceil(base64.length * 0.75);
    }

    async function compressImage(file, maxWidth, maxHeight, quality, targetBytes = 650 * 1024) {
        if (!file.type.startsWith("image/")) throw new Error("Ce fichier n'est pas une image.");

        const dataUrl = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = reject;
            reader.readAsDataURL(file);
        });

        const image = await new Promise((resolve, reject) => {
            const img = new Image();
            img.onload = () => resolve(img);
            img.onerror = reject;
            img.src = dataUrl;
        });

        let scale = Math.min(1, maxWidth / image.width, maxHeight / image.height);
        let width = Math.max(1, Math.round(image.width * scale));
        let height = Math.max(1, Math.round(image.height * scale));
        let currentQuality = Math.min(.9, Math.max(.55, Number(quality || .82)));
        let result = "";

        for (let attempt = 0; attempt < 9; attempt += 1) {
            const canvas = document.createElement("canvas");
            canvas.width = width;
            canvas.height = height;
            const ctx = canvas.getContext("2d");
            ctx.imageSmoothingEnabled = true;
            ctx.imageSmoothingQuality = "high";
            ctx.drawImage(image, 0, 0, width, height);
            result = canvas.toDataURL("image/webp", currentQuality);

            if (dataUrlApproxBytes(result) <= targetBytes) break;

            if (currentQuality > .62) {
                currentQuality = Math.max(.60, currentQuality - .07);
            } else {
                width = Math.max(640, Math.round(width * .88));
                height = Math.max(360, Math.round(height * .88));
                currentQuality = .72;
            }
        }

        return result;
    }

    function openPasswordModal() {
        settingsPopover.hidden = true;
        passwordError.textContent = "";
        passwordInput.value = "";
        passwordModal.hidden = false;
        document.documentElement.style.overflow = "hidden";
        setTimeout(() => passwordInput.focus(), 20);
    }

    function closePasswordModal() {
        passwordModal.hidden = true;
        passwordInput.value = "";
        passwordError.textContent = "";
        document.documentElement.style.overflow = "";
    }

    function base64ToBytes(value) {
        const binary = atob(value);
        return Uint8Array.from(binary, char => char.charCodeAt(0));
    }

    async function decryptAdminToken(password) {
        const config = window.LEGODINGO13_ADMIN_CONFIG;
        if (!config || !config.ciphertext || !config.salt || !config.iv) {
            throw new Error("CONFIG_ABSENTE");
        }
        const encoder = new TextEncoder();
        const material = await crypto.subtle.importKey("raw", encoder.encode(password), "PBKDF2", false, ["deriveKey"]);
        const key = await crypto.subtle.deriveKey(
            { name: "PBKDF2", salt: base64ToBytes(config.salt), iterations: Number(config.iterations || 310000), hash: "SHA-256" },
            material,
            { name: "AES-GCM", length: 256 },
            false,
            ["decrypt"]
        );
        const clear = await crypto.subtle.decrypt({ name: "AES-GCM", iv: base64ToBytes(config.iv) }, key, base64ToBytes(config.ciphertext));
        return new TextDecoder().decode(clear).trim();
    }

    async function validatePassword() {
        const password = passwordInput.value;
        passwordError.textContent = "";
        if (!password) {
            passwordError.textContent = "Entre le mot de passe.";
            return;
        }
        passwordValidate.disabled = true;
        passwordValidate.textContent = "Vérification…";
        try {
            const token = await decryptAdminToken(password);
            if (!(token.startsWith("github_pat_") || token.startsWith("ghp_"))) throw new Error("TOKEN_INVALIDE");
            adminToken = token;
            adminMode = true;
            openMenuId = tutorialData.menus[0]?.id || null;
            adminToolbar.hidden = false;
            settingsButton.hidden = true;
            settingsPopover.hidden = true;
            closePasswordModal();
            setStatus("Vue gestion activée.", "success");
            renderAdmin();
        } catch (error) {
            if (String(error.message) === "CONFIG_ABSENTE") {
                passwordError.textContent = "La configuration administrateur n'est pas encore installée sur le site.";
            } else {
                passwordError.textContent = "Mot de passe incorrect.";
            }
        } finally {
            passwordValidate.disabled = false;
            passwordValidate.textContent = "Valider";
        }
    }

    function openConfirm(title, message, acceptLabel, callback) {
        confirmTitle.textContent = title;
        confirmText.textContent = message;
        confirmAccept.textContent = acceptLabel || "Valider";
        confirmCallback = callback;
        confirmModal.hidden = false;
    }
    function closeConfirm() {
        confirmModal.hidden = true;
        confirmCallback = null;
    }

    function createMenuRequest() {
        openConfirm("Créer un menu déroulant", "Confirmer la création d'un nouveau menu déroulant ?", "Créer", () => {
            const menu = { id: uid("menu"), title: "", slug: "", updatedAt: "", shareTitle: "", shareDescription: "", shareImage: "", blocks: [] };
            tutorialData.menus.push(menu);
            openMenuId = menu.id;
            closeConfirm();
            renderAdmin();
            markDirty();
            const input = accordion.querySelector(`[data-action="menu-title"][data-menu-id="${CSS.escape(menu.id)}"]`);
            if (input) input.focus();
        });
    }

    function deleteMenuRequest() {
        if (!tutorialData.menus.length) {
            setStatus("Aucun menu déroulant à supprimer.", "error");
            return;
        }
        deleteMenuSelect.innerHTML = tutorialData.menus.map((menu, index) => {
            const label = String(menu.title || "").trim() || `Menu sans titre ${index + 1}`;
            return `<option value="${escapeHtml(menu.id)}">${escapeHtml(label)}</option>`;
        }).join("");
        if (openMenuId && tutorialData.menus.some(menu => menu.id === openMenuId)) {
            deleteMenuSelect.value = openMenuId;
        }
        deleteMenuModal.hidden = false;
        setTimeout(() => deleteMenuSelect.focus(), 20);
    }

    function closeDeleteMenuModal() {
        deleteMenuModal.hidden = true;
    }

    function continueDeleteMenu() {
        const menu = findMenu(deleteMenuSelect.value);
        if (!menu) {
            closeDeleteMenuModal();
            setStatus("Le menu sélectionné est introuvable.", "error");
            return;
        }
        closeDeleteMenuModal();
        openConfirm(
            "Supprimer un menu déroulant",
            `Supprimer « ${menu.title || "Menu sans titre"} » ? Cette action ne sera définitive qu'après l'enregistrement.`,
            "Supprimer",
            () => {
                tutorialData.menus = tutorialData.menus.filter(item => item.id !== menu.id);
                if (openMenuId === menu.id) openMenuId = null;
                closeConfirm();
                renderAdmin();
                markDirty();
            }
        );
    }

    function openOrderMenuModal() {
        if (!tutorialData.menus.length) {
            setStatus("Aucun menu déroulant à réorganiser.", "error");
            return;
        }
        renderOrderMenuList();
        orderMenuModal.hidden = false;
    }

    function closeOrderMenuModal() {
        orderMenuModal.hidden = true;
    }

    function renderOrderMenuList() {
        orderMenuList.innerHTML = tutorialData.menus.map((menu, index) => {
            const label = String(menu.title || "").trim() || `Menu sans titre ${index + 1}`;
            return `<div class="tutorial-order-row" data-order-row-id="${escapeHtml(menu.id)}">
                <div class="tutorial-order-name">${escapeHtml(label)}</div>
                <div class="tutorial-order-buttons">
                    <button type="button" data-action="move-menu-up" data-menu-id="${escapeHtml(menu.id)}" title="Monter" aria-label="Monter ${escapeHtml(label)}" ${index === 0 ? "disabled" : ""}>↑</button>
                    <button type="button" data-action="move-menu-down" data-menu-id="${escapeHtml(menu.id)}" title="Descendre" aria-label="Descendre ${escapeHtml(label)}" ${index === tutorialData.menus.length - 1 ? "disabled" : ""}>↓</button>
                </div>
            </div>`;
        }).join("");

        orderMenuList.querySelectorAll('[data-action="move-menu-up"], [data-action="move-menu-down"]').forEach(button => {
            button.addEventListener("click", () => {
                const index = tutorialData.menus.findIndex(menu => menu.id === button.dataset.menuId);
                if (index < 0) return;
                const direction = button.dataset.action === "move-menu-up" ? -1 : 1;
                const target = index + direction;
                if (target < 0 || target >= tutorialData.menus.length) return;
                [tutorialData.menus[index], tutorialData.menus[target]] = [tutorialData.menus[target], tutorialData.menus[index]];
                renderOrderMenuList();
                renderAdmin();
                markDirty();
            });
        });
    }

    function setVideoInputMode(mode) {
        videoInputMode = ["youtube", "upload", "github"].includes(mode) ? mode : "youtube";
        videoSourceTabs.forEach(button => button.classList.toggle("active", button.dataset.videoSourceMode === videoInputMode));
        videoSourcePanels.forEach(panel => { panel.hidden = panel.dataset.videoSourcePanel !== videoInputMode; });
        videoError.textContent = "";
        if (videoInputMode === "github") loadExistingGithubVideos(false);
        setTimeout(() => {
            if (videoInputMode === "youtube") videoUrlInput.focus();
            else if (videoInputMode === "upload") videoUploadInput.focus();
            else if (videoExistingSelect) videoExistingSelect.focus();
        }, 20);
    }

    function refreshSelectedVideoLabel() {
        if (!selectedVideoFile) {
            videoUploadSelected.textContent = "Aucun fichier sélectionné.";
            return;
        }
        videoUploadSelected.textContent = `${selectedVideoFile.name} · ${formatBytes(selectedVideoFile.size)}`;
    }

    function openVideoModal(menuId) {
        videoTargetMenuId = menuId;
        videoUrlInput.value = "";
        videoUploadInput.value = "";
        if (videoDescriptionInput) videoDescriptionInput.value = "";
        if (videoExistingSelect) videoExistingSelect.value = "";
        if (videoExistingPreview) { videoExistingPreview.hidden = true; videoExistingPreview.removeAttribute("src"); }
        selectedVideoFile = null;
        refreshSelectedVideoLabel();
        videoError.textContent = "";
        videoModal.hidden = false;
        setVideoInputMode("youtube");
    }
    function closeVideoModal() {
        videoModal.hidden = true;
        videoTargetMenuId = null;
        selectedVideoFile = null;
        videoUploadInput.value = "";
        if (videoDescriptionInput) videoDescriptionInput.value = "";
        if (videoExistingSelect) videoExistingSelect.value = "";
        if (videoExistingPreview) { videoExistingPreview.hidden = true; videoExistingPreview.removeAttribute("src"); }
        videoError.textContent = "";
    }
    function addVideoFromModal() {
        const menu = findMenu(videoTargetMenuId);
        if (!menu) return closeVideoModal();
        const description = String(videoDescriptionInput?.value || "").trim();

        if (videoInputMode === "youtube") {
            const id = youtubeId(videoUrlInput.value);
            if (!id) {
                videoError.textContent = "Entre un lien YouTube valide.";
                return;
            }
            menu.blocks.push({ id: uid("video"), type: "video", source: "youtube", url: videoUrlInput.value.trim(), description });
        } else if (videoInputMode === "upload") {
            const file = selectedVideoFile;
            if (!file) {
                videoError.textContent = "Choisis une vidéo à importer depuis ton PC.";
                return;
            }
            if (!isSupportedUploadedVideo(file)) {
                videoError.textContent = "Format non pris en charge. Utilise un fichier MP4 ou WebM.";
                return;
            }
            if (file.size > VIDEO_UPLOAD_MAX_BYTES) {
                videoError.textContent = `La vidéo dépasse la limite de ${formatBytes(VIDEO_UPLOAD_MAX_BYTES)}.`;
                return;
            }
            const blockId = uid("video");
            pendingVideoFiles.set(blockId, file);
            menu.blocks.push({
                id: blockId,
                type: "video",
                source: "upload",
                src: "",
                name: file.name,
                mime: file.type || (file.name.toLowerCase().endsWith(".webm") ? "video/webm" : "video/mp4"),
                size: file.size,
                pending: true,
                description
            });
        } else {
            const path = String(videoExistingSelect?.value || "");
            const existing = (existingGithubVideos || []).find(item => item.path === path);
            if (!existing) {
                videoError.textContent = "Choisis une vidéo déjà présente sur GitHub.";
                return;
            }
            menu.blocks.push({
                id: uid("video"),
                type: "video",
                source: "upload",
                src: existing.path,
                name: existing.name,
                mime: existing.mime,
                size: existing.size,
                pending: false,
                description
            });
        }
        openMenuId = menu.id;
        closeVideoModal();
        renderAdmin();
        markDirty();
    }

    function backupTimestamp(date = new Date()) {
        const pad = value => String(value).padStart(2, "0");
        return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}_${pad(date.getHours())}-${pad(date.getMinutes())}-${pad(date.getSeconds())}`;
    }

    function downloadTutorialBackup() {
        try {
            if (pendingVideoFiles.size) {
                setStatus("Enregistre d’abord les vidéos locales avant de télécharger une sauvegarde : le fichier JSON ne peut pas contenir les fichiers vidéo eux-mêmes.", "error");
                return;
            }
            const cleanData = normalizeData(deepClone(tutorialData));
            ensureUniqueMenuSlugs(cleanData.menus);
            const json = JSON.stringify(cleanData, null, 2);
            const blob = new Blob([json], { type: "application/json;charset=utf-8" });
            const url = URL.createObjectURL(blob);
            const link = document.createElement("a");
            link.href = url;
            link.download = `tutoriels-legodingo13-sauvegarde-${backupTimestamp()}.json`;
            document.body.appendChild(link);
            link.click();
            link.remove();
            setTimeout(() => URL.revokeObjectURL(url), 1000);
            setStatus("Sauvegarde téléchargée sur ton ordinateur.", "success");
        } catch (error) {
            console.error(error);
            setStatus("Impossible de créer la sauvegarde des tutoriels.", "error");
        }
    }

    function requestRestoreTutorialBackup() {
        if (!backupRestoreInput) return;
        backupRestoreInput.value = "";
        backupRestoreInput.click();
    }

    async function readRestoreTutorialBackup(event) {
        const file = event.target.files && event.target.files[0];
        event.target.value = "";
        if (!file) return;

        let parsed;
        try {
            parsed = JSON.parse(await file.text());
        } catch (error) {
            setStatus("Le fichier sélectionné n'est pas un fichier JSON valide.", "error");
            return;
        }

        if (!parsed || typeof parsed !== "object" || !Array.isArray(parsed.menus)) {
            setStatus("Cette sauvegarde n'est pas reconnue : la liste des tutoriels est absente.", "error");
            return;
        }

        let restored;
        try {
            restored = normalizeData(deepClone(parsed));
            ensureUniqueMenuSlugs(restored.menus);
        } catch (error) {
            console.error(error);
            setStatus("Cette sauvegarde ne peut pas être restaurée.", "error");
            return;
        }

        const menuCount = restored.menus.length;
        const imageCount = restored.menus.reduce((total, menu) => total + (menu.blocks || []).reduce((subtotal, block) => {
            return subtotal + (block.type === "image" && Array.isArray(block.images) ? block.images.length : 0);
        }, 0), 0);
        const details = `${menuCount} menu${menuCount > 1 ? "s" : ""}${imageCount ? ` et ${imageCount} image${imageCount > 1 ? "s" : ""}` : ""}`;

        openConfirm(
            "Restaurer une sauvegarde",
            `Restaurer « ${file.name} » (${details}) ? Le contenu actuellement affiché dans la vue gestion sera remplacé. Rien ne sera publié sur le site tant que tu ne cliques pas sur « Enregistrer les modifications de la page ».`,
            "Restaurer",
            () => {
                tutorialData = restored;
                openMenuId = tutorialData.menus.length ? tutorialData.menus[0].id : null;
                closeConfirm();
                renderAdmin();
                markDirty();
                setStatus("Sauvegarde restaurée dans l'éditeur. Vérifie le contenu puis clique sur « Enregistrer les modifications de la page » pour la publier.", "success");
            }
        );
    }

    function bytesToBase64(bytes) {
        let binary = "";
        const chunk = 0x8000;
        for (let i = 0; i < bytes.length; i += chunk) {
            binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
        }
        return btoa(binary);
    }

    function utf8ToBase64(value) {
        return bytesToBase64(new TextEncoder().encode(value));
    }

    async function githubRequest(url, options = {}) {
        const headers = Object.assign({
            "Accept": "application/vnd.github+json",
            "Authorization": `Bearer ${adminToken}`,
            "X-GitHub-Api-Version": "2022-11-28"
        }, options.headers || {});
        const response = await fetch(url, Object.assign({}, options, { headers }));
        if (!response.ok) {
            const details = await response.text();
            throw new Error(`GitHub ${response.status}: ${details}`);
        }
        return response.status === 204 ? null : response.json();
    }

    function validateBeforeSave() {
        for (const menu of tutorialData.menus) {
            if (!String(menu.title || "").trim()) {
                openMenuId = menu.id;
                renderAdmin();
                setStatus("Impossible d'enregistrer : chaque menu déroulant doit avoir un titre.", "error");
                const input = accordion.querySelector(`[data-action="menu-title"][data-menu-id="${CSS.escape(menu.id)}"]`);
                if (input) input.focus();
                return false;
            }
            for (const block of (menu.blocks || [])) {
                if (block.type === "video" && block.source === "upload" && !String(block.src || "") && !pendingVideoFiles.has(block.id)) {
                    openMenuId = menu.id;
                    renderAdmin();
                    setStatus("Impossible d'enregistrer : une vidéo locale n'est plus disponible. Supprime ce bloc puis importe à nouveau la vidéo.", "error");
                    return false;
                }
            }
        }
        return true;
    }

    async function savePage() {
        if (!adminToken || !validateBeforeSave()) return;
        setStatus("Préparation de l’enregistrement…", "");
        const saveButton = document.getElementById("tutorialSavePage");
        if (saveButton) saveButton.disabled = true;

        try {
            let previousData = { menus: [] };
            try {
                previousData = JSON.parse(savedDataSnapshot || '{"menus":[]}');
            } catch (error) {
                previousData = { menus: [] };
            }

            const cleanData = deepClone(tutorialData);
            const nowIso = new Date().toISOString();
            ensureUniqueMenuSlugs(cleanData.menus);

            const pendingEntries = [...pendingVideoFiles.entries()].filter(([blockId]) =>
                cleanData.menus.some(menu => menu.blocks.some(block => block.id === blockId && block.type === "video" && block.source === "upload"))
            );

            const videoChanges = [];
            let uploadIndex = 0;
            for (const [blockId, file] of pendingEntries) {
                uploadIndex += 1;
                if (!isSupportedUploadedVideo(file)) throw new Error(`La vidéo « ${file.name} » n'est pas en MP4/WebM.`);
                if (file.size > VIDEO_UPLOAD_MAX_BYTES) throw new Error(`La vidéo « ${file.name} » dépasse ${formatBytes(VIDEO_UPLOAD_MAX_BYTES)}.`);
                const block = cleanData.menus.flatMap(menu => menu.blocks).find(item => item.id === blockId);
                if (!block) continue;

                const path = `${VIDEO_UPLOAD_DIR}/${blockId}-${safeVideoFileName(file.name)}`;
                setStatus(`Préparation de la vidéo ${uploadIndex}/${pendingEntries.length}…`, "");
                const content = await fileToBase64(file);
                videoChanges.push({ blockId, path, file, content });
                block.src = path;
                block.name = file.name;
                block.mime = file.type || (file.name.toLowerCase().endsWith(".webm") ? "video/webm" : "video/mp4");
                block.size = file.size;
                block.pending = false;
            }

            const previousMenus = new Map((previousData.menus || []).map(menu => [menu.id, menu]));
            cleanData.menus.forEach(menu => {
                const previous = previousMenus.get(menu.id);
                const changed = !previous || JSON.stringify(comparableMenu(menu)) !== JSON.stringify(comparableMenu(previous));
                if (!menu.updatedAt || changed) menu.updatedAt = nowIso;
                (menu.blocks || []).forEach(block => { if (block.type === "video") delete block.pending; });
            });
            cleanData.updatedAt = nowIso;

            // Les vidéos déjà importées forment désormais une bibliothèque réutilisable.
            // Supprimer un bloc vidéo du tutoriel ne supprime donc plus le fichier GitHub :
            // il reste disponible dans l'onglet « Déjà sur GitHub ».

            setStatus("Création d’une mise à jour GitHub unique…", "");
            const refData = await githubRequest(`https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/git/ref/heads/${encodeURIComponent(REPO_BRANCH)}`);
            const parentCommitSha = refData.object.sha;
            const parentCommit = await githubRequest(`https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/git/commits/${parentCommitSha}`);

            const dataBlob = await githubRequest(`https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/git/blobs`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ content: utf8ToBase64(JSON.stringify(cleanData, null, 2)), encoding: "base64" })
            });

            const tree = [{ path: DATA_PATH, mode: "100644", type: "blob", sha: dataBlob.sha }];

            let blobIndex = 0;
            for (const change of videoChanges) {
                blobIndex += 1;
                setStatus(`Envoi de la vidéo ${blobIndex}/${videoChanges.length} vers GitHub…`, "");
                const blob = await githubRequest(`https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/git/blobs`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ content: change.content, encoding: "base64" })
                });
                tree.push({ path: change.path, mode: "100644", type: "blob", sha: blob.sha });
            }

            const newTree = await githubRequest(`https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/git/trees`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ base_tree: parentCommit.tree.sha, tree })
            });

            const commit = await githubRequest(`https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/git/commits`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    message: videoChanges.length
                        ? "Mise à jour Tutoriels de jeu et vidéos"
                        : "Mise à jour de la page Tutoriels de jeu",
                    tree: newTree.sha,
                    parents: [parentCommitSha]
                })
            });

            await githubRequest(`https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/git/refs/heads/${encodeURIComponent(REPO_BRANCH)}`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ sha: commit.sha, force: false })
            });

            tutorialData = cleanData;
            videoChanges.forEach(change => releasePendingVideo(change.blockId));
            savedDataSnapshot = JSON.stringify(tutorialData);
            renderAdmin();
            setStatus("Modifications enregistrées en un seul commit. GitHub republiera automatiquement le site dans quelques instants.", "success");
        } catch (error) {
            console.error(error);
            const message = String(error?.message || error || "Erreur inconnue");
            setStatus(`Échec de l'enregistrement : ${message}`, "error");
        } finally {
            if (saveButton) saveButton.disabled = false;
        }
    }

    function quitAdmin() {
        const doQuit = () => {
            [...pendingVideoFiles.keys()].forEach(releasePendingVideo);
            adminMode = false;
            adminToken = null;
            adminToolbar.hidden = true;
            settingsButton.hidden = false;
            openMenuId = null;
            tutorialData = normalizeData(JSON.parse(savedDataSnapshot || '{"version":1,"menus":[],"customEmojis":[]}'));
            setStatus("", "");
            renderPublic();
        };
        if (dataChanged()) {
            openConfirm("Quitter la vue gestion", "Des modifications ne sont pas enregistrées. Quitter quand même ?", "Quitter", () => { closeConfirm(); doQuit(); });
        } else {
            doQuit();
        }
    }

    settingsButton.addEventListener("click", () => { settingsPopover.hidden = !settingsPopover.hidden; });
    editPageButton.addEventListener("click", openPasswordModal);
    passwordValidate.addEventListener("click", validatePassword);
    passwordInput.addEventListener("keydown", event => { if (event.key === "Enter") validatePassword(); });
    document.querySelectorAll('[data-close-password]').forEach(button => button.addEventListener("click", closePasswordModal));

    document.getElementById("tutorialCreateMenu").addEventListener("click", createMenuRequest);
    document.getElementById("tutorialDeleteMenu").addEventListener("click", deleteMenuRequest);
    document.getElementById("tutorialReorderMenus").addEventListener("click", openOrderMenuModal);
    document.getElementById("tutorialDownloadBackup").addEventListener("click", downloadTutorialBackup);
    document.getElementById("tutorialRestoreBackup").addEventListener("click", requestRestoreTutorialBackup);
    if (backupRestoreInput) backupRestoreInput.addEventListener("change", readRestoreTutorialBackup);
    document.getElementById("tutorialSavePage").addEventListener("click", savePage);
    document.getElementById("tutorialQuitAdmin").addEventListener("click", quitAdmin);

    deleteMenuContinue.addEventListener("click", continueDeleteMenu);
    document.querySelectorAll('[data-close-delete-menu]').forEach(button => button.addEventListener("click", closeDeleteMenuModal));

    document.querySelectorAll('[data-close-order-menu]').forEach(button => button.addEventListener("click", closeOrderMenuModal));

    confirmAccept.addEventListener("click", () => { if (confirmCallback) confirmCallback(); });
    confirmCancel.addEventListener("click", closeConfirm);
    document.querySelectorAll('[data-close-confirm]').forEach(button => button.addEventListener("click", closeConfirm));

    videoAddButton.addEventListener("click", addVideoFromModal);
    videoUrlInput.addEventListener("keydown", event => { if (event.key === "Enter") addVideoFromModal(); });
    videoSourceTabs.forEach(button => button.addEventListener("click", () => setVideoInputMode(button.dataset.videoSourceMode)));
    if (videoExistingRefresh) videoExistingRefresh.addEventListener("click", () => loadExistingGithubVideos(true));
    if (videoExistingSelect) videoExistingSelect.addEventListener("change", () => {
        refreshExistingVideoPreview();
        videoError.textContent = "";
    });
    videoUploadInput.addEventListener("change", () => {
        selectedVideoFile = videoUploadInput.files && videoUploadInput.files[0] ? videoUploadInput.files[0] : null;
        refreshSelectedVideoLabel();
        videoError.textContent = "";
        if (selectedVideoFile && !isSupportedUploadedVideo(selectedVideoFile)) {
            videoError.textContent = "Format non pris en charge. Utilise un fichier MP4 ou WebM.";
        } else if (selectedVideoFile && selectedVideoFile.size > VIDEO_UPLOAD_MAX_BYTES) {
            videoError.textContent = `La vidéo dépasse la limite de ${formatBytes(VIDEO_UPLOAD_MAX_BYTES)}.`;
        }
    });
    document.querySelectorAll('[data-close-video]').forEach(button => button.addEventListener("click", closeVideoModal));

    document.addEventListener("click", event => {
        if (!settingsPopover.hidden && !settingsPopover.contains(event.target) && event.target !== settingsButton) {
            settingsPopover.hidden = true;
        }
    });

    window.addEventListener("hashchange", () => {
        if (!adminMode) openTutorialFromHash(true);
    });

    loadTutorialData();
})();
</script>'''


# =========================================================
# GÉNÉRATION DES PAGES
# =========================================================

def navigation(active):
    links = [
        ("Accueil", "index.html", "accueil"),
        ("Discord", "discord.html", "discord"),
        ("YouTube", "youtube.html", "youtube"),
        ("Profil Legodingo13", "profil.html", "profil"),
        ("Tutoriels de jeu", "tutoriels.html", "tutoriels"),
    ]

    parts = []
    for label, href, key in links:
        cls = ' class="active"' if key == active else ""
        parts.append(f'<a href="{href}"{cls}>{label}</a>')
    return "".join(parts)


# Motifs décoratifs validés (aucune incidence sur les compteurs).
MOTIF_CSS = r"""
.stat.final-motif{position:relative;isolation:isolate;overflow:hidden}
.stat.final-motif::before{content:"";position:absolute;inset:0;z-index:-1;background-repeat:no-repeat;pointer-events:none;}
.stat.final-motif[data-motif="ages"]::before{background-image:url("motif-ages.webp");background-size:var(--pan-size,cover);background-position:var(--pan-pos,center);opacity:var(--intensity,0);}
.stat.final-motif[data-motif="village"]::before{background-image:url("motif-village.webp");background-position:right center;background-size:cover;opacity:calc(var(--intensity,0)*.93);mask-image:linear-gradient(90deg,transparent 0%,#0007 38%,#000 85%);}
.stat.final-motif>*{position:relative;z-index:1}.stat.final-motif .number,.stat.final-motif .label{text-shadow:0 1px 5px #0006}
"""
MOTIF_SCRIPT = r"""
<script>(()=>{const els=[...document.querySelectorAll('.stat.final-motif[data-motif="ages"]')];const update=()=>{for(const e of els){const w=e.clientWidth,h=e.clientHeight;if(!w||!h)continue;const W=w*2,H=h,IW=2048,IH=969,s=Math.max(W/IW,H/IH),sw=IW*s,sh=IH*s,x=e.dataset.orientation==='right'?w:0,y=(H-sh)*Number(e.dataset.framing)/100;e.style.setProperty('--pan-size',`${sw}px ${sh}px`);e.style.setProperty('--pan-pos',`${(W-sw)/2-x}px ${y}px`);}};update();window.addEventListener('resize',update);if(window.ResizeObserver){const ro=new ResizeObserver(update);els.forEach(e=>ro.observe(e));}})();</script>
"""


# Partage des cinq pages principales — proposition D validée.
HOME_SHARE_CSS = r"""
.home-share-widget{font-family:inherit;color:#fff;text-align:left;box-sizing:border-box;min-width:0}
.home-share-widget *{box-sizing:border-box}
.home-share-widget button,.home-share-widget select{font:inherit;cursor:pointer}
.home-share-widget svg{width:24px;height:24px;flex-shrink:0;vertical-align:middle;fill:none;stroke:currentColor;stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round}
.home-share-widget .share-title{font-size:17px;font-weight:800;line-height:1.25;color:#fff}
.home-share-widget .share-controls{display:flex;align-items:stretch;gap:8px;min-width:0}
.home-share-widget .share-select{min-width:0;max-width:100%;width:100%;font-size:14px;color:#f4f3f5;background:#23232a;border:1px solid #ffffff24;border-radius:10px;padding:10px 12px;color-scheme:dark;min-height:43px}
.home-share-widget .share-copy{display:flex;align-items:center;justify-content:center;gap:7px;white-space:nowrap;min-height:43px;font-size:14px;padding:10px 14px;border:1px solid #e6b56c80;border-radius:10px;box-shadow:0 6px 16px #c47a2b18;font-weight:750}
.home-share-widget .share-copy svg{width:17px;height:17px}
.home-share-widget .share-copy:hover{transform:translateY(-1px)}
.home-share-widget .share-copy.is-copied{background:#285b43;color:#e3ffec;border-color:#70a988;box-shadow:none}
.home-share-widget .share-status{display:none;font-size:12px;color:#acdcbf;line-height:1.45;margin-top:8px;overflow-wrap:anywhere}
.home-share-widget .share-status:not(:empty){display:block}
.home-share-widget .share-fallback{width:100%;padding:8px;background:#17171b;border:1px solid #fff3;border-radius:6px;color:#fff;margin-top:8px;font-size:12px}
.home-share-widget .share-fallback[hidden]{display:none}
.home-share-widget.share-d{display:flex;gap:14px;align-items:center;justify-content:center;flex-wrap:wrap;margin:25px 0 0;padding:16px 8px 0;border-top:1px solid #ffffff15}
.home-share-widget.share-d .share-title{font-size:15px;color:#ead6b9}
.home-share-widget.share-d .share-controls{flex:0 1 345px}
.home-share-widget.share-d .share-select{background:#ffffff08}
.home-share-widget.share-d .share-copy{background:#ffffff08;color:#f5d2a0;border:1px solid #d6aa5860;box-shadow:none}
.home-share-widget.share-d .share-copy.is-copied{background:#285b43;color:#e3ffec}
.home-share-widget.share-d .share-status,.home-share-widget.share-d .share-fallback{flex:0 0 100%;text-align:center;margin:0}
.home-share-widget button:focus-visible,.home-share-widget select:focus-visible{outline:2px solid #ffc979;outline-offset:3px}
@media(max-width:480px){.home-share-widget .share-title{font-size:15px}.home-share-widget .share-select{font-size:13px;padding:9px 7px}.home-share-widget .share-copy{font-size:12px;padding:9px 10px;gap:5px}.home-share-widget .share-copy svg{width:14px;height:14px}.home-share-widget.share-d{gap:10px}.home-share-widget.share-d .share-controls{flex-basis:100%}}

.home-share-widget.share-d .share-controls{min-width:0;max-width:100%}.home-share-widget .share-select{flex:1 1 0;min-width:0}.home-share-widget .share-copy{flex:0 0 auto}
"""
HOME_SHARE_MARKUP = f"""
<section id="homeShareWidget" class="home-share-widget share-d" aria-label="Partager le site">
    <div style="display:flex;align-items:center;gap:9px;color:#e8bc83">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 10.5 6.8-4M8.6 13.5l6.8 4"/></svg>
        <span class="share-title">Partage le site à ton entourage</span>
    </div>
    <div class="share-controls">
        <select class="share-select" aria-label="Page à partager">
            <option value="https://legodingo13.github.io/">Lien principal du site</option>
            <option value="{SITE_BASE}discord.html">Page Discord</option>
            <option value="{SITE_BASE}youtube.html">Page YouTube</option>
            <option value="{SITE_BASE}profil.html">Page Profil</option>
            <option value="{SITE_BASE}tutoriels.html">Page Tutoriels</option>
        </select>
        <button type="button" class="primary-button gold-button share-copy"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/></svg><span>Copier le lien</span></button>
    </div>
    <div class="share-status" role="status" aria-live="polite"></div>
    <input type="text" class="share-fallback" aria-label="Lien à copier manuellement" readonly hidden>
</section>
"""
HOME_SHARE_SCRIPT = r"""
<script>
(() => {
    const root = document.getElementById('homeShareWidget');
    if (!root) return;
    const sel = root.querySelector('.share-select');
    const btn = root.querySelector('.share-copy');
    const status = root.querySelector('.share-status');
    const fallback = root.querySelector('.share-fallback');
    const original = btn.innerHTML;
    const check = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 4 4L19 6"/></svg>';
    let timer, pending = false, revision = 0;
    function reset() {
        clearTimeout(timer);
        btn.classList.remove('is-copied');
        btn.innerHTML = original;
        status.textContent = '';
        fallback.hidden = true;
    }
    sel.addEventListener('change', () => { revision++; reset(); });
    btn.addEventListener('click', async () => {
        if (pending) return;
        pending = true;
        reset();
        const url = sel.value, currentRevision = revision;
        let ok = false;
        try {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                await navigator.clipboard.writeText(url);
                ok = true;
            }
        } catch (_) {}
        if (!ok) {
            const t = document.createElement('textarea');
            t.value = url;
            t.setAttribute('readonly', '');
            t.style.cssText = 'position:fixed;left:0;top:0;opacity:0;pointer-events:none';
            root.append(t);
            t.select();
            t.setSelectionRange(0, t.value.length);
            try { ok = document.execCommand('copy'); } catch (_) {}
            t.remove();
        }
        pending = false;
        if (currentRevision !== revision) return;
        if (ok) {
            btn.classList.add('is-copied');
            btn.innerHTML = check + '<span>Lien copié !</span>';
            status.textContent = 'Tu peux maintenant coller ce lien dans un message.';
            timer = setTimeout(reset, 3800);
        } else {
            fallback.value = url;
            fallback.hidden = false;
            fallback.focus();
            fallback.select();
            fallback.setSelectionRange(0, fallback.value.length);
            status.textContent = 'Copie automatique bloquée par ton navigateur. Le lien est sélectionné : Ctrl + C, ou appui long sur téléphone.';
        }
    });
})();
</script>
"""

def shell(filename, active, title, description, body, robots="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1", og_image="logo.png", og_type="website", canonical_override=None, structured_data=None):
    canonical = canonical_override or (SITE_BASE + ("" if filename == "index.html" else filename))
    og_image_url = og_image if str(og_image).startswith(("http://", "https://")) else SITE_BASE + str(og_image).lstrip("/")
    view_path = (
        PAGEVIEWS_BASE_PATH + "/"
        if filename == "index.html"
        else PAGEVIEWS_BASE_PATH + "/" + filename
    )
    extra_paths = tuple(PAGEVIEWS_BASE_PATH + "/" + name for name in ("discord.html","youtube.html","profil.html","tutoriels.html","__shortcut_installations__")) if filename == "index.html" else ()
    view_markup = pageviews_markup(view_path, extra_paths)
    json_ld_markup = ""
    if structured_data:
        payloads = structured_data if isinstance(structured_data, list) else [structured_data]
        json_ld_markup = "\n".join(
            '<script type="application/ld+json">'
            + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            + '</script>'
            for payload in payloads
            if isinstance(payload, dict)
        )

    # Le recadrage est identique à l'aperçu final, y compris sur mobile.
    has_motifs = filename in ("index.html", "discord.html", "youtube.html")
    motif_style = f"<style>{MOTIF_CSS}</style>" if has_motifs else ""
    motif_script = MOTIF_SCRIPT if has_motifs else ""
    home_share_style = f"<style>{HOME_SHARE_CSS}</style>" if filename == "index.html" else ""

    page = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">

<!-- Icône affichée dans l'onglet du navigateur -->
<link rel="icon" type="image/x-icon" href="favicon.ico?v=4">
<link rel="shortcut icon" type="image/x-icon" href="favicon.ico?v=4">
<link rel="icon" type="image/png" sizes="32x32" href="onglet_logo_optimise.png?v=4">
<link rel="apple-touch-icon" sizes="180x180" href="/site-internet-legodingo13/legodingo13_shortcut_180.png?v=2">
<link rel="manifest" href="/site-internet-legodingo13/manifest.webmanifest?v=2">
<meta name="theme-color" content="#151922">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Legodingo13">
<script>
window.__legodingoInstallPrompt = null;
window.addEventListener("beforeinstallprompt", function (event) {{
    event.preventDefault();
    window.__legodingoInstallPrompt = event;
}});
window.addEventListener("appinstalled", function () {{
    window.__legodingoInstallPrompt = null;
}});
</script>
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(description, quote=True)}">
<meta name="author" content="Legodingo13">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{html.escape(canonical, quote=True)}">
<meta property="og:locale" content="fr_FR">
<meta property="og:type" content="{html.escape(og_type, quote=True)}">
<meta property="og:site_name" content="Legodingo13">
<meta property="og:title" content="{html.escape(title, quote=True)}">
<meta property="og:description" content="{html.escape(description, quote=True)}">
<meta property="og:url" content="{html.escape(canonical, quote=True)}">
<meta property="og:image" content="{html.escape(og_image_url, quote=True)}">
<meta property="og:image:alt" content="{html.escape(title, quote=True)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(title, quote=True)}">
<meta name="twitter:description" content="{html.escape(description, quote=True)}">
<meta name="twitter:image" content="{html.escape(og_image_url, quote=True)}">
{GOOGLE_META}
{json_ld_markup}
<style>{CSS}</style>
{motif_style}
{home_share_style}
</head>
<body>
<main class="page">
<section class="card">
<header class="site-head">
    <div class="logo-zone">
        <button
            type="button"
            class="logo-trigger"
            id="logoKingTrigger"
            aria-label="Faire tomber le roi Legodingo13"
            title="Clique sur le logo"
        >
            <img src="logo.png" alt="Logo du serveur Discord Legodingo13" class="logo">
        </button>
    </div>
    <div class="badge">COMMUNAUTÉ LEGODINGO13</div>
    <nav class="nav" aria-label="Navigation principale">{navigation(active)}</nav>
</header>
<div class="content">{body}</div>
<footer class="footer">
    {view_markup}
    <div class="footer-copy">
        Dernière mise à jour automatique : <strong>{updated}</strong><br>
        <small>Site communautaire Legodingo13 • Forge of Empires</small>
    </div>
    <div class="footer-spacer" aria-hidden="true"></div>
</footer>
</section>
</main>
<button type="button" class="back-to-top" id="backToTop" aria-label="Remonter en haut de la page" title="Remonter en haut">
    <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
        <path d="M6 15l6-6 6 6"></path>
    </svg>
</button>
<script src="/site-internet-legodingo13/pageviews.js?v=5"></script>
{SCRIPT}
{motif_script}
</body>
</html>"""

    with open(os.path.join("_site", filename), "w", encoding="utf-8") as f:
        f.write(page)


def write_permanent_html_redirect(filename, target_url, title="Redirection - Legodingo13"):
    """Redirection instantanée adaptée à GitHub Pages (pas de contrôle des en-têtes HTTP)."""
    safe_target = html.escape(target_url, quote=True)
    js_target = json.dumps(target_url, ensure_ascii=False)
    page = f'''<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(title)}</title>
<meta name="robots" content="index, follow">
<link rel="canonical" href="{safe_target}">
<meta http-equiv="refresh" content="0; url={safe_target}">
<script>window.location.replace({js_target});</script>
</head>
<body>
<p>Cette page a été déplacée. <a href="{safe_target}">Continuer vers la nouvelle adresse</a>.</p>
</body>
</html>'''
    with open(os.path.join("_site", filename), "w", encoding="utf-8") as file:
        file.write(page)


def tutorial_share_slug(menu):
    """Reproduit la logique du lien direct utilisée dans le navigateur."""
    slug = str((menu or {}).get("slug", "") or "").strip()
    if slug:
        return slug

    title = str((menu or {}).get("title", "") or "")
    normalized = unicodedata.normalize("NFD", title)
    normalized = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    base = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")[:72] or "tutoriel"
    menu_id = re.sub(r"[^A-Za-z0-9]", "", str((menu or {}).get("id", "menu")))
    suffix = menu_id[-6:].lower()
    return base + ("-" + suffix if suffix else "")


def plain_text_from_tutorial_html(value):
    """Convertit le HTML d'un tutoriel en texte utilisable dans Open Graph.

    Les emojis personnalisés de l'éditeur sont des images (<img class="tutorial-inline-emoji">).
    Une description Open Graph étant du texte brut, Discord ne peut pas afficher ces images :
    on retire donc ces balises au lieu d'exposer leur nom de fichier dans l'aperçu.
    Les emojis Unicode natifs restent du texte et sont conservés normalement.
    """
    text = str(value or "")

    def replace_image(match):
        tag = match.group(0)

        # Emoji personnalisé = image. Le nom du fichier présent dans alt ne doit jamais
        # se retrouver dans og:description / twitter:description.
        if re.search(r'\bclass=["\'][^"\']*\btutorial-inline-emoji\b[^"\']*["\']', tag, flags=re.IGNORECASE):
            return " "

        alt_match = re.search(r'\balt=["\']([^"\']*)["\']', tag, flags=re.IGNORECASE)
        if not alt_match:
            return " "

        alt = html.unescape(alt_match.group(1)).strip()
        if not alt:
            return " "

        # Sécurité supplémentaire : ne jamais afficher un nom de fichier image comme texte
        # dans un aperçu Discord, même si la classe de l'emoji a disparu d'un ancien contenu.
        if re.search(r'\.(?:png|jpe?g|gif|webp|svg|avif|bmp|ico)(?:$|[?#])', alt, flags=re.IGNORECASE):
            return " "

        return " " + alt + " "

    text = re.sub(r"<img\b[^>]*>", replace_image, text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)

    # Certains anciens contenus/anciennes descriptions ont déjà transformé l'emoji
    # en simple nom de fichier. On retire donc aussi ces noms lorsqu'ils sont déjà
    # présents sous forme de texte brut (ex. achievement_icons_xxx.png).
    text = re.sub(
        r"(?<![\w.-])(?:[^\s<>\"'/]+[\\/])*[A-Za-z0-9][A-Za-z0-9._-]*\.(?:png|jpe?g|gif|webp|svg|avif|bmp|ico)(?:[?#][^\s<>]*)?",
        " ",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(r"\(([^()\[\]\n]{1,200})\)\[(https?://[^\]\s]+)\]", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def trim_share_description(value, limit=240):
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(value) <= limit:
        return value
    shortened = value[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return (shortened or value[: limit - 1]).rstrip() + "…"


def automatic_tutorial_description(menu):
    manual = str((menu or {}).get("shareDescription", "") or "").strip()
    if manual:
        # IMPORTANT : une description personnalisée pouvait contenir un ancien nom
        # de fichier d'emoji. Elle doit être nettoyée exactement comme le texte
        # automatique avant d'être exposée à Discord/Open Graph.
        cleaned_manual = plain_text_from_tutorial_html(manual)
        if cleaned_manual:
            return trim_share_description(cleaned_manual)

    for block in (menu or {}).get("blocks", []) or []:
        if isinstance(block, dict) and block.get("type") == "text":
            text = plain_text_from_tutorial_html(block.get("html", ""))
            if text:
                return trim_share_description(text)

    title = str((menu or {}).get("title", "") or "Tutoriel Forge of Empires").strip()
    return trim_share_description(f"Tutoriel Forge of Empires publié par Legodingo13 : {title}.")


def automatic_tutorial_image_data(menu):
    manual = str((menu or {}).get("shareImage", "") or "")
    if manual.startswith("data:image/"):
        return manual

    for block in (menu or {}).get("blocks", []) or []:
        if not isinstance(block, dict) or block.get("type") != "image":
            continue
        images = block.get("images")
        if isinstance(images, list):
            for image in images:
                if isinstance(image, dict):
                    data = str(image.get("data", "") or "")
                    if data.startswith("data:image/"):
                        return data
        legacy = str(block.get("data", "") or "")
        if legacy.startswith("data:image/"):
            return legacy
    return ""


def export_data_image(data_url, slug):
    match = re.match(r"^data:(image/[A-Za-z0-9.+-]+);base64,(.+)$", str(data_url or ""), flags=re.DOTALL)
    if not match:
        return None

    mime = match.group(1).lower()
    extension = {
        "image/webp": "webp",
        "image/png": "png",
        "image/jpeg": "jpg",
        "image/jpg": "jpg",
        "image/gif": "gif",
    }.get(mime)
    if not extension:
        return None

    try:
        binary = base64.b64decode(match.group(2), validate=False)
    except Exception:
        return None
    if not binary:
        return None

    safe_slug = re.sub(r"[^A-Za-z0-9._-]+", "-", slug).strip("-.") or "tutoriel"
    os.makedirs(os.path.join("_site", "previews"), exist_ok=True)
    relative = f"previews/{safe_slug}.{extension}"
    with open(os.path.join("_site", relative), "wb") as file:
        file.write(binary)
    return relative


def tutorial_share_version(menu):
    """Version stable par mise à jour pour forcer Discord à relire les métadonnées."""
    raw = str((menu or {}).get("updatedAt", "") or "").strip()
    if not raw:
        return "1"
    cleaned = re.sub(r"[^0-9A-Za-z_-]+", "", raw)[:32]
    return cleaned or "1"



def tutorial_video_id_from_url(value):
    value = str(value or "").strip()
    patterns = [
        r"youtu\.be/([A-Za-z0-9_-]{6,})",
        r"youtube\.com/watch\?[^#]*v=([A-Za-z0-9_-]{6,})",
        r"youtube\.com/shorts/([A-Za-z0-9_-]{6,})",
        r"youtube\.com/embed/([A-Za-z0-9_-]{6,})",
    ]
    for pattern in patterns:
        match = re.search(pattern, value, flags=re.IGNORECASE)
        if match:
            return match.group(1)
    return None


def clean_static_tutorial_html(value):
    """Nettoyage défensif du HTML riche avant insertion dans les pages SEO statiques."""
    text = str(value or "")
    text = re.sub(r"<(script|style|iframe|object|embed)\b[^>]*>.*?</\1\s*>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"\s+on[a-zA-Z]+\s*=\s*([\"']).*?\1", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"\s+on[a-zA-Z]+\s*=\s*[^\s>]+", "", text, flags=re.IGNORECASE)
    text = re.sub(r"javascript\s*:", "", text, flags=re.IGNORECASE)

    def replace_link(match):
        label = html.escape(match.group(1), quote=False)
        href = html.escape(match.group(2), quote=True)
        return f'<a href="{href}" target="_blank" rel="noopener noreferrer">{label}</a>'

    text = re.sub(r"\(([^()<>\[\]\n]{1,200})\)\[(https?://[^\]\s<>]+)\]", replace_link, text)
    return text


def export_tutorial_content_image(data_url, slug, index):
    match = re.match(r"^data:(image/[A-Za-z0-9.+-]+);base64,(.+)$", str(data_url or ""), flags=re.DOTALL)
    if not match:
        return None
    extension = {
        "image/webp": "webp",
        "image/png": "png",
        "image/jpeg": "jpg",
        "image/jpg": "jpg",
        "image/gif": "gif",
    }.get(match.group(1).lower())
    if not extension:
        return None
    try:
        binary = base64.b64decode(match.group(2), validate=False)
    except Exception:
        return None
    if not binary:
        return None
    safe_slug = re.sub(r"[^A-Za-z0-9._-]+", "-", slug).strip("-.") or "tutoriel"
    directory = os.path.join("_site", "tutorial-media", safe_slug)
    os.makedirs(directory, exist_ok=True)
    filename = f"image-{int(index):03d}.{extension}"
    with open(os.path.join(directory, filename), "wb") as file:
        file.write(binary)
    return f"../tutorial-media/{safe_slug}/{filename}"


def render_static_tutorial_blocks(menu, slug):
    """Rend le contenu d'un tutoriel en HTML visible et indexable par les moteurs de recherche."""
    parts = []
    media_index = 0
    for block in (menu or {}).get("blocks", []) or []:
        if not isinstance(block, dict):
            continue
        block_type = str(block.get("type", "") or "")
        if block_type == "text":
            rich = clean_static_tutorial_html(block.get("html", ""))
            if rich.strip():
                parts.append(f'<section class="guide-block guide-text">{rich}</section>')
            continue
        if block_type == "image":
            images = block.get("images", []) if isinstance(block.get("images"), list) else []
            if not images:
                legacy = str(block.get("data", "") or "")
                if legacy.startswith("data:image/"):
                    images = [{"data": legacy, "alt": block.get("alt", "Image du tutoriel"), "title": block.get("title", "")}]
            cells = []
            for image in images:
                if not isinstance(image, dict):
                    continue
                data = str(image.get("data", "") or "")
                if not data.startswith("data:image/"):
                    continue
                media_index += 1
                src = export_tutorial_content_image(data, slug, media_index)
                if not src:
                    continue
                title = str(image.get("title", "") or "").strip()
                alt = title or str(image.get("alt", "") or "Image du tutoriel")
                cells.append(
                    '<figure class="guide-figure">'
                    f'<img src="{html.escape(src, quote=True)}" alt="{html.escape(alt, quote=True)}" loading="lazy" decoding="async">'
                    + (f'<figcaption>{html.escape(title)}</figcaption>' if title else "")
                    + '</figure>'
                )
            if cells:
                size = str(block.get("displaySize", "large") or "large")
                if size not in ("large", "medium", "small"):
                    size = "large"
                layout = "single" if len(cells) == 1 else "grid"
                parts.append(f'<section class="guide-block guide-images guide-images-{layout} guide-size-{size}">' + "".join(cells) + '</section>')
            continue
        if block_type == "video":
            source = str(block.get("source", "") or "")
            src = str(block.get("src", "") or "").strip()
            description = str(block.get("description", "") or "").strip()
            caption = f'<div class="guide-video-caption">{html.escape(description)}</div>' if description else ""
            if source == "upload" and src.startswith("tutorial-videos/"):
                mime = str(block.get("mime", "") or ("video/webm" if src.lower().endswith(".webm") else "video/mp4"))
                safe_src = "../" + quote(src, safe="/-._~")
                parts.append(
                    '<section class="guide-block guide-video-block">'
                    '<div class="guide-video">'
                    f'<video controls playsinline preload="metadata" loading="lazy"><source src="{html.escape(safe_src, quote=True)}" type="{html.escape(mime, quote=True)}">Votre navigateur ne peut pas lire cette vidéo.</video>'
                    '</div>' + caption + '</section>'
                )
                continue
            url = str(block.get("url", "") or "").strip()
            video_id = tutorial_video_id_from_url(url)
            if video_id:
                safe_id = quote(video_id, safe="")
                menu_title = html.escape(str((menu or {}).get("title", "")), quote=True)
                parts.append(
                    '<section class="guide-block guide-video-block">'
                    '<div class="guide-video">'
                    f'<iframe src="https://www.youtube-nocookie.com/embed/{safe_id}" title="Vidéo du tutoriel {menu_title}" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" allowfullscreen></iframe>'
                    '</div>' + caption + '</section>'
                )
            continue
    return "\n".join(parts) or '<p class="guide-empty">Le contenu de ce tutoriel est disponible sur la page principale des tutoriels.</p>'


def normalize_lastmod(value, fallback):
    raw = str(value or "").strip()
    if not raw:
        return fallback
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return parsed.date().isoformat()
    except Exception:
        match = re.match(r"^(\d{4}-\d{2}-\d{2})", raw)
        return match.group(1) if match else fallback


def generate_tutorial_share_pages():
    '''Crée une vraie page indexable /t/<slug>.html pour chaque tutoriel.

    Ces pages servent à la fois d'aperçus Discord et de portes d'entrée SEO : elles
    contiennent réellement le tutoriel, ont une canonical propre et sont ajoutées au sitemap.
    '''
    data_path = "tutoriels-data.json"
    if not os.path.exists(data_path):
        print("ATTENTION : tutoriels-data.json absent, aucune page de tutoriel individuelle générée.")
        return []
    try:
        with open(data_path, "r", encoding="utf-8") as file:
            data = json.load(file)
    except Exception as error:
        print("ATTENTION : impossible de lire tutoriels-data.json pour les pages SEO :", error)
        return []
    menus = data.get("menus", []) if isinstance(data, dict) else []
    if not isinstance(menus, list):
        return []

    os.makedirs(os.path.join("_site", "t"), exist_ok=True)
    generated = []
    used_paths = set()
    build_date = datetime.now(timezone.utc).date().isoformat()

    guide_css = r'''\
:root { color-scheme: dark; }
* { box-sizing: border-box; }
html, body { min-height: 100%; }
body { margin:0; padding:34px 18px; font-family:Arial,Helvetica,sans-serif; color:#f4f5f7; background:linear-gradient(rgba(6,10,18,.52),rgba(6,10,18,.82)),url("../fond.png") center/cover no-repeat fixed; }
a { color:#ffd493; }
.guide-page { width:min(980px,100%); margin:0 auto; }
.guide-card { overflow:hidden; border:1px solid rgba(255,210,130,.23); border-radius:26px; background:linear-gradient(145deg,rgba(17,21,31,.97),rgba(31,20,18,.95)); box-shadow:0 30px 90px rgba(0,0,0,.58); }
.guide-head { padding:30px 34px 22px; text-align:center; border-bottom:1px solid rgba(255,255,255,.08); }
.guide-logo { width:125px; max-width:45%; height:auto; }
.guide-breadcrumbs { margin:18px 0 0; color:#aeb5bf; font-size:13px; }
.guide-breadcrumbs a { color:#d7dbe1; text-decoration:none; }
.guide-head h1 { margin:18px auto 10px; max-width:820px; font-size:clamp(30px,5vw,48px); line-height:1.08; }
.guide-description { max-width:780px; margin:0 auto; color:#cbd0d8; line-height:1.65; }
.guide-date { display:block; margin-top:12px; color:#8f98a7; font-size:12px; }
.guide-content { padding:30px 38px 36px; }
.guide-block + .guide-block { margin-top:22px; }
.guide-text { color:#e7e9ed; font-size:16px; line-height:1.75; overflow-wrap:anywhere; }
.guide-text p { margin:0 0 12px; }
.guide-text img.tutorial-inline-emoji { width:1.25em; height:1.25em; object-fit:contain; vertical-align:-.23em; }
.guide-images { display:grid; gap:14px; justify-content:center; align-items:start; }
.guide-images-single { grid-template-columns:minmax(0,1fr); }
.guide-images-grid { grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr)); }
.guide-figure { margin:0; min-width:0; text-align:center; }
.guide-figure img { display:block; width:auto; max-width:100%; height:auto; max-height:720px; margin:0 auto; border-radius:14px; box-shadow:0 14px 34px rgba(0,0,0,.32); }
.guide-size-medium .guide-figure img { max-width:min(760px,100%); }
.guide-size-small .guide-figure img { max-width:min(520px,100%); }
.guide-images-grid.guide-size-medium { grid-template-columns:repeat(auto-fit,minmax(min(210px,100%),320px)); }
.guide-images-grid.guide-size-small { grid-template-columns:repeat(auto-fit,minmax(min(160px,100%),240px)); }
.guide-figure figcaption { margin-top:8px; color:#cfd4dc; font-size:14px; }
.guide-video-block { width:100%; }
.guide-video { position:relative; width:100%; aspect-ratio:16/9; overflow:hidden; border-radius:15px; background:#000; }
.guide-video iframe,.guide-video video { position:absolute; inset:0; width:100%; height:100%; border:0; object-fit:contain; background:#000; }
.guide-video-caption { margin-top:9px; color:#cfd4dc; font-size:14px; line-height:1.5; text-align:center; white-space:pre-wrap; }
.guide-actions { display:flex; flex-wrap:wrap; justify-content:center; gap:10px; padding:0 38px 34px; }
.guide-button { display:inline-block; padding:12px 17px; border-radius:11px; text-decoration:none; color:#1d160f; background:linear-gradient(135deg,#ffd493,#e8a34b); font-weight:800; }
.guide-button.secondary { color:#eceff5; background:rgba(255,255,255,.07); border:1px solid rgba(255,255,255,.12); }
.guide-footer .page-view-counter { display:inline-flex; align-items:center; gap:7px; float:left; font-size:13px; color:#d9dce3; }
.guide-footer .page-view-counter svg { width:18px; height:18px; fill:currentColor; }
.guide-footer { padding:20px 30px 26px; border-top:1px solid rgba(255,255,255,.08); color:#9ba3ae; text-align:center; font-size:12px; }
@media (max-width:700px) { body{padding:16px 9px;background-attachment:scroll}.guide-card{border-radius:19px}.guide-head{padding:24px 18px 18px}.guide-content{padding:23px 18px 28px}.guide-actions{padding:0 18px 28px}.guide-images-grid{grid-template-columns:1fr}.guide-size-medium .guide-figure img,.guide-size-small .guide-figure img{max-width:100%} }
'''

    for menu in menus:
        if not isinstance(menu, dict):
            continue
        visible_title = str(menu.get("title", "") or "").strip()
        title = str(menu.get("shareTitle", "") or "").strip() or visible_title
        if not title:
            continue
        slug = tutorial_share_slug(menu)
        filename_slug = slug
        suffix_index = 2
        while filename_slug in used_paths:
            filename_slug = f"{slug}-{suffix_index}"
            suffix_index += 1
        used_paths.add(filename_slug)

        description = automatic_tutorial_description(menu)
        meta_description = trim_share_description(description, 160)
        version = tutorial_share_version(menu)
        canonical_url = SITE_BASE + "t/" + quote(filename_slug, safe="-._~") + ".html"
        share_url = canonical_url + "?v=" + quote(version, safe="-._~")
        target_anchor = quote(slug, safe="-._~")
        target_url = SITE_BASE + "tutoriels.html#" + target_anchor
        lastmod = normalize_lastmod(menu.get("updatedAt", ""), build_date)

        image_data = automatic_tutorial_image_data(menu)
        image_relative = export_data_image(image_data, filename_slug) if image_data else None
        image_url = (SITE_BASE + image_relative + "?v=" + quote(version, safe="-._~")) if image_relative else SITE_BASE + "logo.png"
        content_html = render_static_tutorial_blocks(menu, filename_slug)

        page_title = f"{title} – Guide Forge of Empires | Legodingo13"
        escaped_title = html.escape(title, quote=True)
        escaped_page_title = html.escape(page_title)
        escaped_description = html.escape(meta_description, quote=True)
        escaped_og_description = html.escape(description, quote=True)
        escaped_target = html.escape(target_url, quote=True)
        escaped_canonical = html.escape(canonical_url, quote=True)
        escaped_image = html.escape(image_url, quote=True)
        escaped_lastmod = html.escape(lastmod, quote=True)

        article_schema = {
            "@context": "https://schema.org", "@type": "Article", "headline": title,
            "description": meta_description, "mainEntityOfPage": canonical_url, "url": canonical_url,
            "dateModified": lastmod, "inLanguage": "fr-FR",
            "author": {"@type": "Person", "name": "Legodingo13", "url": SITE_BASE + "profil.html"},
            "isPartOf": {"@type": "WebSite", "name": "Legodingo13", "url": SITE_BASE},
            "image": image_url.split("?", 1)[0],
        }
        breadcrumb_schema = {
            "@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Accueil", "item": SITE_BASE},
                {"@type": "ListItem", "position": 2, "name": "Tutoriels de jeu", "item": SITE_BASE + "tutoriels.html"},
                {"@type": "ListItem", "position": 3, "name": title, "item": canonical_url},
            ],
        }
        json_ld = json.dumps([article_schema, breadcrumb_schema], ensure_ascii=False, separators=(",", ":"))

        guide_views = pageviews_markup(PAGEVIEWS_BASE_PATH + "/t/" + filename_slug + ".html")
        share_page = f'''<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{escaped_page_title}</title>
<meta name="description" content="{escaped_description}">
<meta name="author" content="Legodingo13">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
<link rel="canonical" href="{escaped_canonical}">
<meta property="og:locale" content="fr_FR">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Legodingo13">
<meta property="og:title" content="{escaped_title}">
<meta property="og:description" content="{escaped_og_description}">
<meta property="og:url" content="{escaped_canonical}">
<meta property="og:image" content="{escaped_image}">
<meta property="og:image:alt" content="{escaped_title}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{escaped_title}">
<meta name="twitter:description" content="{escaped_og_description}">
<meta name="twitter:image" content="{escaped_image}">
{GOOGLE_META}
<script type="application/ld+json">{json_ld}</script>
<link rel="icon" type="image/x-icon" href="../favicon.ico?v=4">
<link rel="apple-touch-icon" sizes="180x180" href="../legodingo13_shortcut_180.png?v=2">
<style>{guide_css}</style>
</head>
<body>
<main class="guide-page">
<article class="guide-card">
<header class="guide-head">
<a href="../index.html" aria-label="Accueil Legodingo13"><img class="guide-logo" src="../logo.png" alt="Legodingo13"></a>
<div class="guide-breadcrumbs"><a href="../index.html">Accueil</a> › <a href="../tutoriels.html">Tutoriels de jeu</a> › {escaped_title}</div>
<h1>{escaped_title}</h1>
<p class="guide-description">{escaped_og_description}</p>
<time class="guide-date" datetime="{escaped_lastmod}">Dernière mise à jour : {escaped_lastmod}</time>
</header>
<div class="guide-content">
{content_html}
</div>
<div class="guide-actions">
<a class="guide-button" href="{escaped_target}">Voir ce tutoriel sur la page principale</a>
<a class="guide-button secondary" href="../tutoriels.html">Tous les tutoriels</a>
</div>
<footer class="guide-footer">{guide_views}Guide Forge of Empires publié par Legodingo13.</footer>
</article>
</main>
<script src="/site-internet-legodingo13/pageviews.js?v=5"></script>
</body>
</html>'''
        with open(os.path.join("_site", "t", filename_slug + ".html"), "w", encoding="utf-8") as file:
            file.write(share_page)
        generated.append({"slug": filename_slug, "url": canonical_url, "share_url": share_url, "lastmod": lastmod})
    return generated



if not os.path.isfile("pageviews.js"):
    raise FileNotFoundError("pageviews.js manquant : ajouter le fichier du pack à la racine du dépôt")
if os.path.exists("_site"):
    shutil.rmtree("_site")
os.makedirs("_site", exist_ok=True)

# Application web installable (PWA) : permet d'ajouter Legodingo13
# à l'écran d'accueil / au lanceur avec l'icône choisie.
manifest = {
    "id": "/site-internet-legodingo13/",
    "name": "Legodingo13 - Communauté Forge of Empires",
    "short_name": "Legodingo13",
    "description": "Accès direct au site communautaire Forge of Empires de Legodingo13.",
    "start_url": "/site-internet-legodingo13/",
    "scope": "/site-internet-legodingo13/",
    "display": "standalone",
    "display_override": ["standalone", "minimal-ui"],
    "background_color": "#151922",
    "theme_color": "#151922",
    "icons": [
        {
            "src": "/site-internet-legodingo13/legodingo13_shortcut_192.png",
            "sizes": "192x192",
            "type": "image/png",
            "purpose": "any"
        },
        {
            "src": "/site-internet-legodingo13/legodingo13_shortcut_512.png",
            "sizes": "512x512",
            "type": "image/png",
            "purpose": "any"
        }
    ]
}
with open("_site/manifest.webmanifest", "w", encoding="utf-8") as f:
    json.dump(manifest, f, ensure_ascii=False, indent=2)

service_worker = """const CACHE_NAME = "legodingo13-pwa-v6";
const APP_SHELL = [
    "./",
    "./index.html",
    "./manifest.webmanifest",
    "./legodingo13_shortcut_192.png",
    "./legodingo13_shortcut_512.png"
];

self.addEventListener("install", event => {
    event.waitUntil(
        caches.open(CACHE_NAME)
            .then(cache => cache.addAll(APP_SHELL))
            .catch(() => undefined)
    );
    self.skipWaiting();
});

self.addEventListener("activate", event => {
    event.waitUntil(
        caches.keys()
            .then(keys => Promise.all(
                keys
                    .filter(key => key.startsWith("legodingo13-pwa-") && key !== CACHE_NAME)
                    .map(key => caches.delete(key))
            ))
            .then(() => self.clients.claim())
    );
});

self.addEventListener("fetch", event => {
    if (event.request.method !== "GET") return;

    const requestUrl = new URL(event.request.url);

    // CRITIQUE : ne jamais intercepter ni mettre en cache une API externe.
    // Les appels Page Views restent donc totalement hors du cache PWA.
    if (requestUrl.origin !== self.location.origin) return;
    if (!requestUrl.pathname.startsWith(new URL(self.registration.scope).pathname)) return;
    // Dynamic counter module is never supplied from PWA cache.
    if (requestUrl.pathname.endsWith("/pageviews.js")) return;

    event.respondWith(
        fetch(event.request)
            .then(response => {
                if (response && response.ok) {
                    const copy = response.clone();
                    caches.open(CACHE_NAME)
                        .then(cache => cache.put(event.request, copy))
                        .catch(() => {});
                }
                return response;
            })
            .catch(() => caches.match(event.request))
    );
});
"""
with open("_site/sw.js", "w", encoding="utf-8") as f:
    f.write(service_worker)


# ACCUEIL
home_admin_markup = r"""
<div class="home-settings-wrap">
    <button
        id="homeSettingsButton"
        class="home-settings-button"
        type="button"
        data-foe-arrow
        data-normal="foe_settings_normal.png"
        data-hover="foe_settings_hover.png"
        data-down="foe_settings_press.png"
        aria-label="Paramètres de la page d'accueil"
        title="Paramètres"
    ><img src="foe_settings_normal.png" alt=""></button>

    <div id="homeSettingsPopover" class="home-settings-popover" hidden>
        <button id="homeOpenStatsButton" type="button">Voir les statistiques du site</button>
    </div>
</div>

<div id="homePasswordModal" class="tutorial-modal-overlay" hidden>
    <div class="tutorial-modal" role="dialog" aria-modal="true" aria-labelledby="homePasswordTitle">
        <button
            type="button"
            class="tutorial-modal-close foe-modal-close"
            data-close-home-password
            data-foe-arrow
            data-normal="foe_close_normal.png"
            data-hover="foe_close_hover.png"
            data-down="foe_close_press.png"
            aria-label="Fermer"
            title="Fermer"
        ><img src="foe_close_normal.png" alt=""></button>
        <h3 id="homePasswordTitle">Statistiques du site</h3>
        <label for="homePasswordInput">Mot de passe :</label>
        <input id="homePasswordInput" type="password" autocomplete="current-password">
        <div id="homePasswordError" class="tutorial-modal-error"></div>
        <div class="tutorial-modal-actions">
            <button type="button" data-close-home-password>Annuler</button>
            <button id="homePasswordValidate" class="primary" type="button">Valider</button>
        </div>
    </div>
</div>

<div
    id="homeStatsModal"
    class="tutorial-modal-overlay"
    data-view-site="__PAGEVIEWS_SITE__"
    data-history-backend="__HISTORY_BACKEND__"
    data-install-path="__INSTALL_PATH__"
    data-home-path="__HOME_PATH__"
    data-discord-path="__DISCORD_PATH__"
    data-youtube-path="__YOUTUBE_PATH__"
    data-profile-path="__PROFILE_PATH__"
    data-tutorials-path="__TUTORIALS_PATH__"
    hidden
>
    <div class="tutorial-modal home-stats-modal" role="dialog" aria-modal="true" aria-labelledby="homeStatsTitle">
        <button
            type="button"
            class="tutorial-modal-close foe-modal-close"
            data-close-home-stats
            data-foe-arrow
            data-normal="foe_close_normal.png"
            data-hover="foe_close_hover.png"
            data-down="foe_close_press.png"
            aria-label="Fermer"
            title="Fermer"
        ><img src="foe_close_normal.png" alt=""></button>

        <div class="home-stats-dashboard">
            <div class="home-stats-head">
                <h3 id="homeStatsTitle">Statistiques du site</h3>
                <span class="home-stats-admin-pill">Données administrateur</span>
            </div>

<section aria-label="Historique des visites" class="pv-history" data-design="a">
<div class="pv-top"><div><p class="pv-kicker">Fréquentation · toutes les pages du site</p><h4 class="pv-heading">Évolution des visites du site</h4><p class="pv-sub">Courbe cumulative et visites quotidiennes · survol interactif</p></div>
<div aria-label="Période d’analyse" class="pv-ranges" role="group"><button aria-pressed="false" data-range="7" type="button">7 jours</button><button aria-pressed="true" data-range="30" type="button">30 jours</button><button aria-pressed="false" data-range="365" type="button">1 an</button><button aria-pressed="false" data-range="all" type="button">Depuis le début</button></div></div>
<p class="pv-status" role="status">Chargement de l’historique…</p>
<div class="pv-kpis"><div class="pv-kpi"><span>Visites datées sur la période</span><strong data-pv="period">—</strong><small>Somme des jours disponibles</small></div><div class="pv-kpi"><span>Total cumulé</span><strong data-pv="total">—</strong><small class="pv-total-caption">Toutes les visites enregistrées</small></div><div class="pv-kpi"><span>Meilleur jour</span><strong data-pv="peak">—</strong><small data-pv="peakdate">—</small></div></div>
<div class="pv-legend"><span class="pv-key"><i class="pv-dot line"></i>Cumul daté (axe gauche)</span><span class="pv-key"><i class="pv-dot"></i>Visites par jour (axe droit)</span></div>
<div aria-label="Graphique interactif ; flèches gauche et droite pour changer de jour" class="pv-plot" role="group" tabindex="0"><svg aria-label="Graphique des visites quotidiennes et cumulées" role="img" viewBox="0 0 850 278"></svg><div class="pv-tooltip" hidden=""></div></div>
<div aria-live="polite" class="pv-selected"></div><div class="pv-foot"><span class="pv-dates">—</span><span>UTC · Aujourd’hui en cours <button class="pv-reload" type="button">Actualiser</button></span></div>
<p class="pv-sub" style="font-size:10px;margin-top:8px">Survole le graphique ou touche un jour. Les visites comptent des chargements de pages, pas des visiteurs uniques. Les installations du raccourci et la page 404 sont exclues.</p>
</section>
            <div class="home-install-metric">
                <span class="home-install-metric-label">Installations du raccourci détectées</span>
                <strong class="home-install-metric-value" id="homeInstallCount">—</strong>
                <span class="home-install-metric-detail">Installations confirmées par les navigateurs compatibles depuis l'activation de ce compteur.</span>
            </div>

            <h4 class="home-stats-section-title">Visites de chaque page</h4>
            <div class="home-page-stats-list">
                <div class="home-page-stat"><span class="home-page-stat-name">Accueil</span><strong class="home-page-stat-value" data-home-page-stat="home">—</strong></div>
                <div class="home-page-stat"><span class="home-page-stat-name">Discord</span><strong class="home-page-stat-value" data-home-page-stat="discord">—</strong></div>
                <div class="home-page-stat"><span class="home-page-stat-name">YouTube</span><strong class="home-page-stat-value" data-home-page-stat="youtube">—</strong></div>
                <div class="home-page-stat"><span class="home-page-stat-name">Profil Legodingo13</span><strong class="home-page-stat-value" data-home-page-stat="profile">—</strong></div>
                <div class="home-page-stat"><span class="home-page-stat-name">Tutoriels de jeu</span><strong class="home-page-stat-value" data-home-page-stat="tutorials">—</strong></div>
            </div>
            <div class="home-page-stats-total"><span>Total des visites des 5 pages principales</span><strong id="homePageViewsTotal">—</strong></div>

            <p class="home-stats-note">⚠ Sur iPhone et iPad, l'ajout manuel à l'écran d'accueil n'est pas confirmé de façon fiable par Safari. Le nombre réel d'installations peut donc être supérieur au nombre détecté.</p>
            <p class="home-stats-error" id="homeStatsError"></p>
        </div>
    </div>
</div>

<script src="admin-config.js"></script>
<script>
(function () {
    const settingsButton = document.getElementById("homeSettingsButton");
    const settingsPopover = document.getElementById("homeSettingsPopover");
    const openStatsButton = document.getElementById("homeOpenStatsButton");

    const passwordModal = document.getElementById("homePasswordModal");
    const passwordInput = document.getElementById("homePasswordInput");
    const passwordError = document.getElementById("homePasswordError");
    const passwordValidate = document.getElementById("homePasswordValidate");

    const statsModal = document.getElementById("homeStatsModal");
    const installCount = document.getElementById("homeInstallCount");
    const totalCount = document.getElementById("homePageViewsTotal");
    const statsError = document.getElementById("homeStatsError");

    if (!settingsButton || !settingsPopover || !passwordModal || !statsModal) return;

    // .card utilise backdrop-filter. Comme pour les fenêtres Tutoriels/YouTube,
    // on place les deux modales directement sous <body> : leur position:fixed
    // reste ainsi calculée par rapport au viewport et elles sont toujours centrées.
    [passwordModal, statsModal].forEach(function (modal) {
        if (modal && modal.parentElement !== document.body) {
            document.body.appendChild(modal);
        }
    });

    function lockPageScroll() {
        document.documentElement.style.overflow = "hidden";
    }

    function unlockPageScrollIfNoHomeModal() {
        const passwordOpen = passwordModal && !passwordModal.hidden;
        const statsOpen = statsModal && !statsModal.hidden;
        if (!passwordOpen && !statsOpen) {
            document.documentElement.style.overflow = "";
        }
    }

    function openPasswordModal() {
        settingsPopover.hidden = true;
        passwordError.textContent = "";
        passwordInput.value = "";
        passwordModal.hidden = false;
        lockPageScroll();
        setTimeout(() => passwordInput.focus(), 20);
    }

    function closePasswordModal() {
        passwordModal.hidden = true;
        passwordInput.value = "";
        passwordError.textContent = "";
        unlockPageScrollIfNoHomeModal();
    }

    function closeStatsModal() {
        statsModal.hidden = true;
        statsError.textContent = "";
        unlockPageScrollIfNoHomeModal();
    }

    function base64ToBytes(value) {
        const binary = atob(value);
        return Uint8Array.from(binary, char => char.charCodeAt(0));
    }

    async function decryptAdminToken(password) {
        const config = window.LEGODINGO13_ADMIN_CONFIG;
        if (!config || !config.ciphertext || !config.salt || !config.iv) {
            throw new Error("CONFIG_ABSENTE");
        }

        const encoder = new TextEncoder();
        const material = await crypto.subtle.importKey("raw", encoder.encode(password), "PBKDF2", false, ["deriveKey"]);
        const key = await crypto.subtle.deriveKey(
            {
                name: "PBKDF2",
                salt: base64ToBytes(config.salt),
                iterations: Number(config.iterations || 310000),
                hash: "SHA-256"
            },
            material,
            { name: "AES-GCM", length: 256 },
            false,
            ["decrypt"]
        );

        const clear = await crypto.subtle.decrypt(
            { name: "AES-GCM", iv: base64ToBytes(config.iv) },
            key,
            base64ToBytes(config.ciphertext)
        );
        return new TextDecoder().decode(clear).trim();
    }

    function formatStat(value) {
        const number = Number(value);
        return Number.isFinite(number) ? new Intl.NumberFormat("fr-FR").format(number) : "—";
    }

    async function readCounter(path) {
        if (!window.LegodingoViews) throw new Error("Module compteur indisponible");
        return window.LegodingoViews.read(path);
    }

    async function loadStats() {
        statsError.textContent = "";
        installCount.textContent = "…";
        totalCount.textContent = "…";
        document.querySelectorAll("[data-home-page-stat]").forEach(node => node.textContent = "…");

        const pages = [
            ["home", statsModal.dataset.homePath],
            ["discord", statsModal.dataset.discordPath],
            ["youtube", statsModal.dataset.youtubePath],
            ["profile", statsModal.dataset.profilePath],
            ["tutorials", statsModal.dataset.tutorialsPath]
        ];

        const results = await Promise.allSettled([
            readCounter(statsModal.dataset.installPath),
            ...pages.map(([, path]) => readCounter(path))
        ]);

        if (results[0].status === "fulfilled") {
            installCount.textContent = formatStat(results[0].value.value);
            installCount.title = results[0].value.source;
        } else {
            installCount.textContent = "—";
        }

        let total = 0;
        let successfulPages = 0;
        pages.forEach(([key], index) => {
            const result = results[index + 1];
            const node = document.querySelector(`[data-home-page-stat="${key}"]`);
            if (!node) return;
            if (result.status === "fulfilled") {
                node.textContent = formatStat(result.value.value);
                node.title = result.value.source;
                total += result.value.value;
                successfulPages += 1;
            } else {
                node.textContent = "—";
            }
        });
        totalCount.textContent = successfulPages === pages.length ? formatStat(total) : "—";

        const failed = results.filter(result => result.status === "rejected").length;
        const stale = results.some(result => result.status === "fulfilled" && (result.value.source !== "network" || result.value.error));
        if (failed || stale) {
            statsError.textContent = "Une ou plusieurs statistiques sont indisponibles ou proviennent de la dernière valeur connue.";
        }
    }

    async function validatePassword() {
        const password = passwordInput.value;
        passwordError.textContent = "";
        if (!password) {
            passwordError.textContent = "Entre le mot de passe.";
            return;
        }

        passwordValidate.disabled = true;
        passwordValidate.textContent = "Vérification…";
        try {
            const token = await decryptAdminToken(password);
            if (!(token.startsWith("github_pat_") || token.startsWith("ghp_"))) {
                throw new Error("TOKEN_INVALIDE");
            }

            passwordModal.hidden = true;
            passwordInput.value = "";
            passwordError.textContent = "";
            statsModal.hidden = false;
            lockPageScroll();
            loadStats();
            if (window.LegodingoHistory) window.LegodingoHistory.load();
        } catch (error) {
            if (String(error.message) === "CONFIG_ABSENTE") {
                passwordError.textContent = "La configuration administrateur n'est pas encore installée sur le site.";
            } else {
                passwordError.textContent = "Mot de passe incorrect.";
            }
        } finally {
            passwordValidate.disabled = false;
            passwordValidate.textContent = "Valider";
        }
    }

    settingsButton.addEventListener("click", function () {
        settingsPopover.hidden = !settingsPopover.hidden;
    });
    openStatsButton.addEventListener("click", openPasswordModal);
    passwordValidate.addEventListener("click", validatePassword);
    passwordInput.addEventListener("keydown", function (event) {
        if (event.key === "Enter") validatePassword();
    });

    document.querySelectorAll("[data-close-home-password]").forEach(button => {
        button.addEventListener("click", closePasswordModal);
    });
    document.querySelectorAll("[data-close-home-stats]").forEach(button => {
        button.addEventListener("click", closeStatsModal);
    });

    passwordModal.addEventListener("click", event => {
        if (event.target === passwordModal) closePasswordModal();
    });
    statsModal.addEventListener("click", event => {
        if (event.target === statsModal) closeStatsModal();
    });

    document.addEventListener("click", event => {
        if (!settingsPopover.hidden && !settingsPopover.contains(event.target) && event.target !== settingsButton) {
            settingsPopover.hidden = true;
        }
    });

    document.addEventListener("keydown", event => {
        if (event.key !== "Escape") return;
        if (!statsModal.hidden) closeStatsModal();
        else if (!passwordModal.hidden) closePasswordModal();
    });
})();
</script>
"""
home_admin_markup += r"""
<script>
(() => {
'use strict';
const P = document.querySelector('.pv-history');
if (!P) return;
const design=P.dataset.design;
let data=[], totalAll=null, undated=0, requestId=0;
const modal=document.getElementById('homeStatsModal');
const status=P.querySelector('.pv-status');
const reload=P.querySelector('.pv-reload');
const labels={'all':'Tout le site','home':'Accueil','discord':'Discord','youtube':'YouTube','profile':'Profil Legodingo13','tutorials':'Tutoriels de jeu','detail':'Tutoriels individuels'};
const nf=new Intl.NumberFormat('fr-FR');
const n=v=>nf.format(v);
const day=(s,full=false)=>new Intl.DateTimeFormat('fr-FR',{day:'numeric',month:full?'long':'short',...(full?{year:'numeric'}:{}),timeZone:'UTC'}).format(new Date(s+'T12:00:00Z'));
let range=30,scope='all',rows=[],selected=0,active=false,geom=null,lastX=null;
const plot=P.querySelector('.pv-plot'),tip=P.querySelector('.pv-tooltip'),svg=P.querySelector('svg');
const select=P.querySelector('.pv-scope');
const ns='http://www.w3.org/2000/svg';
function el(tag,attrs={},text=''){const e=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);if(text)e.textContent=text;return e;}
function add(tag,attrs,text){let e=el(tag,attrs,text);svg.appendChild(e);return e;}
function nice(v){if(v<=0)return 1;const pow=10**Math.floor(Math.log10(v));for(const m of [1,2,2.5,5,10])if(m*pow>=v)return m*pow;return 10*pow;}
function values(){let cum=0;return data.map(d=>{let v=scope==='all'?Object.values(d.pages).reduce((a,b)=>a+b,0):d.pages[scope];cum+=v;return {date:d.date,daily:v,cum};});}
function render(){
 const full=values();rows=full.slice(range==='all'?0:-range);selected=rows.length-1;geom=null;tip.hidden=true;
 if(!rows.length){svg.replaceChildren();P.querySelector('.pv-selected').textContent='Aucune donnée disponible.';P.querySelector('.pv-dates').textContent='—';P.querySelectorAll('[data-pv]').forEach(x=>x.textContent='—');return;}
 const partial=range!=='all' && rows.length<range;
 status.textContent=(partial?'Période disponible : '+rows.length+(rows.length===1?' jour sur ':' jours sur ')+range+'. ':'')+(undated>0?n(undated)+' visites anciennes sans date précise : incluses dans le total, mais pas dans la courbe ni les bâtons. ':'')+'Le premier jour disponible peut être incomplet.';
 P.querySelector('.pv-kicker').textContent='Fréquentation · '+(scope==='all'?'toutes les pages du site':labels[scope]);
 const total=rows.reduce((s,d)=>s+d.daily,0);const last=rows.at(-1);const peak=rows.reduce((a,b)=>b.daily>a.daily?b:a,rows[0]);
 P.querySelector('[data-pv="period"]').textContent=n(total);P.querySelector('[data-pv="total"]').textContent=n(totalAll);P.querySelector('[data-pv="peak"]').textContent=n(peak.daily);P.querySelector('[data-pv="peakdate"]').textContent=day(peak.date,true);
 P.querySelector('.pv-dates').textContent=day(rows[0].date,true)+' – '+day(last.date,true)+' · '+n(rows.length)+(rows.length===1?' jour':' jours');
 P.querySelector('.pv-total-caption').textContent='Toutes les visites enregistrées';
 draw();
}
function draw(){
 if(!rows.length)return;
 const w=Math.max(280,Math.round(plot.clientWidth||850));const mobile=w<480;const h=design==='c'?(mobile?285:326):(mobile?255:278);const l=mobile?35:48,r=design==='c'?13:(mobile?29:42),right=w-r,top=design==='c'?24:16,bottom=h-30,pw=right-l;
 const bmax=nice(rows.reduce((m,d)=>Math.max(m,d.daily),0)*1.12);const cmax=nice(rows.at(-1).cum*1.02);
 // Focus the cumulative axis on the selected time window, keeping the exact values in the tooltip.
 let cmin=0;const cstart=rows[0].cum,cend=rows.at(-1).cum;
 if(range!== 'all' && cstart>0 && cend-cstart<cend*.35){const step=nice(Math.max((cend-cstart)/3,1));cmin=Math.max(0,Math.floor((cstart-step*.25)/step)*step);}
 let ctop=cmin?cmin+nice(Math.max(cend-cmin,1)*1.05):cmax;
 const mid=design==='c'?Math.round(h*.46):bottom;const btop=design==='c'?mid+39:top;
 const X=i=>l+(i+.5)*pw/rows.length;const YC=v=>mid-(v-cmin)/(ctop-cmin)*(mid-top);const YB=v=>bottom-v/bmax*(bottom-btop);
 svg.setAttribute('viewBox',`0 0 ${w} ${h}`);svg.setAttribute('height',h);svg.replaceChildren();
 const defs=add('defs');const grad=el('linearGradient',{id:'pvFill',x1:'0',y1:'0',x2:'0',y2:'1'});grad.append(el('stop',{offset:'0%', 'stop-color':'var(--line)','stop-opacity':design==='b'?'.25':'.23'}),el('stop',{offset:'100%','stop-color':'var(--line)','stop-opacity':'.025'}));defs.append(grad);
 // Separate vertical scales for cumulative and daily views; C uses two stacked plots.
 for(let k=0;k<=4;k++){
   const yy=top+(mid-top)*k/4;const cv=Math.round(ctop-(ctop-cmin)*k/4);add('line',{x1:l,x2:right,y1:yy,y2:yy,class:'pv-grid'});add('text',{x:l-6,y:yy+4,'text-anchor':'end'},n(cv));
   if(design!=='c')add('text',{x:right+6,y:yy+4,'text-anchor':'start'},n(Math.round(bmax*(4-k)/4)));
 }
 if(design==='c'){
   for(let k=0;k<=2;k++){const yy=btop+(bottom-btop)*k/2;add('line',{x1:l,x2:right,y1:yy,y2:yy,class:'pv-grid'});add('text',{x:l-6,y:yy+4,'text-anchor':'end'},n(Math.round(bmax*(2-k)/2)));}
   add('text',{x:l,y:11,style:'fill:var(--line);font-weight:700'},'Cumul des visites');
   add('text',{x:l,y:btop-12,style:'fill:var(--bars);font-weight:700'},'Visites par jour');
 }
 const line=rows.map((d,i)=>`${i?'L':'M'}${X(i).toFixed(2)},${YC(d.cum).toFixed(2)}`).join(' ');
 add('path',{d:`${line} L${X(rows.length-1)},${mid} L${X(0)},${mid} Z`,fill:'url(#pvFill)'});
 const bw=Math.min(35,Math.max(.7,pw/rows.length*.68));
 const barGroup=add('g',{class:'pv-bars'});
 rows.forEach((d,i)=>{if(d.daily)barGroup.appendChild(el('rect',{x:X(i)-bw/2,y:YB(d.daily),width:bw,height:bottom-YB(d.daily),rx:Math.min(3,bw/3)}));});
 add('path',{d:line,class:'pv-cum'});if(rows.length===1)add('circle',{cx:X(0),cy:YC(rows[0].cum),r:3.5,fill:'var(--line)'});
 const count=rows.length<=7?Math.min(rows.length,mobile?4:7):(mobile?4:7);let seen=new Set();for(let j=0;j<count;j++){let i=count===1?0:Math.round(j*(rows.length-1)/(count-1));if(seen.has(i))continue;seen.add(i);let x=X(i);let anchor='middle';if(j===0){x=l;anchor='start';}if(j===count-1){x=right;anchor='end';}add('text',{x,y:h-8,'text-anchor':anchor},day(rows[i].date));}
 const guide=add('line',{class:'pv-guide',x1:0,x2:0,y1:top,y2:bottom,visibility:'hidden'});
 const marker=add('circle',{class:'pv-marker',r:4,cx:0,cy:0,visibility:'hidden'});
 const highlight=add('rect',{fill:'var(--bars)',opacity:'.20',width:Math.max(3,pw/rows.length),height:bottom-btop,y:btop,x:0,visibility:'hidden'});
 geom={w,h,l,right,top,bottom,pw,X,YC,guide,marker,highlight};
 show(selected,active);
}
function show(i,popup=true){if(!geom||!rows.length)return;selected=Math.max(0,Math.min(rows.length-1,i));const d=rows[selected];const {w, X, YC, guide, marker, highlight}=geom;const x=X(selected);guide.setAttribute('x1',x);guide.setAttribute('x2',x);marker.setAttribute('cx',x);marker.setAttribute('cy',YC(d.cum));highlight.setAttribute('x',x-Number(highlight.getAttribute('width'))/2);for(const o of [guide,marker,highlight])o.setAttribute('visibility',popup?'visible':'hidden');
 P.querySelector('.pv-selected').innerHTML=`<strong>${day(d.date,true)}</strong><span>Visites du jour : <strong>${n(d.daily)}</strong> &nbsp;·&nbsp; Cumul : <strong>${n(d.cum)}</strong></span>`;
 tip.innerHTML=`<b>${day(d.date,true)}</b><div><span>Visites du jour</span><strong>${n(d.daily)}</strong></div><div><span>Cumul</span><strong>${n(d.cum)}</strong></div>`;tip.hidden=!popup;
 if(popup){let px=x*plot.clientWidth/w;let tw=tip.offsetWidth;let tx=px+11;if(tx+tw>plot.clientWidth)tx=px-tw-11;tip.style.left=Math.max(0,Math.min(tx,plot.clientWidth-tw))+'px';tip.style.top='12px';}
}
function pointer(e){if(!geom||!rows.length)return;const rect=svg.getBoundingClientRect();const x=(e.clientX-rect.left)*geom.w/rect.width;active=true;show(Math.floor((x-geom.l)/geom.pw*rows.length));}
plot.addEventListener('pointermove',pointer);plot.addEventListener('pointerdown',pointer);plot.addEventListener('pointerleave',()=>{active=false;show(selected,false);});plot.addEventListener('keydown',e=>{if(['ArrowLeft','ArrowRight','Home','End'].includes(e.key)){e.preventDefault();active=true;show(e.key==='Home'?0:e.key==='End'?rows.length-1:selected+(e.key==='ArrowRight'?1:-1));}});plot.addEventListener('blur',()=>{active=false;show(selected,false);});
P.querySelectorAll('[data-range]').forEach(btn=>btn.addEventListener('click',()=>{range=btn.dataset.range==='all'?'all':Number(btn.dataset.range);P.querySelectorAll('[data-range]').forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));active=false;render();}));
if(select)select.addEventListener('change',()=>{scope=select.value;active=false;render();});
new ResizeObserver(()=>{if(plot.clientWidth>0 && rows.length)draw();}).observe(plot);
function clearChart(){data=[];rows=[];geom=null;tip.hidden=true;svg.replaceChildren();P.querySelectorAll('[data-pv]').forEach(e=>e.textContent='—');P.querySelector('.pv-selected').textContent='';P.querySelector('.pv-dates').textContent='—';}
const validCount=v=>Number.isSafeInteger(v)&&v>=0;
const validDate=s=>typeof s==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(s)&&Number.isFinite(Date.parse(s+'T00:00:00Z'))&&new Date(s+'T00:00:00Z').toISOString().slice(0,10)===s;
async function load(){
 const id=++requestId;clearChart();status.textContent='Chargement de l’historique…';reload.disabled=true;
 try {
  const backend=modal.dataset.historyBackend;if(!backend)throw new Error('Cloudflare non configuré');
  const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),12000);
  let response;try {response=await fetch(backend+'/daily',{cache:'no-store',signal:controller.signal,headers:{Accept:'application/json'}});if(!response.ok)throw new Error('HTTP '+response.status);var result=await response.json();}finally{clearTimeout(timer);}
  if(id!==requestId)return;
  if(!result||result.version!==1||!Array.isArray(result.days)||!validCount(result.total)||!validDate(result.today)||!validDate(result.start)||result.start>result.today)throw new Error('Réponse historique invalide');
  const map=new Map();let recorded=0;
  for(const d of result.days){if(!validDate(d.day)||!validCount(d.visits)||d.day<result.start||d.day>result.today||map.has(d.day))throw new Error('Jour invalide');map.set(d.day,d.visits);recorded+=d.visits;}
  if(!validCount(recorded)||recorded>result.total)throw new Error('Totaux incohérents');
  const start=Date.parse(result.start+'T00:00:00Z'),end=Date.parse(result.today+'T00:00:00Z');
  if(end-start>100*366*86400000)throw new Error('Période invalide');
  for(let t=start;t<=end;t+=86400000){const date=new Date(t).toISOString().slice(0,10);data.push({date,pages:{all:map.get(date)||0}});}
  totalAll=result.total;undated=totalAll-recorded;active=false;render();
 }catch(error){if(id===requestId){clearChart();status.textContent='Historique indisponible : '+(error.name==='AbortError'?'délai dépassé':error.message)+'. Les compteurs habituels restent indépendants. Clique sur Actualiser pour réessayer.';}}
 finally{if(id===requestId)reload.disabled=false;}
}
reload.addEventListener('click',load);
window.LegodingoHistory={load};
})();

</script>
"""
home_admin_markup = (home_admin_markup
    .replace("__PAGEVIEWS_SITE__", PAGEVIEWS_SITE)
    .replace("__HISTORY_BACKEND__", html.escape(PAGEVIEWS_BACKEND, quote=True))
    .replace("__INSTALL_PATH__", PAGEVIEWS_INSTALL_PATH)
    .replace("__HOME_PATH__", PAGEVIEWS_BASE_PATH + "/")
    .replace("__DISCORD_PATH__", PAGEVIEWS_BASE_PATH + "/discord.html")
    .replace("__YOUTUBE_PATH__", PAGEVIEWS_BASE_PATH + "/youtube.html")
    .replace("__PROFILE_PATH__", PAGEVIEWS_BASE_PATH + "/profil.html")
    .replace("__TUTORIALS_PATH__", PAGEVIEWS_BASE_PATH + "/tutoriels.html")
)

HOME_ACCORDION_SCRIPT = r"""
<script>
(function () {
    const root = document.getElementById("homeMenuAccordion");
    if (!root) return;

    const sections = Array.from(root.querySelectorAll("[data-home-menu]"));
    if (!sections.length) return;

    const backgrounds = [
        "home_menu_bg_01.png",
        "home_menu_bg_02.png",
        "home_menu_bg_03.png",
        "home_menu_bg_04.png",
        "home_menu_bg_05.png",
        "home_menu_bg_06.png",
        "home_menu_bg_07.png",
        "home_menu_bg_08.png"
    ];
    const backgroundMeta = backgrounds.map(() => ({ width: 1235, height: 636 }));

    // Préchargement pour que les transitions restent fluides.
    backgrounds.forEach(src => {
        const image = new Image();
        image.src = src;
    });

    let currentIndex = 0;
    let layerAVisible = true;
    let transitionTimer = null;

    function computeCoverCrop(imageWidth, imageHeight, boxWidth, boxHeight) {
        const scale = Math.max(boxWidth / imageWidth, boxHeight / imageHeight);
        const scaledWidth = imageWidth * scale;
        const scaledHeight = imageHeight * scale;
        return {
            scaledWidth,
            scaledHeight,
            offsetX: (boxWidth - scaledWidth) / 2,
            offsetY: (boxHeight - scaledHeight) / 2
        };
    }

    // Important : on calcule d'abord le recadrage du FOND ENTIER sur la zone
    // constituée des quatre bandeaux fermés, puis on en affiche une tranche par menu.
    function getSliceLayout(backgroundIndex) {
        const headers = sections.map(section => section.querySelector(".home-menu-trigger"));
        const boxWidth = root.getBoundingClientRect().width;
        const boxHeight = headers.reduce((total, header) => total + header.getBoundingClientRect().height, 0);
        const meta = backgroundMeta[backgroundIndex];
        const crop = computeCoverCrop(meta.width, meta.height, boxWidth, boxHeight);
        let yCursor = 0;

        return headers.map(header => {
            const headerHeight = header.getBoundingClientRect().height;
            const layout = {
                size: `${crop.scaledWidth}px ${crop.scaledHeight}px`,
                position: `${crop.offsetX}px ${crop.offsetY - yCursor}px`
            };
            yCursor += headerHeight;
            return layout;
        });
    }

    function applyBackground(layerClass, backgroundIndex) {
        const layout = getSliceLayout(backgroundIndex);
        sections.forEach((section, index) => {
            const layer = section.querySelector(`.${layerClass}`);
            layer.style.backgroundImage = `url("${backgrounds[backgroundIndex]}")`;
            layer.style.backgroundSize = layout[index].size;
            layer.style.backgroundPosition = layout[index].position;
        });
    }

    function showBackground(index) {
        const normalizedIndex = (index + backgrounds.length) % backgrounds.length;
        const incomingClass = layerAVisible ? "home-menu-bg-b" : "home-menu-bg-a";
        const outgoingClass = layerAVisible ? "home-menu-bg-a" : "home-menu-bg-b";

        applyBackground(incomingClass, normalizedIndex);
        requestAnimationFrame(() => {
            sections.forEach(section => {
                section.querySelector(`.${incomingClass}`).style.opacity = "1";
                section.querySelector(`.${outgoingClass}`).style.opacity = "0";
            });
        });

        layerAVisible = !layerAVisible;
        currentIndex = normalizedIndex;
    }

    function scheduleBackgroundChange() {
        clearInterval(transitionTimer);
        transitionTimer = setInterval(() => showBackground(currentIndex + 1), 6500);
    }

    applyBackground("home-menu-bg-a", 0);
    applyBackground("home-menu-bg-b", 1 % backgrounds.length);
    scheduleBackgroundChange();

    sections.forEach(section => {
        const trigger = section.querySelector(".home-menu-trigger");
        const panel = section.querySelector(".home-menu-panel");

        trigger.addEventListener("click", () => {
            const shouldOpen = !section.classList.contains("is-open");

            sections.forEach(otherSection => {
                otherSection.classList.remove("is-open");
                otherSection.querySelector(".home-menu-trigger").setAttribute("aria-expanded", "false");
                otherSection.querySelector(".home-menu-panel").hidden = true;
            });

            if (shouldOpen) {
                section.classList.add("is-open");
                trigger.setAttribute("aria-expanded", "true");
                panel.hidden = false;
            }
        });
    });

    let resizeTimer = null;
    window.addEventListener("resize", () => {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(() => {
            const visibleClass = layerAVisible ? "home-menu-bg-a" : "home-menu-bg-b";
            const hiddenClass = layerAVisible ? "home-menu-bg-b" : "home-menu-bg-a";
            applyBackground(visibleClass, currentIndex);
            applyBackground(hiddenClass, (currentIndex + 1) % backgrounds.length);
        }, 80);
    });
})();
</script>
"""

home_body = f"""
<h1>Legodingo13</h1>
<p class="lead">
Bienvenue sur le site de la communauté Legodingo13 autour de Forge of Empires.
Retrouve ici mes liens officiels, puis une sélection de sites, extensions et chaînes YouTube tierces utiles à la communauté Forge of Empires.
</p>

<div class="install-shortcut-strip" id="installShortcutStrip" data-install-view-site="{PAGEVIEWS_SITE}" data-install-view-path="{PAGEVIEWS_INSTALL_PATH}">
    <img src="legodingo13_shortcut_512.png" class="shortcut-icon" alt="Icône d'accès direct Legodingo13">
    <div class="install-shortcut-copy">
        <span class="install-shortcut-title">Garde la communauté FOE à portée de clic</span>
        <span class="install-shortcut-subtitle">Ajoute un raccourci sur ton ordinateur ou ton téléphone pour revenir sur le site internet rapidement.</span>
    </div>
    <button type="button" class="primary-button gold-button shortcut-install-button" id="installShortcutButton">Installer</button>
</div>

<div class="shortcut-install-modal" id="shortcutInstallModal" hidden>
    <div class="shortcut-install-dialog" role="dialog" aria-modal="true" aria-labelledby="shortcutInstallTitle">
        <button
            type="button"
            class="shortcut-modal-close"
            id="shortcutInstallClose"
            data-foe-arrow
            data-normal="foe_close_normal.png"
            data-hover="foe_close_hover.png"
            data-down="foe_close_press.png"
            aria-label="Fermer"
            title="Fermer"
        ><img src="foe_close_normal.png" alt=""></button>
        <div class="shortcut-install-dialog-head">
            <img src="legodingo13_shortcut_512.png" alt="Icône Legodingo13">
            <div>
                <h2 id="shortcutInstallTitle">Accès direct à Legodingo13</h2>
                <p id="shortcutInstallStatus">Choisis la méthode correspondant à ton appareil.</p>
            </div>
        </div>
        <div class="shortcut-platforms">
            <div class="shortcut-platform">
                <strong>💻 Ordinateur</strong>
                <p>Avec Chrome ou Edge, clique sur « Installer ». Si aucune fenêtre ne s'ouvre, utilise le menu du navigateur puis « Installer Legodingo13 ».</p>
            </div>
            <div class="shortcut-platform">
                <strong>🤖 Android</strong>
                <p>Utilise « Installer » ou, dans le menu du navigateur, « Ajouter à l'écran d'accueil ».</p>
            </div>
            <div class="shortcut-platform">
                <strong>📱 iPhone / iPad</strong>
                <p>Dans Safari : touche Partager puis « Ajouter à l'écran d'accueil ». Apple impose cette étape manuelle.</p>
            </div>
        </div>
    </div>
</div>

<div id="bananaSitesModal" class="tutorial-modal-overlay" hidden>
    <div class="tutorial-modal banana-sites-modal" role="dialog" aria-modal="true" aria-labelledby="bananaSitesTitle">
        <button
            type="button"
            class="tutorial-modal-close foe-modal-close"
            data-close-banana-sites
            data-foe-arrow
            data-normal="foe_close_normal.png"
            data-hover="foe_close_hover.png"
            data-down="foe_close_press.png"
            aria-label="Fermer"
            title="Fermer"
        ><img src="foe_close_normal.png" alt=""></button>
        <div class="banana-sites-premium-head">
            <img src="banana_db.png" alt="Born To Be A Banana">
            <div>
                <h3 id="bananaSitesTitle">Born To Be A Banana</h3>
                <p class="banana-sites-modal-intro">Choisis l’outil qui correspond à ce que tu veux faire.</p>
            </div>
        </div>
        <div class="banana-sites-actions">
            <a class="banana-site-choice" href="{BANANA_FOE_URL}" target="_blank" rel="noopener noreferrer">
                <div class="banana-site-choice-topline">
                    <span class="banana-site-badge">OUTIL FOE</span>
                    <span class="banana-site-iconbox"><img src="foe_for_bananas_logo.png" alt="Logo FOE for Bananas"></span>
                </div>
                <h4>FOE for Bananas</h4>
                <p>Accéder au nouveau portail Born To Be A Banana et à ses outils Forge of Empires.</p>
                <span class="banana-site-cta">Ouvrir le site →</span>
            </a>
            <a class="banana-site-choice" href="{BANANA_DB_URL}" target="_blank" rel="noopener noreferrer">
                <div class="banana-site-choice-topline">
                    <span class="banana-site-badge">BASE DE DONNÉES</span>
                    <span class="banana-site-iconbox banana-emoji" aria-hidden="true">🍌</span>
                </div>
                <h4>FOE Building Database</h4>
                <p>Consulter la base de données consacrée aux bâtiments de Forge of Empires.</p>
                <span class="banana-site-cta">Ouvrir la base →</span>
            </a>
        </div>
    </div>
</div>

<script>
document.addEventListener("DOMContentLoaded", function () {{
    const trigger = document.getElementById("bananaSitesTrigger");
    const modal = document.getElementById("bananaSitesModal");
    if (!trigger || !modal) return;

    // .card utilise backdrop-filter : on place la fenêtre directement sous <body>
    // afin que son position:fixed reste toujours centré sur l'écran visible.
    if (modal.parentElement !== document.body) {{
        document.body.appendChild(modal);
    }}

    function openBananaSites() {{
        modal.hidden = false;
        document.documentElement.style.overflow = "hidden";
        const firstLink = modal.querySelector(".banana-site-choice");
        if (firstLink) setTimeout(() => firstLink.focus(), 20);
    }}

    function closeBananaSites() {{
        modal.hidden = true;
        document.documentElement.style.overflow = "";
        trigger.focus();
    }}

    trigger.addEventListener("click", openBananaSites);
    modal.querySelectorAll("[data-close-banana-sites]").forEach(button => {{
        button.addEventListener("click", closeBananaSites);
    }});
    modal.addEventListener("click", event => {{
        if (event.target === modal) closeBananaSites();
    }});
    document.addEventListener("keydown", event => {{
        if (event.key === "Escape" && !modal.hidden) closeBananaSites();
    }});
}});
</script>

<div class="stats">
    <div class="stat final-motif" data-framing="34" data-motif="ages" data-orientation="left" style="--intensity:0.2;"><span class="number">{member_count}</span><span class="label">membres sur le serveur Discord</span></div>
    <div class="stat final-motif" data-framing="34" data-motif="ages" data-orientation="right" style="--intensity:0.2;"><span class="number">{youtube_subscribers}</span><span class="label">abonnés sur YouTube</span></div>
</div>

<div class="home-menu-accordion" id="homeMenuAccordion">

<section class="home-menu-section" data-home-menu>
    <button class="home-menu-trigger" type="button" aria-expanded="false">
        <span class="home-menu-bg home-menu-bg-a"></span>
        <span class="home-menu-bg home-menu-bg-b"></span>
        <span class="home-menu-shade"></span>
        <span class="home-menu-title">Liens Legodingo13</span>
    </button>
    <div class="home-menu-panel" hidden>
        <p class="home-menu-description">Mes pages, mon serveur et les accès directement liés à la communauté Legodingo13.</p>
        <div class="grid">
            <a class="tile" href="discord.html"><img src="logo.png" loading="lazy" decoding="async" class="tile-logo server-logo-small" alt="Discord Legodingo13"><div class="tile-title">Discord</div><div class="tile-detail">Le plus gros serveur communautaire francophone autour de Forge of Empires.</div></a>
            <a class="tile" href="youtube.html"><img src="Youtube.png" loading="lazy" decoding="async" class="tile-logo youtube-logo" alt="YouTube"><div class="tile-title">YouTube</div><div class="tile-detail">Retrouver la chaîne YouTube de Legodingo13.</div></a>
            <a class="tile" href="{INSTAGRAM_URL}" target="_blank" rel="noopener noreferrer" aria-label="Instagram Legodingo13">
                <svg class="tile-logo instagram-logo" viewBox="0 0 64 64" role="img" aria-label="Instagram" xmlns="http://www.w3.org/2000/svg">
                    <defs>
                        <linearGradient id="instagramGradient" x1="8" y1="58" x2="56" y2="6" gradientUnits="userSpaceOnUse">
                            <stop offset="0" stop-color="#ffdc80"/>
                            <stop offset="0.28" stop-color="#fcaf45"/>
                            <stop offset="0.5" stop-color="#f77737"/>
                            <stop offset="0.7" stop-color="#e1306c"/>
                            <stop offset="0.86" stop-color="#c13584"/>
                            <stop offset="1" stop-color="#833ab4"/>
                        </linearGradient>
                    </defs>
                    <rect x="4" y="4" width="56" height="56" rx="15" fill="url(#instagramGradient)"/>
                    <rect x="16" y="16" width="32" height="32" rx="10" fill="none" stroke="#fff" stroke-width="4"/>
                    <circle cx="32" cy="32" r="8" fill="none" stroke="#fff" stroke-width="4"/>
                    <circle cx="43.5" cy="20.5" r="2.7" fill="#fff"/>
                </svg>
                <div class="tile-title">Instagram</div>
                <div class="tile-detail">Retrouver le compte Instagram de Legodingo13.</div>
            </a>
            <a class="tile" href="{FOE_URL}" target="_blank" rel="noopener noreferrer"><img src="foe_logo.png" loading="lazy" decoding="async" class="tile-logo foe-logo" alt="Forge of Empires"><div class="tile-title">Forge of Empires</div><div class="tile-detail">Accéder au site officiel francophone du jeu.</div></a>
            <a class="tile" href="profil.html"><img src="profil_tableau.png" loading="lazy" decoding="async" class="tile-logo profile-tableau-logo" alt="Profil Legodingo13 - Tableau Excel des mondes FOE"><div class="tile-title">Profil Legodingo13</div><div class="tile-detail">Tableau Excel des mondes FOE</div></a>
            <a class="tile" href="tutoriels.html"><img src="tutoriels_logo.png" loading="lazy" decoding="async" class="tile-logo tutorials-logo" alt="Tutoriels de jeu Legodingo13"><div class="tile-title">Tutoriels de jeu</div><div class="tile-detail">Consulter les tutoriels et guides de jeu.</div></a>
            <a class="tile" href="{GUNS_URL}" target="_blank" rel="noopener noreferrer"><img src="guns.png" loading="lazy" decoding="async" class="tile-logo guns-logo" alt="guns.lol Legodingo13"><div class="tile-title">Guns</div><div class="tile-detail">Accéder à la page guns.lol de Legodingo13.</div></a>
        </div>
    </div>
</section>

<section class="home-menu-section" data-home-menu>
    <button class="home-menu-trigger" type="button" aria-expanded="false">
        <span class="home-menu-bg home-menu-bg-a"></span>
        <span class="home-menu-bg home-menu-bg-b"></span>
        <span class="home-menu-shade"></span>
        <span class="home-menu-title">Sites tiers</span>
    </button>
    <div class="home-menu-panel" hidden>
        <p class="home-menu-description">Outils, bases de données et ressources externes consacrés à Forge of Empires.</p>
        <div class="grid">
            <a class="tile" href="{FOE_WIKI_URL}" target="_blank" rel="noopener noreferrer">
                <img src="foe_logo.png" loading="lazy" decoding="async" class="tile-logo foe-logo" alt="Wiki Forge of Empires">
                <div class="tile-title">Wiki Forge of Empires</div>
                <div class="tile-detail">Wiki francophone consacré à Forge of Empires.</div>
                <div class="external-badge">SITE TIERS</div>
            </a>
            <a class="tile" href="{FOE_OFFICIAL_DISCORD_URL}" target="_blank" rel="noopener noreferrer" aria-label="Discord officiel de Forge of Empires">
                <svg class="tile-logo discord-official-logo" viewBox="0 0 64 64" role="img" aria-label="Discord" xmlns="http://www.w3.org/2000/svg">
                    <rect x="4" y="4" width="56" height="56" rx="15" fill="#5865F2"/>
                    <path fill="#fff" d="M46.8 18.9a36.2 36.2 0 0 0-9-2.8l-1.1 2.2a33.3 33.3 0 0 0-9.4 0l-1.1-2.2a36.8 36.8 0 0 0-9 2.8C11.5 27.3 10 35.4 10.8 43.4a36 36 0 0 0 11.1 5.5l2.7-3.7a23.7 23.7 0 0 1-4.2-2c.4-.3.7-.6 1.1-.9a25.8 25.8 0 0 0 21 0c.4.3.7.6 1.1.9a27 27 0 0 1-4.2 2l2.7 3.7a36.2 36.2 0 0 0 11.1-5.5c1-9.3-1.7-17.3-6.4-24.5ZM25.2 39.1c-2.2 0-4-2-4-4.5s1.8-4.5 4-4.5 4 2 4 4.5-1.8 4.5-4 4.5Zm13.6 0c-2.2 0-4-2-4-4.5s1.8-4.5 4-4.5 4 2 4 4.5-1.8 4.5-4 4.5Z"/>
                </svg>
                <div class="tile-title">Discord officiel FOE</div>
                <div class="tile-detail">Rejoindre le serveur Discord officiel de Forge of Empires.</div>
                <div class="external-badge">SITE TIERS</div>
            </a>
            <a class="tile" href="{FORGEDB_URL}" target="_blank" rel="noopener noreferrer">
                <img src="forgedb.png" loading="lazy" decoding="async" class="tile-logo third-party-logo" alt="ForgeDB">
                <div class="tile-title">ForgeDB</div>
                <div class="tile-detail">Base de données et statistiques autour de Forge of Empires.</div>
                <div class="external-badge">SITE TIERS</div>
            </a>
            <a class="tile" href="{FOE_SCOREDB_URL}" target="_blank" rel="noopener noreferrer">
                <img src="foe_scoredb.png" loading="lazy" decoding="async" class="tile-logo third-party-logo small" alt="FOE ScoreDB">
                <div class="tile-title">FOE ScoreDB</div>
                <div class="tile-detail">Base de données et classements Forge of Empires.</div>
                <div class="external-badge">SITE TIERS</div>
            </a>
            <a class="tile" href="{FOE_DATA_URL}" target="_blank" rel="noopener noreferrer">
                <img src="foe_data.png" loading="lazy" decoding="async" class="tile-logo third-party-logo" alt="FOE Data">
                <div class="tile-title">FOE Data</div>
                <div class="tile-detail">Base de données consacrée à Forge of Empires.</div>
                <div class="external-badge">SITE TIERS</div>
            </a>
            <button class="tile banana-sites-trigger" id="bananaSitesTrigger" type="button" aria-haspopup="dialog" aria-controls="bananaSitesModal">
                <img src="banana_db.png" loading="lazy" decoding="async" class="tile-logo third-party-logo" alt="Born To Be A Banana">
                <div class="tile-title">Born To Be A Banana</div>
                <div class="tile-detail">Accéder aux outils Born To Be A Banana pour Forge of Empires.</div>
                <div class="external-badge">SITES TIERS</div>
            </button>
            <a class="tile" href="{FOE_TOOLS_URL}" target="_blank" rel="noopener noreferrer">
                <img src="foe_tools.png" loading="lazy" decoding="async" class="tile-logo third-party-logo" alt="FOE Tools">
                <div class="tile-title">FOE Tools</div>
                <div class="tile-detail">Assistant pour calculer les places et investissements des Grands Monuments.</div>
                <div class="external-badge">SITE TIERS</div>
            </a>
            <a class="tile" href="{UNOFFICIAL_WIKI_URL}" target="_blank" rel="noopener noreferrer">
                <img src="foe_unofficial_wiki.png" loading="lazy" decoding="async" class="tile-logo third-party-logo wide" alt="Forge of Empires Unofficial Wiki">
                <div class="tile-title">Wiki Unofficial</div>
                <div class="tile-detail">Accéder au wiki communautaire non officiel de Forge of Empires.</div>
                <div class="external-badge">SITE TIERS</div>
            </a>
            <a class="tile" href="{SATURNE_URL}" target="_blank" rel="noopener noreferrer">
                <img src="foe_saturne.png" loading="lazy" decoding="async" class="tile-logo third-party-logo wide" alt="Logo Saturne of Empires">
                <div class="tile-title">Saturne</div>
                <div class="tile-detail">Site internet français consacré à Forge of Empires.</div>
                <div class="external-badge">SITE TIERS</div>
            </a>
        </div>
    </div>
</section>

<section class="home-menu-section" data-home-menu>
    <button class="home-menu-trigger" type="button" aria-expanded="false">
        <span class="home-menu-bg home-menu-bg-a"></span>
        <span class="home-menu-bg home-menu-bg-b"></span>
        <span class="home-menu-shade"></span>
        <span class="home-menu-title">Extensions du jeu</span>
    </button>
    <div class="home-menu-panel" hidden>
        <p class="home-menu-description">Extensions tierces utiles pour accompagner Forge of Empires dans le navigateur.</p>
        <div class="grid two">
            <a class="tile" href="{FOE_HAMMER_URL}" target="_blank" rel="noopener noreferrer">
                <img src="foe_hammer.png" loading="lazy" decoding="async" class="tile-logo third-party-logo" alt="FOE Hammer">
                <div class="tile-title">FOE Hammer</div>
                <div class="tile-detail">Extension Chrome pour Forge of Empires.</div>
                <div class="external-badge">EXTENSION TIERCE</div>
            </a>
            <a class="tile" href="{FOE_HELPER_URL}" target="_blank" rel="noopener noreferrer">
                <img src="foe_helper.png" loading="lazy" decoding="async" class="tile-logo third-party-logo" alt="FOE Helper">
                <div class="tile-title">FOE Helper</div>
                <div class="tile-detail">Extension et assistant communautaire pour Forge of Empires.</div>
                <div class="external-badge">EXTENSION TIERCE</div>
            </a>
        </div>
    </div>
</section>

<section class="home-menu-section" data-home-menu>
    <button class="home-menu-trigger" type="button" aria-expanded="false">
        <span class="home-menu-bg home-menu-bg-a"></span>
        <span class="home-menu-bg home-menu-bg-b"></span>
        <span class="home-menu-shade"></span>
        <span class="home-menu-title">Chaînes YouTube tierces</span>
    </button>
    <div class="home-menu-panel" hidden>
        <p class="home-menu-description">Quelques chaînes YouTube consacrées à Forge of Empires.</p>
        <div class="grid">
            <a class="tile" href="{UBERNERD14_URL}" target="_blank" rel="noopener noreferrer">
                <img src="ubernerd14.png" loading="lazy" decoding="async" class="tile-logo third-party-logo" alt="UBERnerd14">
                <div class="tile-title">UBERnerd14</div>
                <div class="tile-detail">Le plus gros YouTuber Forge of Empires.</div>
                <div class="external-badge">CHAÎNE TIERCE</div>
            </a>
            <a class="tile" href="{SENSHI_URL}" target="_blank" rel="noopener noreferrer">
                <img src="Youtube.png" loading="lazy" decoding="async" class="tile-logo youtube-logo" alt="YouTube Senshi">
                <div class="tile-title">Senshi</div>
                <div class="tile-detail">Chaîne YouTube française autour de Forge of Empires.</div>
                <div class="external-badge">CHAÎNE TIERCE</div>
            </a>
            <a class="tile" href="{PIXELPULSE_URL}" target="_blank" rel="noopener noreferrer">
                <img src="Youtube.png" loading="lazy" decoding="async" class="tile-logo youtube-logo" alt="YouTube PixelPulse">
                <div class="tile-title">PixelPulse</div>
                <div class="tile-detail">Chaîne YouTube autour de Forge of Empires.</div>
                <div class="external-badge">CHAÎNE TIERCE</div>
            </a>
            <a class="tile" href="{MOOINGCAT_URL}" target="_blank" rel="noopener noreferrer">
                <img src="Youtube.png" loading="lazy" decoding="async" class="tile-logo youtube-logo" alt="YouTube MooingCatFOE">
                <div class="tile-title">MooingCatFOE</div>
                <div class="tile-detail">Chaîne YouTube autour de Forge of Empires.</div>
                <div class="external-badge">CHAÎNE TIERCE</div>
            </a>
            <a class="tile" href="{GUIGEEKS_URL}" target="_blank" rel="noopener noreferrer">
                <img src="Youtube.png" loading="lazy" decoding="async" class="tile-logo youtube-logo" alt="YouTube Guigeeks">
                <div class="tile-title">Guigeeks</div>
                <div class="tile-detail">Chaîne YouTube française autour de Forge of Empires.</div>
                <div class="external-badge">CHAÎNE TIERCE</div>
            </a>
            <a class="tile" href="{ZOUMA_URL}" target="_blank" rel="noopener noreferrer">
                <img src="Youtube.png" loading="lazy" decoding="async" class="tile-logo youtube-logo" alt="YouTube Zouma">
                <div class="tile-title">Zouma</div>
                <div class="tile-detail">Chaîne YouTube française autour de Forge of Empires.</div>
                <div class="external-badge">CHAÎNE TIERCE</div>
            </a>
            <a class="tile" href="{LINNUN_URL}" target="_blank" rel="noopener noreferrer">
                <img src="Youtube.png" loading="lazy" decoding="async" class="tile-logo youtube-logo" alt="YouTube LinnunFoE">
                <div class="tile-title">LinnunFoE</div>
                <div class="tile-detail">Chaîne YouTube allemande de Linnun, le plus gros YouTubeur allemand consacré à Forge of Empires.</div>
                <div class="external-badge">CHAÎNE TIERCE</div>
            </a>
        </div>
    </div>
</section>

</div>
{HOME_SHARE_MARKUP}
{HOME_SHARE_SCRIPT}
{HOME_ACCORDION_SCRIPT}
{home_admin_markup}
"""
shell(
    "index.html",
    "accueil",
    "Legodingo13 – Guides Forge of Empires, Discord et YouTube",
    f"Guides et tutoriels Forge of Empires par Legodingo13, serveur Discord de {member_count} membres, chaîne YouTube et ressources utiles pour les joueurs FOE.",
    home_body,
    structured_data={
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "Legodingo13",
        "alternateName": ["Legodingo13 Forge of Empires", "Legodingo13 FOE"],
        "url": SITE_BASE,
        "inLanguage": "fr-FR",
        "publisher": {
            "@type": "Person",
            "name": "Legodingo13",
            "url": SITE_BASE + "profil.html",
            "sameAs": [YOUTUBE_URL, GUNS_URL]
        }
    },
)


# DISCORD
discord_body = f"""
<h1>Serveur Discord de Legodingo13</h1>
<h2 class="gold">{guild_name}</h2>
<p class="lead">
Le plus gros serveur communautaire francophone autour de Forge of Empires.
Rejoins la communauté pour bénéficier des meilleures aides et de la meilleure activité
de la communauté francophone de Forge of Empires !
</p>
<img src="discord_presentation_1.png" class="discord-presentation-image" loading="lazy" decoding="async" alt="Présentation visuelle du serveur Discord Legodingo13 - Serv FOE FR">
<div class="stats">
    <div class="stat final-motif" data-framing="34" data-motif="ages" data-orientation="left" style="--intensity:0.2;"><span class="number">{member_count}</span><span class="label">membres sur le serveur</span></div>
    <div class="stat final-motif" data-framing="34" data-motif="ages" data-orientation="right" style="--intensity:0.2;"><span class="number">{online_count}</span><span class="label"><span class="online-dot"></span>membres actuellement en ligne</span></div>
</div>
<p class="lead">Le serveur Discord de Legodingo13 compte actuellement <strong class="gold">{member_count} membres</strong>, dont environ <strong class="gold">{online_count} membres en ligne</strong>.</p>
<a class="primary-button" href="https://discord.gg/{DISCORD_INVITE}" target="_blank" rel="noopener noreferrer">Rejoindre le serveur Discord</a>
<img src="discord_presentation_2.png" class="discord-presentation-image" loading="lazy" decoding="async" alt="Présentation des différentes parties du serveur Discord Legodingo13">
<div class="grid">
    <a class="tile" href="youtube.html"><img src="Youtube.png" loading="lazy" decoding="async" class="tile-logo youtube-logo" alt="YouTube"><div class="tile-title">YouTube</div><div class="tile-count">{youtube_display}</div><div class="tile-detail">Accéder à la page YouTube du site</div></a>
    <a class="tile" href="{FOE_URL}" target="_blank" rel="noopener noreferrer"><img src="foe_logo.png" loading="lazy" decoding="async" class="tile-logo foe-logo" alt="Forge of Empires"><div class="tile-title">Forge of Empires</div><div class="tile-detail">Accéder au site officiel francophone du jeu</div></a>
    <a class="tile" href="tutoriels.html"><img src="tutoriels_logo.png" loading="lazy" decoding="async" class="tile-logo tutorials-logo" alt="Tutoriels de jeu Legodingo13"><div class="tile-title">Tutoriels de jeu</div><div class="tile-detail">Accéder à la page des tutoriels de jeu</div></a>
</div>
"""
shell(
    "discord.html",
    "discord",
    f"Serveur Discord Forge of Empires FR – Legodingo13 ({member_count} membres)",
    f"Rejoignez le serveur Discord francophone Forge of Empires de Legodingo13 : environ {member_count} membres, dont {online_count} actuellement en ligne.",
    discord_body,
    og_image="discord_presentation_1.png",
)



youtube_admin_markup = r"""
<div class="youtube-settings-wrap">
    <button
        id="youtubeSettingsButton"
        class="youtube-settings-button"
        type="button"
        data-foe-arrow
        data-normal="foe_settings_normal.png"
        data-hover="foe_settings_hover.png"
        data-down="foe_settings_press.png"
        aria-label="Paramètres de la page YouTube"
        title="Paramètres"
    ><img src="foe_settings_normal.png" alt=""></button>

    <div id="youtubeSettingsPopover" class="youtube-settings-popover" hidden>
        <button id="youtubeEditFallbacksButton" type="button">Modifier les vidéos de remplacement</button>
    </div>
</div>

<div id="youtubePasswordModal" class="tutorial-modal-overlay" hidden>
    <div class="tutorial-modal" role="dialog" aria-modal="true" aria-labelledby="youtubePasswordTitle">
        <button
            type="button"
            class="tutorial-modal-close foe-modal-close"
            data-close-youtube-password
            data-foe-arrow
            data-normal="foe_close_normal.png"
            data-hover="foe_close_hover.png"
            data-down="foe_close_press.png"
            aria-label="Fermer"
            title="Fermer"
        ><img src="foe_close_normal.png" alt=""></button>
        <h3 id="youtubePasswordTitle">Modifier la page YouTube</h3>
        <label for="youtubePasswordInput">Mot de passe :</label>
        <input id="youtubePasswordInput" type="password" autocomplete="current-password">
        <div id="youtubePasswordError" class="tutorial-modal-error"></div>
        <div class="tutorial-modal-actions">
            <button type="button" data-close-youtube-password>Annuler</button>
            <button id="youtubePasswordValidate" class="primary" type="button">Valider</button>
        </div>
    </div>
</div>

<div id="youtubeFallbackModal" class="tutorial-modal-overlay" hidden>
    <div class="tutorial-modal" role="dialog" aria-modal="true" aria-labelledby="youtubeFallbackTitle">
        <button
            type="button"
            class="tutorial-modal-close foe-modal-close"
            data-close-youtube-fallback
            data-foe-arrow
            data-normal="foe_close_normal.png"
            data-hover="foe_close_hover.png"
            data-down="foe_close_press.png"
            aria-label="Fermer"
            title="Fermer"
        ><img src="foe_close_normal.png" alt=""></button>
        <h3 id="youtubeFallbackTitle">Vidéos de remplacement</h3>
        <p class="youtube-admin-help">
            Ajoute 4 liens YouTube. Ils serviront de vidéos de secours lorsqu'une partie ou la totalité des vidéos récentes n'est pas disponible automatiquement.
        </p>

        <div class="youtube-fallback-fields">
            <div class="youtube-fallback-field">
                <label for="youtubeFallback1">Vidéo de remplacement 1</label>
                <input id="youtubeFallback1" type="url" inputmode="url" placeholder="https://www.youtube.com/watch?v=...">
            </div>
            <div class="youtube-fallback-field">
                <label for="youtubeFallback2">Vidéo de remplacement 2</label>
                <input id="youtubeFallback2" type="url" inputmode="url" placeholder="https://www.youtube.com/watch?v=...">
            </div>
            <div class="youtube-fallback-field">
                <label for="youtubeFallback3">Vidéo de remplacement 3</label>
                <input id="youtubeFallback3" type="url" inputmode="url" placeholder="https://www.youtube.com/watch?v=...">
            </div>
            <div class="youtube-fallback-field">
                <label for="youtubeFallback4">Vidéo de remplacement 4</label>
                <input id="youtubeFallback4" type="url" inputmode="url" placeholder="https://www.youtube.com/watch?v=...">
            </div>
        </div>

        <div id="youtubeFallbackError" class="tutorial-modal-error"></div>
        <div id="youtubeFallbackStatus" class="tutorial-admin-status"></div>

        <div class="tutorial-modal-actions">
            <button type="button" data-close-youtube-fallback>Annuler</button>
            <button id="youtubeFallbackSave" class="primary" type="button">Enregistrer les 4 vidéos</button>
        </div>
    </div>
</div>

<script src="admin-config.js"></script>
<script>
(function () {
    const REPO_OWNER = "Legodingo13";
    const REPO_NAME = "site-internet-legodingo13";
    const REPO_BRANCH = "main";
    const DATA_PATH = "youtube-fallbacks.json";
    const API_URL = `https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/contents/${DATA_PATH}`;

    let adminToken = null;

    const settingsButton = document.getElementById("youtubeSettingsButton");
    const settingsPopover = document.getElementById("youtubeSettingsPopover");
    const editButton = document.getElementById("youtubeEditFallbacksButton");

    const passwordModal = document.getElementById("youtubePasswordModal");
    const passwordInput = document.getElementById("youtubePasswordInput");
    const passwordError = document.getElementById("youtubePasswordError");
    const passwordValidate = document.getElementById("youtubePasswordValidate");

    const fallbackModal = document.getElementById("youtubeFallbackModal");

    // Les modales sont générées dans la grande carte du site.
    // Cette carte utilise backdrop-filter, ce qui peut faire qu'un élément
    // position:fixed soit centré par rapport à la page/carte au lieu du viewport.
    // On les rattache donc directement à <body> pour garantir un centrage
    // permanent au milieu de l'écran visible.
    [passwordModal, fallbackModal].forEach(function (modal) {
        if (modal && modal.parentElement !== document.body) {
            document.body.appendChild(modal);
        }
    });

    const fallbackInputs = [1,2,3,4].map(number => document.getElementById(`youtubeFallback${number}`));
    const fallbackError = document.getElementById("youtubeFallbackError");
    const fallbackStatus = document.getElementById("youtubeFallbackStatus");
    const fallbackSave = document.getElementById("youtubeFallbackSave");

    function lockPageScroll() {
        document.documentElement.style.overflow = "hidden";
    }

    function unlockPageScrollIfNoYoutubeModal() {
        const passwordOpen = passwordModal && !passwordModal.hidden;
        const fallbackOpen = fallbackModal && !fallbackModal.hidden;
        if (!passwordOpen && !fallbackOpen) {
            document.documentElement.style.overflow = "";
        }
    }

    function openPasswordModal() {
        settingsPopover.hidden = true;
        passwordError.textContent = "";
        passwordInput.value = "";
        passwordModal.hidden = false;
        lockPageScroll();
        setTimeout(() => passwordInput.focus(), 20);
    }

    function closePasswordModal() {
        passwordModal.hidden = true;
        passwordInput.value = "";
        passwordError.textContent = "";
        unlockPageScrollIfNoYoutubeModal();
    }

    function closeFallbackModal() {
        fallbackModal.hidden = true;
        fallbackError.textContent = "";
        fallbackStatus.textContent = "";
        unlockPageScrollIfNoYoutubeModal();
    }

    function base64ToBytes(value) {
        const binary = atob(value);
        return Uint8Array.from(binary, char => char.charCodeAt(0));
    }

    async function decryptAdminToken(password) {
        const config = window.LEGODINGO13_ADMIN_CONFIG;
        if (!config || !config.ciphertext || !config.salt || !config.iv) {
            throw new Error("CONFIG_ABSENTE");
        }

        const encoder = new TextEncoder();
        const material = await crypto.subtle.importKey("raw", encoder.encode(password), "PBKDF2", false, ["deriveKey"]);

        const key = await crypto.subtle.deriveKey(
            {
                name: "PBKDF2",
                salt: base64ToBytes(config.salt),
                iterations: Number(config.iterations || 310000),
                hash: "SHA-256"
            },
            material,
            { name: "AES-GCM", length: 256 },
            false,
            ["decrypt"]
        );

        const clear = await crypto.subtle.decrypt(
            { name: "AES-GCM", iv: base64ToBytes(config.iv) },
            key,
            base64ToBytes(config.ciphertext)
        );

        return new TextDecoder().decode(clear).trim();
    }

    function isValidYoutubeUrl(value) {
        const text = String(value || "").trim();
        if (!text) return false;

        return [
            /(?:youtube\.com|youtube-nocookie\.com)\/watch\?(?:[^#\s]*&)?v=[A-Za-z0-9_-]{6,20}/i,
            /(?:youtube\.com|youtube-nocookie\.com)\/(?:shorts|embed|live)\/[A-Za-z0-9_-]{6,20}/i,
            /youtu\.be\/[A-Za-z0-9_-]{6,20}/i
        ].some(pattern => pattern.test(text));
    }

    async function loadFallbackLinks() {
        fallbackError.textContent = "";
        fallbackStatus.textContent = "Chargement…";

        let videos = ["", "", "", ""];
        let loaded = false;

        // 1) Affiche immédiatement la dernière saisie connue sur cet appareil.
        // Cela évite que les champs redeviennent vides juste après un enregistrement,
        // pendant que GitHub Pages est encore en cours de redéploiement.
        try {
            const cached = JSON.parse(localStorage.getItem("legodingo13-youtube-fallbacks") || "null");
            if (cached && Array.isArray(cached.videos)) {
                videos = [0,1,2,3].map(index => String(cached.videos[index] || ""));
                loaded = true;
            }
        } catch (error) {
            console.warn("Cache local YouTube illisible :", error);
        }

        // 2) Une fois connecté, on lit directement le fichier du dépôt GitHub.
        // C'est la source la plus récente : elle est mise à jour immédiatement lors
        // de l'enregistrement, sans attendre la republication GitHub Pages.
        if (adminToken) {
            try {
                const current = await githubRequest(API_URL + "?ref=" + encodeURIComponent(REPO_BRANCH));
                if (current && current.content) {
                    const cleanBase64 = String(current.content).replace(/\s+/g, "");
                    const decoded = new TextDecoder().decode(base64ToBytes(cleanBase64));
                    const data = JSON.parse(decoded);

                    if (data && Array.isArray(data.videos)) {
                        videos = [0,1,2,3].map(index => String(data.videos[index] || ""));
                        loaded = true;

                        try {
                            localStorage.setItem(
                                "legodingo13-youtube-fallbacks",
                                JSON.stringify({
                                    videos,
                                    updatedAt: data.updatedAt || ""
                                })
                            );
                        } catch (error) {}
                    }
                }
            } catch (error) {
                console.warn("Lecture GitHub des vidéos de remplacement impossible :", error);
            }
        }

        // 3) Dernier recours : fichier actuellement publié sur GitHub Pages.
        if (!loaded) {
            try {
                const response = await fetch("youtube-fallbacks.json?ts=" + Date.now(), { cache: "no-store" });
                if (response.ok) {
                    const data = await response.json();
                    if (data && Array.isArray(data.videos)) {
                        videos = [0,1,2,3].map(index => String(data.videos[index] || ""));
                        loaded = true;

                        try {
                            localStorage.setItem(
                                "legodingo13-youtube-fallbacks",
                                JSON.stringify({
                                    videos,
                                    updatedAt: data.updatedAt || ""
                                })
                            );
                        } catch (error) {}
                    }
                }
            } catch (error) {
                console.warn(error);
            }
        }

        fallbackInputs.forEach((input, index) => {
            input.value = videos[index] || "";
        });

        fallbackStatus.textContent = "";
        fallbackModal.hidden = false;
        lockPageScroll();
        setTimeout(() => fallbackInputs[0].focus(), 20);
    }

    async function validatePassword() {
        const password = passwordInput.value;
        passwordError.textContent = "";

        if (!password) {
            passwordError.textContent = "Entre le mot de passe.";
            return;
        }

        passwordValidate.disabled = true;
        passwordValidate.textContent = "Vérification…";

        try {
            const token = await decryptAdminToken(password);

            if (!(token.startsWith("github_pat_") || token.startsWith("ghp_"))) {
                throw new Error("TOKEN_INVALIDE");
            }

            adminToken = token;
            closePasswordModal();
            await loadFallbackLinks();
        } catch (error) {
            if (String(error.message) === "CONFIG_ABSENTE") {
                passwordError.textContent = "La configuration administrateur n'est pas encore installée sur le site.";
            } else {
                passwordError.textContent = "Mot de passe incorrect.";
            }
        } finally {
            passwordValidate.disabled = false;
            passwordValidate.textContent = "Valider";
        }
    }

    function bytesToBase64(bytes) {
        let binary = "";
        const chunk = 0x8000;
        for (let i = 0; i < bytes.length; i += chunk) {
            binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
        }
        return btoa(binary);
    }

    function utf8ToBase64(value) {
        return bytesToBase64(new TextEncoder().encode(value));
    }

    async function githubRequest(url, options = {}) {
        const headers = Object.assign({
            "Accept": "application/vnd.github+json",
            "Authorization": `Bearer ${adminToken}`,
            "X-GitHub-Api-Version": "2022-11-28"
        }, options.headers || {});

        const response = await fetch(url, Object.assign({}, options, { headers }));

        if (!response.ok) {
            const details = await response.text();
            throw new Error(`GitHub ${response.status}: ${details}`);
        }

        return response.status === 204 ? null : response.json();
    }

    async function saveFallbackLinks() {
        fallbackError.textContent = "";
        fallbackStatus.textContent = "";

        if (!adminToken) {
            fallbackError.textContent = "La session administrateur n'est plus active.";
            return;
        }

        const videos = fallbackInputs.map(input => input.value.trim());

        if (videos.some(value => !value)) {
            fallbackError.textContent = "Les 4 champs doivent contenir une vidéo YouTube.";
            return;
        }

        const invalidIndex = videos.findIndex(value => !isValidYoutubeUrl(value));
        if (invalidIndex !== -1) {
            fallbackError.textContent = `Le lien de la vidéo ${invalidIndex + 1} n'est pas reconnu comme un lien YouTube valide.`;
            fallbackInputs[invalidIndex].focus();
            return;
        }

        fallbackSave.disabled = true;
        fallbackSave.textContent = "Enregistrement…";
        fallbackStatus.textContent = "Enregistrement sur GitHub…";

        try {
            let sha = null;

            try {
                const current = await githubRequest(API_URL + "?ref=" + encodeURIComponent(REPO_BRANCH));
                sha = current.sha;
            } catch (error) {
                if (!String(error.message).includes("GitHub 404")) throw error;
            }

            const data = {
                version: 1,
                videos,
                updatedAt: new Date().toISOString()
            };

            const payload = {
                message: "Mise à jour des vidéos de remplacement YouTube",
                content: utf8ToBase64(JSON.stringify(data, null, 2)),
                branch: REPO_BRANCH
            };

            if (sha) payload.sha = sha;

            await githubRequest(API_URL, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            // Conserve immédiatement les liens sur cet appareil.
            // Ainsi, fermer puis rouvrir la fenêtre ne remet plus les champs à vide,
            // même avant la fin du redéploiement GitHub Pages.
            try {
                localStorage.setItem(
                    "legodingo13-youtube-fallbacks",
                    JSON.stringify({
                        videos,
                        updatedAt: data.updatedAt
                    })
                );
            } catch (error) {}

            fallbackStatus.textContent = "Vidéos enregistrées. Les liens restent mémorisés immédiatement ; GitHub republiera ensuite le site dans quelques instants.";
            fallbackStatus.className = "tutorial-admin-status success";
        } catch (error) {
            console.error(error);
            fallbackError.textContent = "Échec de l'enregistrement sur GitHub. Vérifie le token et sa permission Contents: Read and write.";
        } finally {
            fallbackSave.disabled = false;
            fallbackSave.textContent = "Enregistrer les 4 vidéos";
        }
    }

    settingsButton.addEventListener("click", function () {
        settingsPopover.hidden = !settingsPopover.hidden;
    });

    editButton.addEventListener("click", openPasswordModal);
    passwordValidate.addEventListener("click", validatePassword);
    passwordInput.addEventListener("keydown", function (event) {
        if (event.key === "Enter") validatePassword();
    });
    fallbackSave.addEventListener("click", saveFallbackLinks);

    document.querySelectorAll("[data-close-youtube-password]").forEach(button => {
        button.addEventListener("click", closePasswordModal);
    });

    document.querySelectorAll("[data-close-youtube-fallback]").forEach(button => {
        button.addEventListener("click", closeFallbackModal);
    });

    passwordModal.addEventListener("click", event => {
        if (event.target === passwordModal) closePasswordModal();
    });

    fallbackModal.addEventListener("click", event => {
        if (event.target === fallbackModal) closeFallbackModal();
    });
})();
</script>
"""

# YOUTUBE
youtube_video_cards = []
for video in youtube_videos[:4]:
    video_id = html.escape(video.get("id", ""), quote=True)
    video_title = html.escape(video.get("title", "Vidéo YouTube"))
    video_url = html.escape(video.get("url", YOUTUBE_URL), quote=True)
    youtube_video_cards.append(f"""
        <article class="youtube-video-card">
            <div class="youtube-video-frame">
                <iframe
                    src="https://www.youtube-nocookie.com/embed/{video_id}"
                    title="{video_title}"
                    loading="lazy"
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                    allowfullscreen
                ></iframe>
            </div>
            <a class="youtube-video-title" href="{video_url}" target="_blank" rel="noopener noreferrer">{video_title}</a>
        </article>
    """)

if youtube_video_cards:
    if youtube_uses_fallback:
        youtube_latest_subtitle = "Les vidéos récentes sont complétées automatiquement par ta sélection de remplacement lorsque nécessaire."
    else:
        youtube_latest_subtitle = "Les 4 vidéos les plus récentes de la chaîne, mises à jour automatiquement."

    youtube_recent_markup = f"""
    <section class="youtube-latest" aria-labelledby="youtubeLatestTitle">
        <h2 class="youtube-latest-title" id="youtubeLatestTitle">Vidéos récentes</h2>
        <p class="youtube-latest-subtitle">{youtube_latest_subtitle}</p>
        <div class="youtube-carousel" data-youtube-carousel>
            <button type="button" class="youtube-carousel-arrow youtube-carousel-prev" data-youtube-prev data-foe-arrow data-normal="foe_carousel_left_normal.png" data-hover="foe_carousel_left_hover.png" data-down="foe_carousel_left_push.png" aria-label="Vidéos précédentes" title="Vidéos précédentes"><img src="foe_carousel_left_normal.png" alt=""></button>
            <div class="youtube-video-track" data-youtube-track>{''.join(youtube_video_cards)}</div>
            <button type="button" class="youtube-carousel-arrow youtube-carousel-next" data-youtube-next data-foe-arrow data-normal="foe_carousel_right_normal.png" data-hover="foe_carousel_right_hover.png" data-down="foe_carousel_right_push.png" aria-label="Vidéos suivantes" title="Vidéos suivantes"><img src="foe_carousel_right_normal.png" alt=""></button>
        </div>
    </section>
    """
else:
    youtube_recent_markup = """
    <section class="youtube-latest">
        <h2 class="youtube-latest-title">Sélection de vidéos</h2>
        <div class="youtube-video-empty">Aucune vidéo de remplacement n'est encore configurée. Utilise le bouton Paramètres en bas à droite de cette page pour ajouter 4 vidéos de secours.</div>
    </section>
    """

youtube_body = f"""
<img src="Youtube.png" loading="lazy" decoding="async" class="tile-logo youtube-logo" alt="Logo YouTube">
<h1>Chaîne YouTube Legodingo13</h1>
<p class="lead">Retrouve la chaîne YouTube officielle de Legodingo13 et les contenus autour de Forge of Empires et de sa communauté.</p>
<div class="youtube-summary">
    <div class="stat final-motif" data-framing="34" data-motif="village" data-orientation="normal" style="--intensity:0.3;"><span class="number">{youtube_subscribers}</span><span class="label">abonnés YouTube</span></div>
    <a class="youtube-channel-action" href="{YOUTUBE_URL}" target="_blank" rel="noopener noreferrer">Ouvrir la chaîne YouTube</a>
</div>
{youtube_recent_markup}
<div class="grid">
    <a class="tile" href="discord.html"><img src="logo.png" loading="lazy" decoding="async" class="tile-logo server-logo-small" alt="Discord Legodingo13"><div class="tile-title">Discord</div><div class="tile-detail">Accéder à la page du serveur Discord Legodingo13</div></a>
    <a class="tile" href="{FOE_URL}" target="_blank" rel="noopener noreferrer"><img src="foe_logo.png" loading="lazy" decoding="async" class="tile-logo foe-logo" alt="Forge of Empires"><div class="tile-title">Forge of Empires</div><div class="tile-detail">Accéder au site officiel francophone du jeu</div></a>
    <a class="tile" href="tutoriels.html"><img src="tutoriels_logo.png" loading="lazy" decoding="async" class="tile-logo tutorials-logo" alt="Tutoriels de jeu Legodingo13"><div class="tile-title">Tutoriels de jeu</div><div class="tile-detail">Accéder à la page des tutoriels de jeu</div></a>
</div>
{youtube_admin_markup}
"""
shell(
    "youtube.html",
    "youtube",
    f"YouTube Legodingo13 – Forge of Empires ({youtube_display})",
    f"Chaîne YouTube de Legodingo13 consacrée à Forge of Empires : vidéos, guides et contenus FOE. {youtube_display}.",
    youtube_body,
)



# TUTORIELS DE JEU
# Le contenu est lu depuis tutoriels-data.json dans le navigateur.
tutoriels_body = f"""
<h1>Tutoriels de jeu</h1>
<p class="tutorial-page-intro">
Retrouve ici les tutoriels et guides de jeu publiés par Legodingo13.
</p>

<div id="tutorialAdminToolbar" class="tutorial-admin-toolbar" hidden>
    <button id="tutorialCreateMenu" type="button">Créer un menu déroulant</button>
    <button id="tutorialDeleteMenu" type="button">Supprimer un menu déroulant</button>
    <button id="tutorialReorderMenus" type="button">Changer l’ordre des menus</button>
    <button id="tutorialDownloadBackup" type="button">⬇ Télécharger une sauvegarde</button>
    <button id="tutorialRestoreBackup" type="button">⬆ Restaurer une sauvegarde</button>
    <input id="tutorialRestoreBackupInput" type="file" accept=".json,application/json" hidden>
    <button id="tutorialSavePage" class="tutorial-save-button" type="button">Enregistrer les modifications de la page</button>
    <button id="tutorialQuitAdmin" type="button">Quitter la vue gestion de la page</button>
    <div id="tutorialAdminStatus" class="tutorial-admin-status"></div>
</div>

<div id="tutorialAccordion" class="tutorial-accordion">
    <div class="tutorial-empty">Chargement des tutoriels…</div>
</div>

<div id="tutorialCopyToast" class="tutorial-copy-toast" role="status" aria-live="polite" hidden></div>

<div class="tutorial-settings-wrap">
    <button
        id="tutorialSettingsButton"
        class="tutorial-settings-button"
        type="button"
        data-foe-arrow
        data-normal="foe_settings_normal.png"
        data-hover="foe_settings_hover.png"
        data-down="foe_settings_press.png"
        aria-label="Paramètres de la page"
        title="Paramètres"
    ><img src="foe_settings_normal.png" alt=""></button>
    <div id="tutorialSettingsPopover" class="tutorial-settings-popover" hidden>
        <button id="tutorialEditPageButton" type="button">Modifier la page</button>
    </div>
</div>

<div id="tutorialPasswordModal" class="tutorial-modal-overlay" hidden>
    <div class="tutorial-modal" role="dialog" aria-modal="true" aria-labelledby="tutorialPasswordTitle">
        <button
            type="button"
            class="tutorial-modal-close foe-modal-close"
            data-close-password
            data-foe-arrow
            data-normal="foe_close_normal.png"
            data-hover="foe_close_hover.png"
            data-down="foe_close_press.png"
            aria-label="Fermer"
            title="Fermer"
        ><img src="foe_close_normal.png" alt=""></button>
        <h3 id="tutorialPasswordTitle">Modifier la page</h3>
        <label for="tutorialPasswordInput">Mot de passe :</label>
        <input id="tutorialPasswordInput" type="password" autocomplete="current-password">
        <div id="tutorialPasswordError" class="tutorial-modal-error"></div>
        <div class="tutorial-modal-actions">
            <button type="button" data-close-password>Annuler</button>
            <button id="tutorialPasswordValidate" class="primary" type="button">Valider</button>
        </div>
    </div>
</div>

<div id="tutorialDeleteMenuModal" class="tutorial-modal-overlay" hidden>
    <div class="tutorial-modal" role="dialog" aria-modal="true" aria-labelledby="tutorialDeleteMenuTitle">
        <button type="button" class="tutorial-modal-close" data-close-delete-menu aria-label="Fermer">×</button>
        <h3 id="tutorialDeleteMenuTitle">Choisir le menu à supprimer</h3>
        <label for="tutorialDeleteMenuSelect">Menu déroulant :</label>
        <select id="tutorialDeleteMenuSelect"></select>
        <div class="tutorial-modal-actions">
            <button type="button" data-close-delete-menu>Annuler</button>
            <button id="tutorialDeleteMenuContinue" class="primary" type="button">Continuer</button>
        </div>
    </div>
</div>

<div id="tutorialOrderMenuModal" class="tutorial-modal-overlay" hidden>
    <div class="tutorial-modal" role="dialog" aria-modal="true" aria-labelledby="tutorialOrderMenuTitle">
        <button type="button" class="tutorial-modal-close" data-close-order-menu aria-label="Fermer">×</button>
        <h3 id="tutorialOrderMenuTitle">Changer l’ordre des menus</h3>
        <p class="tutorial-order-help">Utilise les flèches pour déplacer chaque menu. Le nouvel ordre ne sera définitif qu’après « Enregistrer les modifications de la page ».</p>
        <div id="tutorialOrderMenuList" class="tutorial-order-list"></div>
        <div class="tutorial-modal-actions">
            <button type="button" data-close-order-menu>Fermer</button>
        </div>
    </div>
</div>

<div id="tutorialConfirmModal" class="tutorial-modal-overlay" hidden>
    <div class="tutorial-modal" role="dialog" aria-modal="true" aria-labelledby="tutorialConfirmTitle">
        <button type="button" class="tutorial-modal-close" data-close-confirm aria-label="Fermer">×</button>
        <h3 id="tutorialConfirmTitle">Confirmation</h3>
        <div id="tutorialConfirmText" class="tutorial-modal-message"></div>
        <div class="tutorial-modal-actions">
            <button id="tutorialConfirmCancel" type="button">Annuler</button>
            <button id="tutorialConfirmAccept" class="primary" type="button">Valider</button>
        </div>
    </div>
</div>

<div id="tutorialVideoModal" class="tutorial-modal-overlay" hidden>
    <div class="tutorial-modal" role="dialog" aria-modal="true" aria-labelledby="tutorialVideoTitle">
        <button type="button" class="tutorial-modal-close" data-close-video aria-label="Fermer">×</button>
        <h3 id="tutorialVideoTitle">Ajouter une vidéo</h3>
        <p class="tutorial-modal-message">Choisis un lien YouTube, importe une nouvelle vidéo depuis ton PC ou réutilise une vidéo déjà présente dans GitHub.</p>

        <div class="tutorial-video-source-tabs" role="tablist" aria-label="Source de la vidéo">
            <button type="button" class="tutorial-video-source-tab active" data-video-source-mode="youtube">▶ Lien YouTube</button>
            <button type="button" class="tutorial-video-source-tab" data-video-source-mode="upload">⬆ Fichier du PC</button>
            <button type="button" class="tutorial-video-source-tab" data-video-source-mode="github">☁ Déjà sur GitHub</button>
        </div>

        <div class="tutorial-video-source-panel" data-video-source-panel="youtube">
            <label for="tutorialVideoUrlInput">Lien YouTube :</label>
            <input id="tutorialVideoUrlInput" type="url" placeholder="https://www.youtube.com/watch?v=...">
        </div>

        <div class="tutorial-video-source-panel" data-video-source-panel="upload" hidden>
            <div class="tutorial-video-upload-box">
                <label for="tutorialVideoUploadInput"><strong>Fichier vidéo de ton PC :</strong></label>
                <input id="tutorialVideoUploadInput" type="file" accept="video/mp4,video/webm,.mp4,.webm">
                <div id="tutorialVideoUploadSelected" class="tutorial-video-upload-selected">Aucun fichier sélectionné.</div>
                <div class="tutorial-video-upload-info">Formats acceptés : MP4 ou WebM · Taille maximale : 25 Mio. Pour la meilleure compatibilité, privilégie MP4 (H.264 + AAC).</div>
            </div>
            <div class="tutorial-video-upload-warning">Ce mode ajoute un nouveau fichier dans <strong>tutorial-videos/</strong>. Si la vidéo a déjà été importée auparavant, utilise plutôt « Déjà sur GitHub » pour éviter un doublon.</div>
        </div>

        <div class="tutorial-video-source-panel" data-video-source-panel="github" hidden>
            <div class="tutorial-video-existing-box">
                <strong>Bibliothèque des vidéos déjà importées</strong>
                <div class="tutorial-video-existing-row">
                    <select id="tutorialVideoExistingSelect" class="tutorial-video-existing-select">
                        <option value="">Choisir une vidéo déjà importée…</option>
                    </select>
                    <button id="tutorialVideoExistingRefresh" class="tutorial-video-existing-refresh" type="button">↻ Actualiser</button>
                </div>
                <div id="tutorialVideoExistingStatus" class="tutorial-video-existing-status">La liste sera chargée directement depuis GitHub.</div>
                <video id="tutorialVideoExistingPreview" class="tutorial-video-existing-preview" controls playsinline preload="metadata" hidden></video>
            </div>
            <div class="tutorial-video-upload-warning">La vidéo choisie est réutilisée telle quelle : aucun nouveau fichier n’est envoyé et aucun doublon n’est créé.</div>
        </div>

        <label class="tutorial-video-description-field" for="tutorialVideoDescriptionInput">
            <span>Description de la vidéo</span>
            <textarea id="tutorialVideoDescriptionInput" class="tutorial-video-description-input" maxlength="500" placeholder="Description facultative affichée sous la vidéo"></textarea>
        </label>

        <div id="tutorialVideoError" class="tutorial-modal-error"></div>
        <div class="tutorial-modal-actions">
            <button type="button" data-close-video>Annuler</button>
            <button id="tutorialVideoAdd" class="primary" type="button">Ajouter</button>
        </div>
    </div>
</div>

{TUTORIALS_SCRIPT}
"""
shell(
    "tutoriels.html",
    "tutoriels",
    "Tutoriels Forge of Empires – Guides FOE | Legodingo13",
    "Tutoriels et guides Forge of Empires publiés par Legodingo13 : stratégies, mécaniques de jeu, CBG et conseils FOE.",
    tutoriels_body,
    og_image="tutoriels_logo.png",
)

# Une page Open Graph dédiée est générée pour chaque tutoriel afin que Discord
# puisse afficher le bon titre, la bonne description et la bonne image.
tutorial_share_pages = generate_tutorial_share_pages()




# =========================================================
# PROFIL — MINI-JEU : CHASSE AUX RELIQUES EG
# =========================================================

EG_MINIGAME_MARKUP = r"""
<section class="eg-hunt-section" id="egRelicHunt">
    <h2 class="eg-hunt-title">Chassez les reliques à la recherche d'informations !</h2>
    <p class="eg-hunt-subtitle">
        Explorez la carte de l'Expédition de Guilde, zoomez et déplacez-vous pour retrouver les 8 reliques.
    </p>
    <div class="eg-hunt-count-row" aria-live="polite">
        <span>Reliques trouvées :</span>
        <span class="eg-hunt-count" id="egRelicCounter">0 / 8</span>
    </div>
    <div class="eg-hunt-shell">
        <div class="eg-map-viewport" id="egMapViewport" aria-label="Carte interactive de l'Expédition de Guilde">
            <div class="eg-map-world" id="egMapWorld">
                <img src="eg_map.png" alt="Carte de l'Expédition de Guilde" class="eg-map-image" draggable="false">
                <div id="egRelicLayer"></div>
            </div>
            <div class="eg-hunt-finished" id="egHuntFinished" hidden>
                <button type="button" class="eg-restart-button" id="egRestart">Recommencer</button>
            </div>
        </div>
    </div>
</section>

<div class="eg-popup-overlay" id="egPopupOverlay" hidden aria-hidden="true">
    <div class="foe-popup-root">
        <div class="foe-popup-shell">
            <div class="foe-popup-canvas">
                <img class="foe-popup-skin" src="eg_popup_skin.png" alt="">
                <div class="foe-popup-title" id="egPopupTitle"></div>
                <div class="foe-popup-logo-box">
                    <img class="foe-popup-logo" src="eg_popup_logo.png" alt="Logo Legodingo13">
                </div>
                <img class="foe-popup-banner" src="eg_popup_banner.png" alt="">
                <div class="foe-popup-prize" id="egPopupPrize"></div>
                <div class="foe-popup-message" id="egPopupMessage"></div>
                <button type="button" class="foe-popup-button" id="egPopupContinue">Continuer</button>
            </div>
        </div>
    </div>
</div>
"""

EG_MINIGAME_SCRIPT = r"""
<script>
(function () {
    const section = document.getElementById("egRelicHunt");
    if (!section) return;

    const RELICS = [
        {
            kind: "gray",
            top: "Information de joueur obtenue !",
            middle: "Legodingo13",
            message: "Vous pouvez me contacter sur n'importe quel monde FR sauf B pour des places 1,9 ou des rushs de GM. N'hésitez pas !"
        },
        {
            kind: "gray",
            top: "Information de joueur obtenue !",
            middle: "Legodingo13",
            message: "Sur T j'ai eu le Top 1 mondial en âge colonial du 18/10/2025 au 06/11/2026. La maj GM ne m'a pas loupé mdr."
        },
        {
            kind: "gray",
            top: "Information de joueur obtenue !",
            middle: "Legodingo13",
            message: "Ma ville sur B est une ville 100 % ADB qui figure dans le Top 20 mondial des plus grosses villes ADB !"
        },
        {
            kind: "gray",
            top: "Information de joueur obtenue !",
            middle: "Legodingo13",
            message: "Ma ville sur P est composée à 50 % de décorations. (Les arbres de l'amour, c'est un appel à l'aide, mdr.)"
        },
        {
            kind: "gold",
            top: "Information de guilde obtenue !",
            middle: "Les Potes Âgés",
            message: "La guilde \"Les Potes Âgés\" existe sur 3 mondes : sur T, A et Y. On recrute !"
        },
        {
            kind: "gold",
            top: "Information de guilde obtenue !",
            middle: "Les Cas Potes",
            message: "La guilde \"Les Cas Potes\" de B recrute ! On accepte tous les niveaux, même les plus débutants !"
        },
        {
            kind: "gold",
            top: "Information de guilde obtenue !",
            middle: "Les Potes Âgés",
            message: "La guilde \"Les Potes Âgés\" de Y a été créée à la création de Y. C'est la deuxième guilde de Y à avoir atteint les 80 membres."
        },
        {
            kind: "jade",
            top: "Information inhabituelle obtenue !",
            middle: "On se met au sport !",
            message: "Routine sportive FOE pour les multimondes : faire 4 à 10 pompes en fonction de son niveau à chaque fois qu'on change de monde sur FOE."
        }
    ];

    const POSITIONS = [
        { id:0, x:363,  y:265  },
        { id:1, x:480,  y:553  },
        { id:2, x:1038, y:532  },
        { id:3, x:1098, y:758  },
        { id:4, x:486,  y:822  },
        { id:5, x:1884, y:522  },
        { id:6, x:1971, y:906  },
        { id:7, x:2655, y:970  },
        { id:8, x:2388, y:474  },
        { id:9, x:2841, y:352  }
    ];

    const KIND_IMAGE = {
        gray: "relique_grise.png",
        gold: "relique_or.png",
        jade: "relique_jade.png"
    };
    const KIND_LABEL = {
        gray: "Relique grise",
        gold: "Relique or",
        jade: "Relique jade"
    };

    const MAP_W = 3000;
    const MAP_H = 1200;

    const viewport = document.getElementById("egMapViewport");
    const world = document.getElementById("egMapWorld");
    const layer = document.getElementById("egRelicLayer");
    const counter = document.getElementById("egRelicCounter");
    const finished = document.getElementById("egHuntFinished");
    const popupOverlay = document.getElementById("egPopupOverlay");
    const popupTitle = document.getElementById("egPopupTitle");
    const popupPrize = document.getElementById("egPopupPrize");
    const popupMessage = document.getElementById("egPopupMessage");
    const popupContinue = document.getElementById("egPopupContinue");
    const popupShell = popupOverlay.querySelector(".foe-popup-shell");

    /* Le popup est déplacé à la fin du body pour ne pas être limité par overflow:hidden de la carte principale. */
    document.body.appendChild(popupOverlay);

    let scale = 1;
    let minScale = .2;
    let maxScale = 1.7;
    let tx = 0;
    let ty = 0;
    let dragging = false;
    let dragStartX = 0;
    let dragStartY = 0;
    let startTx = 0;
    let startTy = 0;
    let collected = 0;
    let acknowledged = 0;
    let activeRelic = null;
    let pinchActive = false;
    let pinchStartDistance = 0;
    let pinchStartScale = 1;
    let pinchStartTx = 0;
    let pinchStartTy = 0;
    let pinchStartMidX = 0;
    let pinchStartMidY = 0;
    const activePointers = new Map();

    function shuffle(array) {
        const copy = array.slice();
        for (let index = copy.length - 1; index > 0; index -= 1) {
            const other = Math.floor(Math.random() * (index + 1));
            [copy[index], copy[other]] = [copy[other], copy[index]];
        }
        return copy;
    }

    function applyTransform() {
        clampPan();
        world.style.transform = `translate(${tx}px, ${ty}px) scale(${scale})`;
    }

    /*
       IMPORTANT : aucune zone vide ne peut dépasser les limites de la map.
       - Si la map est plus grande que le viewport, elle reste entre 0 et viewport-map.
       - Si un axe tient entièrement dans le viewport, il est simplement centré.
    */
    function clampPan() {
        const viewportWidth = viewport.clientWidth;
        const viewportHeight = viewport.clientHeight;
        const mapWidth = MAP_W * scale;
        const mapHeight = MAP_H * scale;

        if (mapWidth <= viewportWidth) {
            tx = (viewportWidth - mapWidth) / 2;
        } else {
            tx = Math.min(0, Math.max(viewportWidth - mapWidth, tx));
        }

        if (mapHeight <= viewportHeight) {
            ty = (viewportHeight - mapHeight) / 2;
        } else {
            ty = Math.min(0, Math.max(viewportHeight - mapHeight, ty));
        }
    }

    function setInitialView() {
        /*
           Point de départ demandé : zoom 40 % et coin supérieur gauche de la map.
           minScale reste calculé pour empêcher tout dézoom qui ferait apparaître une zone vide.
        */
        minScale = Math.max(viewport.clientWidth / MAP_W, viewport.clientHeight / MAP_H);
        maxScale = Math.max(1.6, minScale * 4);
        scale = Math.max(0.40, minScale);
        tx = 0;
        ty = 0;
        applyTransform();
    }

    function zoomAt(clientX, clientY, factor) {
        const rect = viewport.getBoundingClientRect();
        const pointX = clientX - rect.left;
        const pointY = clientY - rect.top;
        const worldX = (pointX - tx) / scale;
        const worldY = (pointY - ty) / scale;
        const nextScale = Math.max(minScale, Math.min(maxScale, scale * factor));

        tx = pointX - worldX * nextScale;
        ty = pointY - worldY * nextScale;
        scale = nextScale;
        applyTransform();
    }

    function pointerDistanceAndMidpoint() {
        const pointers = Array.from(activePointers.values());
        if (pointers.length < 2) return null;
        const first = pointers[0];
        const second = pointers[1];
        const dx = second.clientX - first.clientX;
        const dy = second.clientY - first.clientY;
        return {
            distance: Math.hypot(dx, dy),
            midX: (first.clientX + second.clientX) / 2,
            midY: (first.clientY + second.clientY) / 2
        };
    }

    function beginPinch() {
        const info = pointerDistanceAndMidpoint();
        if (!info) return;
        pinchActive = true;
        dragging = false;
        viewport.classList.remove("dragging");
        pinchStartDistance = Math.max(10, info.distance);
        pinchStartScale = scale;
        pinchStartTx = tx;
        pinchStartTy = ty;
        pinchStartMidX = info.midX;
        pinchStartMidY = info.midY;
    }

    function updatePinch() {
        const info = pointerDistanceAndMidpoint();
        if (!info) return;
        const rect = viewport.getBoundingClientRect();
        const startPointX = pinchStartMidX - rect.left;
        const startPointY = pinchStartMidY - rect.top;
        const worldX = (startPointX - pinchStartTx) / pinchStartScale;
        const worldY = (startPointY - pinchStartTy) / pinchStartScale;
        const nextScale = Math.max(minScale, Math.min(maxScale, pinchStartScale * (info.distance / pinchStartDistance)));
        const currentPointX = info.midX - rect.left;
        const currentPointY = info.midY - rect.top;
        tx = currentPointX - worldX * nextScale;
        ty = currentPointY - worldY * nextScale;
        scale = nextScale;
        applyTransform();
    }

    function fitPopupTextOneLine(element, maximumSize, minimumSize) {
        let size = maximumSize;
        element.style.fontSize = size + "px";
        while (size > minimumSize && element.scrollWidth > element.clientWidth) {
            size -= 1;
            element.style.fontSize = size + "px";
        }
    }

    function fitPopupMessage() {
        let size = 13;
        popupMessage.style.fontSize = size + "px";
        popupMessage.style.lineHeight = "15px";
        while (size > 10 && popupMessage.scrollHeight > popupMessage.clientHeight) {
            size -= 1;
            popupMessage.style.fontSize = size + "px";
            popupMessage.style.lineHeight = Math.max(size + 2, 13) + "px";
        }
    }

    function scalePopup() {
        if (!popupShell) return;
        const popupScale = popupShell.clientWidth / 546;
        popupShell.style.setProperty("--foe-popup-scale", popupScale);
    }

    function updateCounter() {
        counter.textContent = `${collected} / ${RELICS.length}`;
    }

    function maybeFinish() {
        if (collected === RELICS.length && acknowledged === RELICS.length && popupOverlay.hidden) {
            finished.hidden = false;
        }
    }

    function showPopup(relic) {
        activeRelic = relic;
        popupTitle.textContent = relic.top;
        popupPrize.textContent = relic.middle;
        popupMessage.textContent = relic.message;

        popupTitle.style.fontSize = "21px";
        popupPrize.style.fontSize = "22px";
        popupMessage.style.fontSize = "13px";
        popupMessage.style.lineHeight = "15px";

        popupOverlay.hidden = false;
        popupOverlay.setAttribute("aria-hidden", "false");

        requestAnimationFrame(function () {
            fitPopupTextOneLine(popupTitle, 21, 13);
            fitPopupTextOneLine(popupPrize, 22, 14);
            fitPopupMessage();
            scalePopup();
            popupContinue.focus();
        });
    }

    function closePopup() {
        if (popupOverlay.hidden) return;
        popupOverlay.hidden = true;
        popupOverlay.setAttribute("aria-hidden", "true");
        if (activeRelic && !activeRelic.acknowledged) {
            activeRelic.acknowledged = true;
            acknowledged += 1;
        }
        activeRelic = null;
        maybeFinish();
    }

    function startGame() {
        collected = 0;
        acknowledged = 0;
        activeRelic = null;
        updateCounter();
        finished.hidden = true;
        popupOverlay.hidden = true;
        popupOverlay.setAttribute("aria-hidden", "true");
        layer.innerHTML = "";

        const selectedPositions = shuffle(POSITIONS).slice(0, RELICS.length);
        const relics = shuffle(RELICS.map(function (relic, index) {
            return { ...relic, uid:index, acknowledged:false };
        }));

        relics.forEach(function (relic, index) {
            const position = selectedPositions[index];
            const button = document.createElement("button");
            button.type = "button";
            button.className = "eg-relic";
            button.style.left = position.x + "px";
            button.style.top = position.y + "px";
            button.setAttribute("aria-label", KIND_LABEL[relic.kind] + " — découvrir une information");

            const image = document.createElement("img");
            image.src = KIND_IMAGE[relic.kind];
            image.alt = "";
            image.draggable = false;
            button.appendChild(image);

            button.addEventListener("pointerdown", function (event) {
                event.stopPropagation();
            });
            button.addEventListener("click", function () {
                if (button.classList.contains("collected")) return;
                button.classList.add("collected");
                collected += 1;
                updateCounter();
                showPopup(relic);
            });
            layer.appendChild(button);
        });

        setInitialView();
    }

    viewport.addEventListener("wheel", function (event) {
        event.preventDefault();
        zoomAt(event.clientX, event.clientY, event.deltaY < 0 ? 1.13 : .885);
    }, { passive:false });

    viewport.addEventListener("pointerdown", function (event) {
        if (event.target.closest(".eg-relic") || event.target.closest(".eg-restart-button")) return;

        if (event.pointerType !== "mouse") {
            activePointers.set(event.pointerId, { clientX: event.clientX, clientY: event.clientY });
            if (activePointers.size >= 2) {
                beginPinch();
                return;
            }
        }

        if (event.pointerType === "mouse" && event.button !== 0) return;
        if (pinchActive) return;

        dragging = true;
        viewport.classList.add("dragging");
        viewport.setPointerCapture(event.pointerId);
        dragStartX = event.clientX;
        dragStartY = event.clientY;
        startTx = tx;
        startTy = ty;
    });

    viewport.addEventListener("pointermove", function (event) {
        if (event.pointerType !== "mouse" && activePointers.has(event.pointerId)) {
            activePointers.set(event.pointerId, { clientX: event.clientX, clientY: event.clientY });
        }

        if (pinchActive) {
            updatePinch();
            return;
        }

        if (!dragging) return;
        tx = startTx + (event.clientX - dragStartX);
        ty = startTy + (event.clientY - dragStartY);
        applyTransform();
    });

    function endDrag(event) {
        if (event.pointerType !== "mouse") {
            activePointers.delete(event.pointerId);
            if (activePointers.size < 2) pinchActive = false;
        }

        if (!dragging) return;
        dragging = false;
        viewport.classList.remove("dragging");
        try { viewport.releasePointerCapture(event.pointerId); } catch (error) {}
    }

    viewport.addEventListener("pointerup", endDrag);
    viewport.addEventListener("pointercancel", endDrag);
    viewport.addEventListener("pointerleave", function (event) {
        if (event.pointerType !== "mouse") return;
        endDrag(event);
    });

    document.getElementById("egRestart").addEventListener("click", startGame);
    popupContinue.addEventListener("click", closePopup);

    window.addEventListener("keydown", function (event) {
        if (event.key === "Escape" && !popupOverlay.hidden) closePopup();
    });

    if (window.ResizeObserver) {
        new ResizeObserver(function () {
            scalePopup();
        }).observe(popupShell);
    }

    window.addEventListener("resize", function () {
        setInitialView();
        scalePopup();
    });

    startGame();
    scalePopup();
})();
</script>
"""

# PROFIL = TABLEAU EXCEL
if os.path.exists("tableau.png"):
    profil_tableau_view = """
    <div class="table-frame">
        <img src="tableau.png" class="table-image" loading="lazy" decoding="async" alt="Tableau Excel des mondes Forge of Empires de Legodingo13">
    </div>
    <a class="primary-button gold-button" href="tableau.png" target="_blank" rel="noopener noreferrer">Ouvrir le tableau en grand</a>
    """
else:
    profil_tableau_view = """
    <div class="notice">
        Aucun tableau n'a encore été envoyé sur le site. Il apparaîtra ici automatiquement
        après le prochain lancement de l'application Legodingo13 Bot4.
    </div>
    """

profil_body = f"""
<img src="profil_tableau.png" loading="lazy" decoding="async" class="tile-logo profile-tableau-logo" alt="Profil Legodingo13">
<h1>Profil Legodingo13</h1>
<p class="lead">
Tableau Excel des mondes Forge of Empires de Legodingo13. Cette page affiche la dernière
version publiée depuis l'application Legodingo13 Bot4. Enregistre le fichier Excel avant
d'ouvrir l'application pour publier les dernières modifications.
</p>
{profil_tableau_view}
{EG_MINIGAME_MARKUP}
{EG_MINIGAME_SCRIPT}
"""
shell(
    "profil.html",
    "profil",
    "Profil Legodingo13 – Forge of Empires et tableau des mondes FOE",
    "Profil Forge of Empires de Legodingo13, tableau des mondes FOE et mini-jeu de chasse aux reliques.",
    profil_body,
    og_image="profil_tableau.png",
    structured_data={
        "@context": "https://schema.org",
        "@type": "ProfilePage",
        "url": SITE_BASE + "profil.html",
        "name": "Profil Legodingo13",
        "inLanguage": "fr-FR",
        "mainEntity": {
            "@type": "Person",
            "name": "Legodingo13",
            "url": SITE_BASE + "profil.html",
            "sameAs": [YOUTUBE_URL, GUNS_URL]
        }
    },
)


# TABLEAU - ANCIENNE URL CONSERVÉE POUR COMPATIBILITÉ
# Pour éviter deux copies SEO du même contenu, l'ancienne URL redirige maintenant
# de façon permanente (meta refresh 0 s, compatible GitHub Pages) vers profil.html.
write_permanent_html_redirect(
    "tableau.html",
    SITE_BASE + "profil.html",
    "Profil Legodingo13 – nouvelle adresse",
)


# =========================================================
# PAGE 404 PERSONNALISÉE
# =========================================================

error_404_body = f"""
<div class="error-page">
    <img src="erreur404_roi.png" class="error-king" alt="Roi Legodingo13 perplexe" decoding="async">
    <div class="error-code">404</div>
    <h1>Page introuvable</h1>
    <p class="lead">
        Cette page semble s’être perdue à travers les âges…
    </p>
    <div class="error-actions">
        <a class="primary-button gold-button" href="index.html">Retour à l’accueil</a>
    </div>
</div>
"""
shell(
    "404.html",
    "",
    "Page introuvable - Legodingo13",
    "La page demandée est introuvable sur le site Legodingo13.",
    error_404_body,
    robots="noindex, follow",
    og_image="erreur404_roi.png",
)


# =========================================================
# ROBOTS.TXT + SITEMAP.XML
# =========================================================

# Ce robots.txt reste utile pour les outils qui le consultent directement dans le
# sous-dossier. Le vrai robots.txt de l'hôte legodingo13.github.io doit être placé
# à la racine : il est fourni séparément dans le pack RACINE_GITHUB_PAGES.
with open("_site/robots.txt", "w", encoding="utf-8") as f:
    f.write(
        "User-agent: *\n"
        "Allow: /\n"
        f"Sitemap: {SITE_BASE}sitemap.xml\n"
    )

build_lastmod = datetime.now(timezone.utc).date().isoformat()
sitemap_entries = [
    {"url": SITE_BASE, "lastmod": build_lastmod},
    {"url": SITE_BASE + "discord.html", "lastmod": build_lastmod},
    {"url": SITE_BASE + "youtube.html", "lastmod": build_lastmod},
    {"url": SITE_BASE + "profil.html", "lastmod": build_lastmod},
    {"url": SITE_BASE + "tutoriels.html", "lastmod": build_lastmod},
]
for tutorial_page in tutorial_share_pages:
    if isinstance(tutorial_page, dict) and tutorial_page.get("url"):
        sitemap_entries.append({
            "url": str(tutorial_page["url"]),
            "lastmod": str(tutorial_page.get("lastmod") or build_lastmod),
        })

sitemap = "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
sitemap += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
for entry in sitemap_entries:
    sitemap += "  <url>\n"
    sitemap += f"    <loc>{html.escape(entry['url'], quote=False)}</loc>\n"
    sitemap += f"    <lastmod>{html.escape(entry['lastmod'], quote=False)}</lastmod>\n"
    sitemap += "  </url>\n"
sitemap += "</urlset>\n"

with open("_site/sitemap.xml", "w", encoding="utf-8") as f:
    f.write(sitemap)

with open("_site/.nojekyll", "w", encoding="utf-8") as f:
    f.write("")


# =========================================================
# COPIE DES ASSETS
# =========================================================

assets = [
    "fond.png",
    "motif-ages.webp",
    "motif-village.webp",

    # Fonds animés des menus déroulants de la page d'accueil
    "home_menu_bg_01.png",
    "home_menu_bg_02.png",
    "home_menu_bg_03.png",
    "home_menu_bg_04.png",
    "home_menu_bg_05.png",
    "home_menu_bg_06.png",
    "home_menu_bg_07.png",
    "home_menu_bg_08.png",
    "logo.png",
    "onglet_logo.png",
    "onglet_logo_optimise.png",
    "favicon.ico",
    "Youtube.png",
    "foe_logo.png",
    "guns.png",
    "profil_tableau.png",
    "tutoriels_logo.png",
    "erreur404_roi.png",
    "roi_chute.png",
    "discord_presentation_1.png",
    "discord_presentation_2.png",
    "tutoriels-data.json",
    "admin-config.js",
    "pageviews.js",

    # Logos des sites tiers
    "forgedb.png",
    "foe_scoredb.png",
    "foe_data.png",
    "banana_db.png",
    "foe_for_bananas_logo.png",
    "foe_tools.png",
    "foe_unofficial_wiki.png",
    "foe_saturne.png",

    # Logos des extensions
    "foe_hammer.png",
    "foe_helper.png",

    # Logo de la chaîne UBERnerd14
    "ubernerd14.png",

    "cursor_default.cur",
    "cursor_hover.cur",
    "cursor_drag.cur",

    # Accès direct / PWA
    "legodingo13_shortcut_512.png",
    "legodingo13_shortcut_192.png",
    "legodingo13_shortcut_180.png",

    # Bouton FOE de fermeture de la fenêtre d'installation
    "foe_close_normal.png",
    "foe_close_hover.png",
    "foe_close_press.png",

    # Bouton Paramètres FOE utilisé sur Tutoriels et YouTube
    "foe_settings_normal.png",
    "foe_settings_hover.png",
    "foe_settings_press.png",

    # Vidéos YouTube de remplacement administrables
    "youtube-fallbacks.json",

    # Boutons FOE pour les carrousels d'images et de vidéos
    "foe_carousel_left_normal.png",
    "foe_carousel_left_hover.png",
    "foe_carousel_left_push.png",
    "foe_carousel_right_normal.png",
    "foe_carousel_right_hover.png",
    "foe_carousel_right_push.png",

    "tableau.png",

    # Mini-jeu Expédition de Guilde — chasse aux reliques
    "eg_map.png",
    "relique_grise.png",
    "relique_or.png",
    "relique_jade.png",
    "eg_popup_skin.png",
    "eg_popup_banner.png",
    "eg_popup_button.png",
    "eg_popup_logo.png",
]

for asset in assets:
    if os.path.exists(asset):
        shutil.copy2(asset, os.path.join("_site", asset))
    elif asset != "tableau.png":
        print(f"ATTENTION : {asset} est introuvable.")

# Les vidéos importées depuis la gestion des tutoriels sont stockées séparément
# afin de ne pas gonfler tutoriels-data.json. On les recopie telles quelles dans
# le site publié.
if os.path.isdir("tutorial-videos"):
    shutil.copytree("tutorial-videos", os.path.join("_site", "tutorial-videos"), dirs_exist_ok=True)


# Vérification Search Console par fichier HTML : si Google fournit un fichier du type
# google1234567890abcdef.html et qu'il est placé à côté de update.py, il est publié automatiquement.
for filename in os.listdir("."):
    if re.fullmatch(r"google[A-Za-z0-9_-]+\.html", filename) and os.path.isfile(filename):
        shutil.copy2(filename, os.path.join("_site", filename))
        print(f"Google Search Console : fichier de vérification publié : {filename}")


# =========================================================
# FICHIER DE SUIVI
# =========================================================

save_pageviews_snapshot()

with open("last-update.txt", "w", encoding="utf-8") as f:
    f.write(f"Dernière mise à jour : {updated}\n")
    f.write(f"Membres Discord : {member_count}\n")
    f.write(f"En ligne Discord : {online_count}\n")
    f.write(f"Abonnés YouTube : {youtube_subscribers}\n")
    f.write(f"Vidéos YouTube récentes détectées : {len(youtube_videos)}\n")

print(f"Discord : {member_count} membres / {online_count} en ligne")
print(f"YouTube via SocialCounts : {youtube_subscribers} abonnés")
print(f"YouTube RSS : {len(youtube_videos)} vidéo(s) récente(s) détectée(s)")
print("Pages générées : Accueil, Discord, YouTube, Profil Legodingo13, Tutoriels de jeu, compatibilité tableau.html")
print(f"Pages de tutoriels individuelles indexables générées : {len(tutorial_share_pages)}")
