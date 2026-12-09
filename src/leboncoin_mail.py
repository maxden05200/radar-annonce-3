"""Lecture IMAP des alertes Leboncoin, sans modifier les messages."""
import os
import sys
import imaplib
import ssl
import subprocess
import re
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
from datetime import datetime, timedelta
from html import unescape
from bs4 import BeautifulSoup

SENDER = 'alerte@recherche.leboncoin.fr'

def parse(raw, cfg):
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    if parseaddr(str(msg.get('From', '')))[1].lower() != SENDER:
        return []
    plain = msg.get_body(preferencelist=('plain',))
    html = msg.get_body(preferencelist=('html',))
    if not plain or not html:
        return []
    text = plain.get_content()
    markup = unescape(html.get_content())
    subject = str(msg.get('Subject', ''))
    grouped = re.fullmatch(r'(Voitures|Motos)\s*:\s*(\d+)\s+nouveaux résultats', subject, re.I)
    if grouped:
        kind = 'Voiture' if grouped[1].lower() == 'voitures' else 'Moto'
        soup = BeautifulSoup(html.get_content(), 'html.parser')
        results = {}
        for a in soup.find_all('a', href=True):
            link = re.match(r'^https://www\.leboncoin\.fr/vi/(\d+)\.htm(?:[?#]|$)', a['href'])
            if not link:
                continue
            fields = list(a.stripped_strings)
            if len(fields) != 3:
                continue
            title, price_text, location = fields
            price = re.fullmatch(r'([\d\s]+)\s*€', price_text)
            city = re.fullmatch(r'(.+?)\s+\d{5}', location)
            if not price or not city:
                continue
            row = a.find_parent('tr')
            image = re.search(r'https://img\.leboncoin\.fr/api/v1/lbcpb1/images/[\w/.-]+\?rule=ad-small', str(row)) if row else None
            ident = link[1]
            results[ident] = dict(id='lbc-'+ident, source='Leboncoin', type=kind,
                lifespan_km=300000 if kind=='Voiture' else 100000,
                title=title[:120], price=int(re.sub(r'\D','',price[1])), km=None,
                year=None, city=city[1], url='https://www.leboncoin.fr/vi/'+ident+'.htm',
                image=image[0] if image else None, published=None)
        print(f'[Leboncoin-mail] {kind}: {len(results)} fiches dans une alerte de {grouped[2]} resultats (zone de la recherche mail)')
        return list(results.values())
    home = cfg['home']
    pattern = r'(?im)^\s*(Voitures|Motos)\s*,\s*' + re.escape(home['city']) + r'\s*\(' + re.escape(str(home['zipcode'])) + r'\)\s*\+\s*' + str(home['radius_km']) + r'\s*km\b'
    category = re.search(pattern, text)
    if not category:
        return []
    kind = 'Voiture' if category[1].lower() == 'voitures' else 'Moto'
    ids = set(re.findall(r'https://www\.leboncoin\.fr/vi/(\d+)\.htm', markup))
    subject = str(msg.get('Subject', ''))
    m = re.search(r'vous propose\s+(.+?)\s+à\s+([\d\s]+)\s*€\s+à\s+(.+?)\s*\(\d{5}\)\s*$', subject, re.I)
    if len(ids) != 1 or not m:
        return []
    price = int(re.sub(r'\D', '', m[2]))
    city = m[3].strip()
    details = next((line.strip() for line in text.splitlines() if line.strip().startswith(city + ' ·')), '')
    year = re.search(r'·\s*((?:19|20)\d{2})\s*·', details)
    km = re.search(r'·\s*([\d \u00a0\u202f]+)\s*km\b', details)
    image = re.search(r'https://img\.leboncoin\.fr/api/v1/lbcpb1/images/[\w/.-]+\?rule=ad-image', markup)
    ident = next(iter(ids))
    return [dict(id='lbc-'+ident, source='Leboncoin', type=kind,
                 lifespan_km=300000 if kind=='Voiture' else 100000,
                 title=m[1].strip()[:120], price=price,
                 km=int(re.sub(r'\D','',km[1])) if km else None,
                 year=int(year[1]) if year else None, city=city,
                 url='https://www.leboncoin.fr/vi/'+ident+'.htm',
                 image=image[0] if image else None, published=None)]

def fetch(cfg, debug=False):
    ads = {}
    mail = None
    skipped = 0
    try:
        account = os.environ.get('ICLOUD_EMAIL') or cfg['leboncoin_mail'].get('account')
        password = os.environ.get('ICLOUD_PASSWORD')
        if sys.platform == 'darwin' and not password:
            args = ['security', 'find-generic-password', '-s', 'Radar-Leboncoin']
            if account:
                args += ['-a', account]
            else:
                info = subprocess.check_output(args, text=True, stderr=subprocess.STDOUT)
                match = re.search(r'"acct"<blob>="([^"]+)"', info)
                if not match:
                    raise RuntimeError('Compte trousseau introuvable')
                account = match[1]
                args += ['-a', account]
            password = subprocess.check_output(args + ['-w'], text=True).strip()
        if not account or not password:
            raise RuntimeError('Identifiants iCloud manquants')
        mail = imaplib.IMAP4_SSL('imap.mail.me.com', 993, ssl_context=ssl.create_default_context(), timeout=30)
        mail.login(account, password)
        del password
        if mail.select('INBOX', readonly=True)[0] != 'OK':
            raise RuntimeError('INBOX inaccessible')
        date = datetime.now() - timedelta(days=int(cfg['leboncoin_mail'].get('days', 30)))
        since = f'{date.day:02d}-'+('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[date.month-1])+f'-{date.year}'
        status, data = mail.uid('search', None, 'FROM', '"'+SENDER+'"', 'SINCE', since)
        if status != 'OK':
            raise RuntimeError('Recherche IMAP impossible')
        for uid in data[0].split():
            status, parts = mail.uid('fetch', uid, '(BODY.PEEK[])')
            if status != 'OK':
                skipped += 1
                continue
            raw = next((p[1] for p in parts if isinstance(p, tuple)), None)
            try:
                parsed = parse(raw, cfg) if raw else []
                if not parsed:
                    skipped += 1
                for ad in parsed:
                    ads[ad['id']] = ad
            except Exception:
                skipped += 1
    except Exception as exc:
        print('[Leboncoin-mail] erreur : '+type(exc).__name__+' (verifier les identifiants iCloud)')
        if os.environ.get('GITHUB_ACTIONS') == 'true':
            raise RuntimeError('Collecte iCloud impossible') from None
    finally:
        if mail:
            try: mail.logout()
            except Exception: pass
    print(f'[Leboncoin-mail] {len(ads)} annonces uniques, {skipped} alertes ignorees ou non reconnues')
    return list(ads.values())
