#!/usr/bin/env python3
"""Ajoute les nouveaux tirages Euromillions à tirages.json.
Source principale : euromillion-ai.eu ; contrôle croisé : euromillions.api.pedromealha.dev.
Un tirage n'est ajouté que s'il est valide, tombe un mardi ou un vendredi, et
ne contredit pas l'autre source. Les tirages déjà présents ne sont jamais modifiés."""
import datetime, html, json, re, sys, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; euromillions-checker)"}
MOIS = {'janv.':1,'févr.':2,'mars':3,'avr.':4,'mai':5,'juin':6,'juil.':7,'août':8,
        'sept.':9,'oct.':10,'nov.':11,'déc.':12}

def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode('utf-8', 'ignore')

def valide(d):
    n, s = d['numbers'], d['stars']
    return (len(set(n)) == 5 and all(1 <= x <= 50 for x in n) and
            len(set(s)) == 2 and all(1 <= x <= 12 for x in s) and
            datetime.date.fromisoformat(d['date']).weekday() in (1, 4))

def source_ai(annee):
    t = get(f"https://euromillion-ai.eu/tirage-euromillions/{annee}")
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', t, flags=re.S)
    t = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t)))
    pat = re.compile(r'(?:lun|mar|mer|jeu|ven|sam|dim)\. (\d{1,2}) (\S+) ' + str(annee) +
                     r' ((?:\d{1,2} ){5})(\d{1,2}) (\d{1,2}) ')
    out = {}
    for m in pat.finditer(t):
        if m.group(2) not in MOIS:
            continue
        date = datetime.date(annee, MOIS[m.group(2)], int(m.group(1))).isoformat()
        out[date] = {"date": date, "numbers": sorted(map(int, m.group(3).split())),
                     "stars": sorted([int(m.group(4)), int(m.group(5))])}
    return out

def source_api(annee):
    j = json.loads(get(f"https://euromillions.api.pedromealha.dev/v1/draws?year={annee}"))
    if not isinstance(j, list):
        j = j.get('draws') or j.get('data') or []
    out = {}
    for d in j:
        date = str(d.get('date') or d.get('drawn_at') or '')[:10]
        try:
            out[date] = {"date": date, "numbers": sorted(int(x) for x in d.get('numbers', [])),
                         "stars": sorted(int(x) for x in d.get('stars', []))}
        except (TypeError, ValueError):
            pass
    return out

def main(chemin):
    try:
        actuels = {d['date']: d for d in json.load(open(chemin, encoding='utf-8'))}
    except FileNotFoundError:
        actuels = {}
    today = datetime.date.today()
    annees = sorted({today.year, (today - datetime.timedelta(days=10)).year})
    ai, api = {}, {}
    for a in annees:
        try:
            ai.update(source_ai(a))
        except Exception as e:
            print(f"::warning::euromillion-ai.eu indisponible ({a}) : {e}")
        try:
            api.update(source_api(a))
        except Exception as e:
            print(f"API de contrôle indisponible ({a}) : {e}")
    ajoutes = []
    for date in sorted(set(ai) | set(api)):
        if date in actuels:
            continue
        d = ai.get(date) or api.get(date)
        autre = api.get(date) if date in ai else None
        if not valide(d):
            print(f"::warning::{date} ignoré : données invalides {d}")
            continue
        if autre and (autre['numbers'], autre['stars']) != (d['numbers'], d['stars']):
            print(f"::warning::{date} ignoré : les deux sources ne concordent pas {d} / {autre}")
            continue
        actuels[date] = d
        ajoutes.append(date)
    L = sorted(actuels.values(), key=lambda x: x['date'])
    with open(chemin, 'w', encoding='utf-8') as f:
        f.write("[\n" + ",\n".join(json.dumps(x, separators=(',', ':')) for x in L) + "\n]\n")
    print(f"{len(ajoutes)} nouveau(x) tirage(s) : {', '.join(ajoutes) or 'aucun'} ; total {len(L)} ; dernier {L[-1]['date'] if L else '-'}")

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'tirages.json')
