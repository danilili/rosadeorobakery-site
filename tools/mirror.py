#!/usr/bin/env python3
"""Copia rosadeorobakery.com (WordPress/Elementor) a un sitio estático.

Uso: python3 -I mirror.py <carpeta_salida>
"""
import os, re, subprocess, sys, json, html as htmlmod
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit, unquote

OUT = sys.argv[1]
ORIGIN = "https://www.rosadeorobakery.com"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126 Safari/537.36")
HOST_RE = r"(?:https?:)?//(?:www\.)?rosadeorobakery\.com"
ASSET_EXT = ("css js png jpg jpeg gif svg webp avif ico woff woff2 ttf otf eot "
             "mp4 webm mp3 json pdf xml txt map").split()

SEED_PAGES = ["/", "/who-we-are/", "/contact-01/", "/shop/", "/privacy-policy/",
              "/product-category/artisan/", "/product-category/traditional/"]

# scripts que dependen del servidor (carrito, wishlist, formularios, analítica)
DROP_SCRIPT_SRC = re.compile(
    r"stats\.wp\.com|/\.cloud/|contact-form-7|order-delivery-date|woo-smart-"
    r"|cart-fragments|add-to-cart|order-attribution|sourcebuster|frontend/login\.js"
    r"|header-cart|cart-canvas|product-ajax-search|sticky-add-to-cart|api-request"
    r"|api-fetch|comment-reply|wp-emoji|woo-variation-swatches|cdn-cgi|price-slider"
    r"|accounting\.min|jquery-ui-touch-punch|ui/datepicker|ui/slider|ui/sortable|ui/mouse")
DROP_INLINE = re.compile(
    r"_wpemojiSettings|_stq\s*=|wc_cart_fragments_params|var wpcf7\s*=|wc_order_attribution"
    r"|woosw_vars|woosc_vars|woosq_vars|wc_add_to_cart_params|angie|otel|orddd"
    r"|challenge-platform|datepicker\.setDefaults|wpApiSettings|wp\.apiFetch|woo_variation_swatches_options|woocommerce_price_slider_params")
DROP_LINK_REL = re.compile(
    r"""<link\b[^>]*\brel=["'](?:https://api\.w\.org/|EditURI|shortlink|alternate|pingback|wlwmanifest|dns-prefetch|preconnect|profile)["'][^>]*>""", re.I)
DROP_CSS_HREF = re.compile(r"order-delivery-date|woo-smart-(?:compare|wishlist|quick-view)|contact-form-7|mediaelement")

os.makedirs(OUT, exist_ok=True)
fetched = {}       # path -> True/False
unresolved = {}    # internal links that are not mirrored


def curl(url):
    import time
    for wait in (0, 10, 30, 60, 120):
        time.sleep(wait)
        r = subprocess.run(["curl", "-sL", "--max-time", "60", "-A", UA, "-w", "\n%{http_code}", url],
                           capture_output=True)
        body, _, code = r.stdout.rpartition(b"\n")
        code = int(code or 0)
        if code not in (0, 429, 502, 503):
            break
    time.sleep(0.3)
    return code, body


def local_path(path):
    path = unquote(path)
    if path.endswith("/"):
        path += "index.html"
    return os.path.join(OUT, path.lstrip("/"))


def save(path, data):
    lp = local_path(path)
    os.makedirs(os.path.dirname(lp), exist_ok=True)
    with open(lp, "wb") as f:
        f.write(data)


def is_asset(path):
    ext = path.rsplit(".", 1)[-1].lower() if "." in path.rsplit("/", 1)[-1] else ""
    return ext in ASSET_EXT


def rel(from_path, to_path):
    """ruta relativa desde la página/archivo from_path hacia to_path (ambas absolutas del sitio)"""
    base = os.path.dirname(from_path if not from_path.endswith("/") else from_path + "x")
    r = os.path.relpath(to_path if not to_path.endswith("/") else to_path + "x", base or "/")
    if to_path.endswith("/"):
        r = r[:-1] if r != "x" else "./"
        if r.endswith("/x"):
            r = r[:-1]
    return r


# ------------------------------------------------------------------ CSS
css_queue, css_done = [], set()
asset_queue = set()

URL_IN_CSS = re.compile(r"url\(\s*(['\"]?)([^)'\"]+)\1\s*\)")
IMPORT_IN_CSS = re.compile(r"@import\s+(['\"])([^'\"]+)\1")


def process_css(path):
    code, body = curl(ORIGIN + path)
    if code != 200:
        fetched[path] = False
        return []
    text = body.decode("utf-8", "replace")
    found = []

    def fix(m, grp=2):
        raw = m.group(grp).strip()
        if raw.startswith(("data:", "#", "about:")):
            return m.group(0)
        absu = urljoin(ORIGIN + path, raw)
        sp = urlsplit(absu)
        if not re.fullmatch(r"(www\.)?rosadeorobakery\.com", sp.netloc):
            return m.group(0)
        found.append(sp.path)
        new = rel(path, sp.path) + ("#" + sp.fragment if sp.fragment else "")
        return m.group(0).replace(m.group(grp), new)

    text = URL_IN_CSS.sub(fix, text)
    text = IMPORT_IN_CSS.sub(fix, text)
    save(path, text.encode("utf-8"))
    fetched[path] = True
    return found


def fetch_asset(path):
    if os.path.exists(local_path(path)) and os.path.getsize(local_path(path)) > 0:
        fetched[path] = True
        return
    code, body = curl(ORIGIN + path)
    if code == 200 and body:
        save(path, body)
        fetched[path] = True
    else:
        fetched[path] = False


# ------------------------------------------------------------------ HTML
def collect_and_rewrite(page_path, text, pages):
    """reescribe URLs absolutas del sitio a relativas; devuelve html"""
    def classify(path_q):
        sp = urlsplit(path_q)
        path = sp.path or "/"
        frag = "#" + sp.fragment if sp.fragment else ""
        if is_asset(path):
            asset_queue.add(path)
            return rel(page_path, path) + frag
        if path.startswith("/wp-content/") and path.endswith("/"):
            return rel(page_path, path)
        norm = path if path.endswith("/") else path + "/"
        if norm in pages and (not sp.query or sp.query.startswith("product=")):
            return rel(page_path, norm) + ("?" + sp.query if sp.query else "") + frag
        unresolved.setdefault(path_q, set()).add(page_path)
        return None

    def plain(m):
        tail = m.group(1) or "/"
        new = classify(htmlmod.unescape(tail))
        return new if new is not None else "#"

    def escaped(m):
        tail = m.group(1).replace("\\/", "/")
        new = classify(tail)
        if new is None:
            return m.group(0)
        return new.replace("/", "\\/")

    text = re.sub(r"https?:\\/\\/(?:www\.)?rosadeorobakery\.com((?:\\/[^\"'&\s<>\\]*)*)", escaped, text)
    text = re.sub(HOST_RE + r"(/[^\s\"'<>)\\]*)?", plain, text)
    return text


def clean_html(text):
    text = DROP_LINK_REL.sub("", text)
    text = re.sub(r"<meta\b[^>]*name=[\"']generator[\"'][^>]*>", "", text)

    def css_link(m):
        return "" if DROP_CSS_HREF.search(m.group(0)) else m.group(0)
    text = re.sub(r"<link\b[^>]*rel=[\"']stylesheet[\"'][^>]*>", css_link, text)

    def script(m):
        attrs, body = m.group(1), m.group(2)
        if "application/ld+json" in attrs:
            return m.group(0)
        src = re.search(r"src=[\"']([^\"']+)", attrs)
        if src:
            return "" if DROP_SCRIPT_SRC.search(src.group(1)) else m.group(0)
        return "" if DROP_INLINE.search(body) else m.group(0)
    text = re.sub(r"<script\b([^>]*)>(.*?)</script>", script, text, flags=re.S)
    # estilos del emoji de WP y pixel de estadísticas
    text = re.sub(r"<noscript><img[^>]*pixel\.wp\.com[^>]*></noscript>", "", text)
    text = re.sub(r"<a\b[^>]*cdn-cgi/content[^>]*>.*?</a>", "", text, flags=re.S)
    # ficha de producto: "Add to cart" -> enlace a contacto
    title = re.search(r'<h1 class="product_title[^>]*>(.*?)</h1>', text, re.S)
    if title:
        from urllib.parse import quote
        name = htmlmod.unescape(re.sub(r"<[^>]+>", "", title.group(1))).strip()
        link = ('<a class="button alt static-inquire" href="https://www.rosadeorobakery.com/contact-01/'
                '?product=' + quote(name) + '">Request a quote</a>')
        text = re.sub(r'<form class="cart".*?</form>', lambda m: link, text, count=1, flags=re.S)
    # formulario de contacto sin servidor (lo maneja static.js)
    text = re.sub(r'(<form\b)[^>]*(class="wpcf7-form[^>]*>)', r'\1 action="#" method="get" \2', text)
    text = re.sub(r'<fieldset class="hidden-fields-container">.*?</fieldset>', '', text, flags=re.S)
    # entrada "My account" del menú
    text = re.sub(r'<li\b[^>]*menu-item[^>]*>\s*<a\b[^>]*my-account[^>]*>.*?</a>\s*</li>', '', text, flags=re.S)
    text = re.sub(r"""(["'])//fonts\.googleapis\.com""", r"\1https://fonts.googleapis.com", text)
    # quitar ?ver= de recursos locales
    text = re.sub(r"(\.(?:css|js))\?ver=[^\"'\s]+", r"\1", text)
    return text


def protect(text):
    """saca del reescrito lo que debe conservar URL absoluta (canonical, og, json-ld)"""
    kept = []

    def stash(m):
        kept.append(m.group(0))
        return f"\x00KEEP{len(kept) - 1}\x00"
    text = re.sub(r"<link\b[^>]*rel=[\"']canonical[\"'][^>]*>", stash, text)
    text = re.sub(r"<meta\b[^>]*(?:property|name)=[\"'](?:og:|twitter:)[^>]*>", stash, text)
    text = re.sub(r"<script\b[^>]*application/ld\+json[^>]*>.*?</script>", stash, text, flags=re.S)
    return text, kept


def restore(text, kept):
    return re.sub(r"\x00KEEP(\d+)\x00", lambda m: kept[int(m.group(1))], text)


def main():
    # 1. lista de páginas: semillas + productos del sitemap + paginación
    pages = set(SEED_PAGES)
    _, sm = curl(ORIGIN + "/product-sitemap.xml")
    for loc in re.findall(r"<loc>([^<]+)</loc>", sm.decode()):
        p = urlsplit(loc).path
        if p.startswith("/product/"):
            pages.add(p)
    raw = {}
    todo = list(pages)
    while todo:
        with ThreadPoolExecutor(3) as ex:
            res = list(ex.map(lambda p: (p, curl(ORIGIN + p)), todo))
        todo = []
        for p, (code, body) in res:
            if code != 200:
                print("!! página", p, code)
                pages.discard(p)
                continue
            raw[p] = body.decode("utf-8", "replace")
            for m in re.finditer(HOST_RE + r"(/(?:shop|product-category/[\w-]+)/page/\d+/)", raw[p]):
                if m.group(1) not in pages:
                    pages.add(m.group(1))
                    todo.append(m.group(1))
    print("páginas:", len(pages))

    # 2. limpiar + reescribir
    for p, text in raw.items():
        text = clean_html(text)
        text, kept = protect(text)
        for k in kept:  # og:image etc. también se descargan
            for m in re.finditer(HOST_RE + r"(/[^\s\"'<>)\\]+)", k):
                if is_asset(urlsplit(m.group(1)).path):
                    asset_queue.add(urlsplit(m.group(1)).path)
        text = collect_and_rewrite(p, text, pages)
        root = rel(p, "/")
        root = "" if root == "./" else root
        text = text.replace("</head>", f'<link rel="stylesheet" href="{root}static/static.css">\n</head>', 1)
        text = text.replace("</body>", f'<script src="{root}static/static.js"></script>\n</body>', 1)
        text = restore(text, kept)
        save(p, text.encode("utf-8"))

    # 3. recursos (css recursivo)
    done = set()
    while True:
        pending = [a for a in asset_queue if a not in done]
        if not pending:
            break
        done.update(pending)
        css = [a for a in pending if a.lower().endswith(".css")]
        other = [a for a in pending if not a.lower().endswith(".css")]
        with ThreadPoolExecutor(3) as ex:
            for found in ex.map(process_css, css):
                asset_queue.update(found)
            list(ex.map(fetch_asset, other))
    # fragmentos diferidos de Elementor (webpack)
    chunks = []
    for rt in ("/wp-content/plugins/elementor/assets/js/webpack.runtime.min.js",
               "/wp-content/plugins/elementor-pro/assets/js/webpack-pro.runtime.min.js"):
        lp = local_path(rt)
        if os.path.exists(lp):
            for name in set(re.findall(r'"([\w.-]+\.bundle\.min\.js)"', open(lp).read())):
                chunks.append(os.path.dirname(rt) + "/" + name)
    E = "/wp-content/plugins/elementor/assets/lib/"
    chunks += [E + "dialog/dialog.min.js", E + "share-link/share-link.min.js", E + "swiper/v8/swiper.min.js",
               E + "swiper/swiper.min.js", E + "e-gallery/js/e-gallery.min.js"]
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(fetch_asset, chunks))
    ok = sum(1 for v in fetched.values() if v)
    print("recursos ok:", ok, "fallidos:", [k for k, v in fetched.items() if not v])
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "unresolved.json"), "w") as f:
        json.dump({k: sorted(v)[:3] for k, v in sorted(unresolved.items())}, f, indent=1, ensure_ascii=False)
    print("enlaces internos no copiados:", len(unresolved))


main()
