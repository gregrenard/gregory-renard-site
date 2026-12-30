#!/usr/bin/env python3
"""
make-privacy-page.py - writes Privacy.html and fr/Privacy.html (a hand-managed page, role "static" in pages.json: no Design source).

Every statement below is a fact about this site's code, checked by verify.sh gate (l) and by the readiness lint's privacy-claims check:
no analytics, no cookies, two localStorage keys (grx_lang, grx-ask-state), Google Fonts, the contact form posting to a Google Apps Script,
hosting on GitHub Pages, no embeds. If the site's data flows change, change this text in the same commit. Two lines are commitments by the
owner rather than facts about the code: how long messages are kept, and deletion on request.

Plain system fonts on purpose: this page must not load anything from a third party. Idempotent. Run from the repo root.
"""
import html, os

UPDATED = {"en": "30 December 2026", "fr": "30 décembre 2026"}
EMAIL = "contact@freedom.ai"

T = {
    "en": {
        "lang": "en", "title": "Privacy", "tab": "Privacy — Gregory Renard", "home": "/", "contact": "/Contact", "other": ("/fr/Privacy", "Français", "fr"),
        "desc": "What gregory-renard.com collects (very little), where it goes, and how to have it removed.", "nav_contact": "Contact", "updated": "Last updated",
        "lead": "This site collects very little. This page says what, where it goes, and how to have it removed.",
        "sections": [
            ("Who is responsible", ["Gregory Renard publishes this site and is responsible for the data described here. Contact: <a href=\"mailto:%s\">%s</a>." % (EMAIL, EMAIL)]),
            ("What this site collects", [
                "<strong>Messages you send.</strong> If you use a contact form (on the Contact page or in the Ask your AI window), the site receives what you type: first name, last name (optional), email address and message. It is used to answer you, and for nothing else. It is kept in a Google Sheet, through a Google Apps Script, which is used to answer messages.",
                "<strong>Nothing else.</strong> There are no analytics, no advertising, no tracking pixels and no cookies on this site.",
                "<strong>Kept in your own browser, never sent to anyone.</strong> Two small settings are stored in your browser's local storage: your language choice, and whether the Ask your AI box is collapsed or open. You can clear them from your browser settings."]),
            ("Services involved", [
                "<strong>GitHub Pages</strong> hosts this site. Like any web host, GitHub receives your IP address and the usual details of each request.",
                "<strong>Google Fonts</strong> supplies the typefaces of most pages. Your browser requests them from Google, which therefore receives your IP address. This page uses your system's fonts and loads nothing from a third party.",
                "<strong>Google (Apps Script and Sheets)</strong> stores the contact messages described above.",
                "<strong>Links to other sites</strong> (LinkedIn, YouTube, X, Wikipedia, GitHub and others) are plain links: nothing is loaded from them until you click, and their own policies apply from then on. The site embeds no videos and no social widgets."]),
            ("The Ask your AI buttons", [
                "The buttons for Claude, ChatGPT, Gemini and Perplexity open your own assistant in a new tab, with a prepared prompt. This site sends nothing to those services and receives nothing back: what happens next is between you and the assistant you chose, under its own privacy policy.",
                "An assistant may offer you a link that opens the contact form already filled in. The details in that link sit after the # sign, which browsers never send to a server; the page reads them to fill the form and removes them from the address bar. Nothing is sent until you press the send button."]),
            ("How long messages are kept", ["Messages are kept for as long as needed to answer you and follow up, and are deleted when you ask."]),
            ("Your rights", ["You can ask what is held about you, and have it corrected or deleted, by writing to <a href=\"mailto:%s\">%s</a>. If you live in the European Union or the United Kingdom, you can also complain to your data protection authority." % (EMAIL, EMAIL)]),
            ("Changes", ["If this changes, this page is updated and the date above changes."]),
        ],
    },
    "fr": {
        "lang": "fr", "title": "Confidentialité", "tab": "Confidentialité — Gregory Renard", "home": "/fr/", "contact": "/fr/Contact", "other": ("/Privacy", "English", "en"),
        "desc": "Ce que gregory-renard.com collecte (très peu), où cela va, et comment le faire supprimer.", "nav_contact": "Contact", "updated": "Dernière mise à jour",
        "lead": "Ce site collecte très peu de choses. Cette page dit lesquelles, où elles vont, et comment les faire supprimer.",
        "sections": [
            ("Qui est responsable", ["Gregory Renard publie ce site et est responsable des données décrites ici. Contact : <a href=\"mailto:%s\">%s</a>." % (EMAIL, EMAIL)]),
            ("Ce que ce site collecte", [
                "<strong>Les messages que vous envoyez.</strong> Si vous utilisez un formulaire de contact (sur la page Contact ou dans la fenêtre Ask your AI), le site reçoit ce que vous saisissez : prénom, nom (facultatif), adresse e-mail et message. Ces informations servent à vous répondre, et à rien d'autre. Elles sont conservées dans un Google Sheet, via un Google Apps Script, qui sert à répondre aux messages.",
                "<strong>Rien d'autre.</strong> Ce site n'a ni mesure d'audience, ni publicité, ni pixel de suivi, ni cookie.",
                "<strong>Conservé dans votre propre navigateur, jamais envoyé à personne.</strong> Deux petits réglages sont enregistrés dans le stockage local de votre navigateur : votre choix de langue, et l'état réduit ou ouvert de l'encart Ask your AI. Vous pouvez les effacer depuis les réglages de votre navigateur."]),
            ("Services impliqués", [
                "<strong>GitHub Pages</strong> héberge ce site. Comme tout hébergeur, GitHub reçoit votre adresse IP et les informations habituelles de chaque requête.",
                "<strong>Google Fonts</strong> fournit les polices de la plupart des pages. Votre navigateur les demande à Google, qui reçoit donc votre adresse IP. Cette page utilise les polices de votre système et ne charge rien chez un tiers.",
                "<strong>Google (Apps Script et Sheets)</strong> conserve les messages de contact décrits ci-dessus.",
                "<strong>Les liens vers d'autres sites</strong> (LinkedIn, YouTube, X, Wikipedia, GitHub et d'autres) sont de simples liens : rien n'est chargé depuis ces sites tant que vous ne cliquez pas, et leurs propres règles s'appliquent ensuite. Le site n'intègre aucune vidéo ni aucun module de réseau social."]),
            ("Les boutons Ask your AI", [
                "Les boutons Claude, ChatGPT, Gemini et Perplexity ouvrent votre propre assistant dans un nouvel onglet, avec un message préparé. Ce site n'envoie rien à ces services et n'en reçoit rien : la suite se passe entre vous et l'assistant que vous avez choisi, selon sa propre politique de confidentialité.",
                "Un assistant peut vous proposer un lien qui ouvre le formulaire de contact déjà rempli. Les informations de ce lien se trouvent après le signe #, que les navigateurs n'envoient jamais à un serveur ; la page les lit pour remplir le formulaire et les retire de la barre d'adresse. Rien n'est envoyé tant que vous n'appuyez pas sur le bouton d'envoi."]),
            ("Durée de conservation des messages", ["Les messages sont conservés le temps nécessaire pour vous répondre et assurer le suivi, et supprimés sur simple demande."]),
            ("Vos droits", ["Vous pouvez demander ce qui est conservé à votre sujet, le faire corriger ou supprimer, en écrivant à <a href=\"mailto:%s\">%s</a>. Si vous vivez dans l'Union européenne ou au Royaume-Uni, vous pouvez aussi saisir votre autorité de protection des données." % (EMAIL, EMAIL)]),
            ("Modifications", ["Si cela change, cette page est mise à jour et la date ci-dessus change."]),
        ],
    },
}

CSS = ("body{margin:0;background:#F1ECE1;color:#172139;font:17px/1.65 -apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif}"
       "a{color:#94731B}header,main,footer{max-width:720px;margin:0 auto;padding:0 24px}"
       "header{display:flex;justify-content:space-between;align-items:center;padding-top:28px;padding-bottom:12px;border-bottom:1px solid rgba(23,33,57,.12)}"
       ".brand{font:700 17px Georgia,'Times New Roman',serif;color:#172139;text-decoration:none}nav a{margin-left:20px;font-size:15px}"
       "h1{font:600 42px/1.1 Georgia,'Times New Roman',serif;margin:44px 0 12px}h2{font:600 24px/1.2 Georgia,'Times New Roman',serif;margin:40px 0 8px}"
       "p{margin:10px 0}.lead{font-size:19px}.meta{color:rgba(23,33,57,.6);font-size:15px}footer{padding-top:40px;padding-bottom:56px;color:rgba(23,33,57,.6);font-size:15px}")


def page(lang):
    t = T[lang]
    en, fr = "https://gregory-renard.com/Privacy", "https://gregory-renard.com/fr/Privacy"
    me = en if lang == "en" else fr
    body = "".join("<h2>%s</h2>\n%s\n" % (h, "\n".join("<p>%s</p>" % p for p in ps)) for h, ps in t["sections"])
    return """<!doctype html>
<html lang="%(lang)s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(tab)s</title>
<meta name="description" content="%(desc)s">
<link rel="canonical" href="%(me)s">
<link rel="alternate" hreflang="en" href="%(en)s">
<link rel="alternate" hreflang="fr" href="%(fr)s">
<link rel="alternate" hreflang="x-default" href="%(en)s">
<meta property="og:title" content="%(tab)s">
<meta property="og:description" content="%(desc)s">
<meta property="og:url" content="%(me)s">
<meta property="og:type" content="website">
<meta property="og:locale" content="%(locale)s">
<style>%(css)s</style>
</head>
<body>
<header><a class="brand" href="%(home)s">Gregory Renard</a><nav><a href="%(contact)s">%(nav_contact)s</a><a href="%(oh)s" hreflang="%(ol)s">%(on)s</a></nav></header>
<main>
<h1>%(title)s</h1>
<p class="lead">%(lead)s</p>
<p class="meta">%(updated)s : %(date)s</p>
%(body)s</main>
<footer><a href="%(home)s">gregory-renard.com</a></footer>
<script src="/webmcp.js" defer></script>
</body>
</html>
""" % {"lang": t["lang"], "tab": html.escape(t["tab"]), "desc": html.escape(t["desc"]), "me": me, "en": en, "fr": fr, "locale": "en_US" if lang == "en" else "fr_FR", "css": CSS,
       "home": t["home"], "contact": t["contact"], "nav_contact": t["nav_contact"], "oh": t["other"][0], "on": t["other"][1], "ol": t["other"][2],
       "title": t["title"], "lead": t["lead"], "updated": t["updated"], "date": UPDATED[lang], "body": body}


def main():
    os.makedirs("fr", exist_ok=True)
    for lang, path in (("en", "Privacy.html"), ("fr", os.path.join("fr", "Privacy.html"))):
        new = page(lang)
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if old != new:
            open(path, "w", encoding="utf-8", newline="").write(new)
            print("  wrote", path)
    print("privacy pages ok")


if __name__ == "__main__":
    main()
