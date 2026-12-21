#!/usr/bin/env python3
"""Documentation des exemples .ga : documentation/exemples/exemples.html (+ exemples.json).

    python source_python/gen_doc_exemples.py [--verifier]

Pour chaque examples/*.ga (sauf les fichiers produits foo_.ga) :
  1. pre-compilation par gaparser2 dans une copie temporaire du dossier examples (rien n'est ecrit
     dans examples/), puis compilation par ga_tools (un processus par fichier, ga_tools ne compile
     qu'une fois par processus) : RAM assemblee, decodage par slots, symboles, registres de depart,
     pour une ou deux puces ;
  2. decoupage du source en noeuds et en blocs (le code avant le premier mot, puis chaque `: mot`) ;
  3. lecture des explications dans documentation/exemples/annotations/<nom>.json :
        { "titre", "categorie", "resume", "lancement", "resultat",
          "noeuds": { "<noeud>": { "role": "...", "code": { "<bloc>": "explication" } } },
          "a_retenir": [ "..." ] }
     <noeud> = "708", "702-707", ou "target:1" / "host:701" pour un fichier a deux puces ;
     <bloc> = nom du mot (`main`, `send` ...), "_debut" pour le code avant le premier mot.
     Dans les textes, `code` et **gras** sont mis en forme.
Le JSON produit (exemples.json) reprend tout : source decoupe, explications, code compile. C'est
la base prevue pour un simulateur ou un debugger.
"""
import glob
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, 'examples')
LIBRARIES = os.path.join(ROOT, 'Libraries')
OUTDIR = os.path.join(ROOT, 'documentation', 'exemples')
ANNOT = os.path.join(OUTDIR, 'annotations')
GAPARSER2 = os.path.join(ROOT, 'ga144_script', 'windows' if os.name == 'nt' else 'linux',
                         'gaparser2.exe' if os.name == 'nt' else 'gaparser2')

# compilation d'un fichier, dans un processus a part ; ecrit le JSON des puces sur stdout
COMPILE = r'''
import contextlib, io, json, os, sys
import ga_tools
path = sys.argv[1]
ga_tools.optimize_0(True)
ga_tools.optimize_plus(True)
ga_tools.set_baud(460800)   # unext_baud des mots serie (valeur par defaut de ga)
os.chdir(os.path.dirname(path))
out = io.StringIO()
try:
    with contextlib.redirect_stdout(out):
        ga_tools.include_file(os.path.basename(path))
        ga_tools.do_compile()
        chips = {name: ga_tools.chip_json(chip) for name, chip in ga_tools.get_chips().items()}
    res = {'chips': chips}
except BaseException as e:
    res = {'erreur': (out.getvalue() + '\n' + repr(e)).strip()[-1500:]}
sys.stdout.write(json.dumps(res, default=str))
'''

CATEGORIES = [  # (categorie, prefixes des noms de fichiers) pour les exemples sans annotation
    ('Premiers pas', ('fibonacci', 'counter', 'variables', 'square_waves', 'racecar', 'blink500',
                      'candle', 'multiport', 'port-execution', 'portpoll', 'fast-ram', '3-node')),
    ('Liaison série et terminal', ('708', '600serial', 'echo', 'test708', 'sync', 'interp708')),
    ('LED, bouton et broches', ('led', 'bouton', 'wakeup', 'onewire', '715crystal')),
    ('Relais (ROM relay)', ('relay',)),
    ('Analogique (ADC, DAC, filtres)', ('adc', 'dac', 'fir', 'iir', 'hmm')),
    ('Audio I2S (micro INMP441)', ('i2s', 'spectre')),
    ('I2C (BMP280)', ('i2c',)),
    ('Mémoire flash et SRAM', ('flash', 'spiflash', 'sram')),
    ('Carte EVB002 (Host et Target)', ('target', 'bridge', 'serdes', 'delayline')),
    ('Ganglia (AN017)', ('ganglia',)),
]


def categorie_auto(stem):
    for cat, prefixes in CATEGORIES:
        if stem.startswith(prefixes):
            return cat
    return 'Divers'


def compile_example(tmp, name):
    """pre-compile name (dans tmp) avec gaparser2, puis compile le foo_.ga avec ga_tools"""
    stem = name[:-3]
    r = subprocess.run([GAPARSER2, '-dl', LIBRARIES, '-d', tmp, '-f', name],
                       capture_output=True, text=True, cwd=tmp)
    pre = os.path.join(tmp, stem + '_.ga')
    if not os.path.exists(pre):
        return {'erreur': 'gaparser2 : ' + (r.stdout + r.stderr).strip()[-800:]}
    r = subprocess.run([sys.executable, '-c', COMPILE, pre], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {'erreur': (r.stdout + r.stderr).strip()[-1500:]}


# ---------------------------------------------------------------- source -> noeuds et blocs
def split_source(text):
    """retourne (commentaire d'en-tete, [noeud]), noeud = {cle, chip, nom, blocs: [{cle, lignes}]}
    Les lignes de commentaire qui precedent un mot sont rattachees a ce mot."""
    lines = text.splitlines()
    header, nodes, chip = [], [], None
    node, pending = None, []

    def add_block(key):
        node['blocs'].append({'cle': key, 'lignes': []})

    library = not re.search(r'^\s*node\s', text, re.M)
    for line in lines:
        s = line.strip()
        tokens = s.split()
        if node is None and library and s and not s.startswith('\\'):
            # bibliotheque (pas de ligne node) : tout son code va dans un pseudo-noeud
            node = {'cle': 'bibliotheque', 'chip': None, 'nom': 'bibliothèque', 'blocs': []}
            nodes.append(node)
        if node is None and not (tokens and tokens[0] in ('node', 'chip')):
            header.append(line)
            continue
        if tokens and tokens[0] == 'chip':
            chip = tokens[1] if len(tokens) > 1 else None
            continue
        if tokens and tokens[0] == 'node':
            nom = tokens[1] if len(tokens) > 1 else '?'
            node = {'cle': (chip + ':' + nom) if chip and chip_count(text) > 1 else nom,
                    'chip': chip, 'nom': nom, 'blocs': []}
            nodes.append(node)
            pending = []
            rest = s.split('\\')[0].split()[2:]   # directive sur la ligne node (node 505 /p east)
            if rest:
                add_block('_debut')
                node['blocs'][-1]['lignes'].append(line)
            continue
        if s.startswith('\\') or s == '':
            pending.append(line)
            continue
        if tokens and tokens[0] == ':':
            add_block(tokens[1] if len(tokens) > 1 else '?')
        elif not node['blocs']:
            add_block('_debut')
        node['blocs'][-1]['lignes'].extend(pending + [line])
        pending = []
    if node is not None and pending and node['blocs']:
        node['blocs'][-1]['lignes'].extend(pending)
    for n in nodes:  # lignes vides de fin de bloc
        for b in n['blocs']:
            while b['lignes'] and not b['lignes'][-1].strip():
                b['lignes'].pop()
    return '\n'.join(header).strip('\n'), nodes


def chip_count(text):
    return len(set(re.findall(r'^\s*chip\s+(\S+)', text, re.M)))


def node_range(nom):
    """'702-707' -> [702..707] (meme ligne), '600-100' -> [600, 500 .. 100] (meme colonne),
    '1-16,202-216' -> les deux plages, '708' -> [708]"""
    out = []
    for part in nom.split(','):
        m = re.fullmatch(r'(\d+)-(\d+)', part)
        if not m:
            out += [int(part)] if part.isdigit() else []
            continue
        a, b = int(m.group(1)), int(m.group(2))
        step = 1 if a // 100 == b // 100 else 100 if a % 100 == b % 100 else None
        if step is None:
            out += [a, b]
        else:
            out += list(range(a, b + 1, step)) if a <= b else list(range(a, b - 1, -step))
    return out


# ---------------------------------------------------------------- HTML
def fmt(text):
    """texte d'explication : `code`, **gras**, paragraphes separes par une ligne vide"""
    if not text:
        return ''
    if isinstance(text, list):
        text = '\n\n'.join(text)
    out = []
    for para in text.split('\n\n'):
        p = html.escape(para)
        codes = []   # le code d'abord, pour qu'un * dans le code ne gene pas le gras
        p = re.sub(r'`([^`]+)`', lambda m: codes.append(m.group(1)) or '\x00%d\x00' % (len(codes) - 1), p)
        p = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', p)
        p = re.sub('\x00(\\d+)\x00', lambda m: '<code>%s</code>' % codes[int(m.group(1))], p)
        out.append('<p>' + p.replace('\n', '<br>') + '</p>')
    return ''.join(out)


def colorize(code):
    """coloration simple du ga : commentaires, definitions, nombres, mots de controle"""
    res = []
    for line in code.split('\n'):
        m = re.match(r'^(\s*)(\\.*)$', line)
        if m:
            res.append(m.group(1) + '<span class="c">' + html.escape(m.group(2)) + '</span>')
            continue
        idx = line.find(' \\ ')
        tail = ''
        if idx >= 0:
            tail = '<span class="c">' + html.escape(line[idx:]) + '</span>'
            line = line[:idx]
        parts = re.split(r'(\s+)', line)
        out, after_colon = [], False
        for p in parts:
            if not p or p.isspace():
                out.append(p)
                continue
            e = html.escape(p)
            if after_colon:
                out.append('<span class="d">' + e + '</span>')
                after_colon = False
            elif p == ':':
                out.append('<span class="k">:</span>')
                after_colon = True
            elif re.fullmatch(r'-?(0x[0-9a-fA-F]+|\d+)', p):
                out.append('<span class="n">' + e + '</span>')
            elif p in ('for', 'next', 'unext', 'if', '-if', 'then', 'begin', 'until', '-until',
                       ';', 'while', '-while', 'ahead', 'leap', 'end', 'again'):
                out.append('<span class="k">' + e + '</span>')
            elif p in ('node', 'include', 'chip', 'wire', ','):
                out.append('<span class="k">' + e + '</span>')
            else:
                out.append(e)
        res.append(''.join(out) + tail)
    return '\n'.join(res)


def slots_text(entry):
    if isinstance(entry, list):
        return ' '.join(str(x) for x in entry)
    return str(entry)


def compiled_node(chips, node):
    """donnees compilees d'un noeud du source (premier noeud de la plage)"""
    if not chips:
        return None
    names = list(chips)
    chip = node['chip'] if node['chip'] in chips else names[0]
    coords = node_range(node['nom'])
    nodes = chips[chip]['nodes']
    for c in coords:
        d = nodes.get(str(c))
        if d:
            return d
    return None


def ram_symbols(d):
    syms = d.get('symbols') or {}
    if isinstance(syms, str):
        try:
            syms = json.loads(syms.replace("'", '"'))
        except ValueError:
            syms = {}
    return {k: v for k, v in syms.items() if isinstance(v, int) and v < 0x40}


def asm_table(d):
    ram, forth = d.get('ram') or [], d.get('forth') or []
    by_addr = {}
    for name, a in ram_symbols(d).items():
        by_addr.setdefault(a, []).append(name)
    rows = []
    for i, word in enumerate(ram):
        label = ' '.join(by_addr.get(i, []))
        f = slots_text(forth[i]) if i < len(forth) else ''
        rows.append('<tr><td class="a">%02X</td><td class="l">%s</td><td class="s">%s</td>'
                    '<td class="h">%05X</td></tr>' % (i, html.escape(label), html.escape(f), word))
    regs = ' · '.join('%s = %s' % (r.upper(), d.get(r)) for r in ('p', 'a', 'b', 'io')
                      if d.get(r) not in (None, 'None'))
    return ('<details class="asm"><summary>Code assemblé : %d mot%s sur 64%s</summary>'
            '<table><tr><th>adr</th><th>mot</th><th>instructions (slots)</th><th>hex</th></tr>%s</table>'
            '</details>' % (len(ram), 's' if len(ram) > 1 else '',
                            (' · départ ' + html.escape(regs)) if regs else '', ''.join(rows)))


def chip_map(chips, nodes_src, ann_nodes):
    """carte 8 x 18 des noeuds utilises (une par puce)"""
    out = []
    for chip in (chips or {None: None}):
        used = {}
        for n in nodes_src:
            if chips and len(chips) > 1 and n['chip'] != chip:
                continue
            for c in node_range(n['nom']):
                role = (ann_nodes.get(n['cle']) or {}).get('role', '')
                used[c] = role
        if chips and chip in chips:
            for c in chips[chip]['nodes']:
                used.setdefault(int(c), '')
        cells = []
        for row in range(7, -1, -1):
            for col in range(18):
                c = row * 100 + col
                if c in used:
                    cells.append('<div class="u" title="%s"><span>%d</span></div>'
                                 % (html.escape('%03d %s' % (c, re.sub('[`*]', '', used[c]))), c))
                else:
                    cells.append('<div></div>')
        title = ('puce ' + chip) if chip and len(chips) > 1 else ''
        out.append('<figure class="map"><div class="grid">%s</div>%s</figure>'
                   % (''.join(cells), ('<figcaption>%s</figcaption>' % html.escape(title)) if title else ''))
    return ''.join(out)


def render_example(ex):
    if ex.get('special') == 'rom':
        return render_rom(ex)
    a = ex['annotations'] or {}
    ann_nodes = a.get('noeuds') or {}
    h = ['<section class="ex" id="%s">' % ex['id']]
    h.append('<header><h2>%s</h2><div class="file">%s</div></header>'
             % (html.escape(a.get('titre') or ex['fichier']), html.escape(ex.get('chemin') or 'examples/' + ex['fichier'])))
    if not ex['annotations']:
        h.append('<p class="todo">Exemple pas encore expliqué : le code source et le code assemblé sont '
                 'affichés tels quels.</p>')
    top = []
    if a.get('resume'):
        top.append('<div class="resume">%s</div>' % fmt(a['resume']))
    elif ex['entete']:
        top.append('<pre class="code head">%s</pre>' % colorize(ex['entete']))
    facts = []
    for k, label in (('lancement', 'Lancement'), ('resultat', 'Résultat attendu'), ('materiel', 'Matériel')):
        if a.get(k):
            facts.append('<dt>%s</dt><dd>%s</dd>' % (label, fmt(a[k])))
    if facts:
        top.append('<dl class="facts">%s</dl>' % ''.join(facts))
    if ex.get('utilisateurs') is not None:
        us = ex['utilisateurs']
        top.append('<div class="users"><strong>Utilisée par</strong> : %s</div>' % (
            ' '.join('<a href="#%s">%s</a>' % (u, html.escape(u)) for u in us) if us else
            '<span class="todo">aucun exemple (inclusion par <code>include</code> ou copie)</span>'))
    carte = '' if ex.get('chemin') else chip_map(ex['chips'], ex['noeuds'], ann_nodes)
    h.append('<div class="top"><div>%s</div>%s</div>' % (''.join(top), carte))
    if ex.get('erreur'):
        h.append('<p class="err">Compilation impossible : <code>%s</code></p>'
                 % html.escape(ex['erreur'].splitlines()[-1] if ex['erreur'] else ''))
    for n in ex['noeuds']:
        an = ann_nodes.get(n['cle']) or {}
        d = compiled_node(ex['chips'], n)
        syms = ram_symbols(d) if d else {}
        label = n['nom'] if not n['chip'] or len(ex['chips'] or {}) < 2 else '%s · %s' % (n['chip'], n['nom'])
        h.append('<div class="node"><h3><span class="nn">%s</span> %s</h3>'
                 % (html.escape(ex.get('libnom') or label if n['cle'] == 'bibliotheque' else 'nœud ' + label), fmt(an.get('role', ''))[3:-4] if an.get('role') else ''))
        codes = an.get('code') or {}
        blocs = n['blocs']
        if an.get('comme'):
            ref = an['comme']
            if ':' in ref:
                ref = '%s (%s)' % (ref.split(':')[1], ref.split(':')[0].capitalize())
            # noeud identique a un autre : ses blocs sans explication propre sont regroupes en un seul,
            # avec un renvoi vers le noeud explique
            if not an.get('role'):
                h[-1] = h[-1].replace('</h3>', '%s</h3>' % html.escape(
                    'même code que le nœud %s' % ref))
            own = [b for b in blocs if b['cle'] in codes]
            rest = [b for b in blocs if b['cle'] not in codes]
            blocs = own
            if rest:
                blocs = own + [{'cle': None, 'lignes': sum((b['lignes'] for b in rest), [])}]
                codes = dict(codes)
                codes[None] = 'Même code que le nœud %s : voir ses explications plus haut.' % ref
        for b in blocs:
            adr = syms.get(b['cle']) if b['cle'] else None
            badge = '<div class="adr">adresse %02X</div>' % adr if adr is not None else ''
            expl = codes.get(b['cle'])
            cls = 'blk' + ('' if expl else ' noexpl')
            h.append('<div class="%s"><div>%s<pre class="code">%s</pre></div><div class="expl">%s</div></div>'
                     % (cls, badge, colorize('\n'.join(b['lignes'])), fmt(expl)))
        if d:
            h.append(asm_table(d))
        h.append('</div>')
    if a.get('a_retenir'):
        h.append('<div class="retenir"><h3>À retenir</h3><ul>%s</ul></div>'
                 % ''.join('<li>%s</li>' % fmt(x)[3:-4] for x in a['a_retenir']))
    h.append('</section>')
    return '\n'.join(h)



# ---------------------------------------------------------------- ROM
# types de ROM (ga_tools/ga144_rom.py) : (titre, variable de ga144_rom, noeuds, bloc cf/etherforth)
ROM_TYPES = [
    ('Nœuds ordinaires : ROM de calcul', 'basic_rom', None, '1418'),
    ('Nœuds analogiques', 'analog_rom', [117, 617, 709, 713, 717], '1432'),
    ('SERDES (liaison rapide entre puces)', 'serdes_boot_rom', [1, 701], '1420'),
    ('Démarrage synchrone', 'sync_boot_rom', [300], '1422'),
    ('Démarrage série asynchrone', 'async_boot_rom', [708], '1424, 1426'),
    ('Démarrage SPI (flash)', 'spi_boot_rom', [705], '1428, 1430'),
    ('Démarrage 1-wire', 'one_wire_rom', [200], '1436'),
    ('Contrôleur mémoire externe : adresses', 'SDRAM_addr_rom', [9], '1320'),
    ('Contrôleur mémoire externe : commande', 'SDRAM_control_rom', [8], '1322'),
    ('Contrôleur mémoire externe : données', 'SDRAM_data_rom', [7], '1324'),
    ('Contrôleur mémoire externe : multiplexeur', 'SDRAM_mux_rom', [107], '1328'),
    ('Contrôleur mémoire externe : attente', 'SDRAM_idle_rom', [108], ''),
    ('eForth : interpréteur (bitsy)', 'eForth_bitsy_rom', [105], '1306'),
    ('eForth : piles', 'eForth_stack_rom', [106], '1310'),
]

ROM_BLOC = {'relay': '1388', 'warm': '1438', 'poly': '1382', 'interp': '1384', 'taps': '1386', '*.17': '1390',
            'lsh': '1392', 'rsh': '1392', 'triangle': '1394', '*.': '1396', 'clc': '1398', '--u/mod': '1398',
            '-u/mod': '1398', '-dac': '1434'}

ROM_DESC = {
    'relay': ('( - )', "Fait suivre un paquet de port en port jusqu'à un nœud lointain (voir `relayled.ga`). Doit rester à la même adresse dans tous les nœuds : ne jamais le copier en RAM."),
    'warm': ('( - )', "Attente multiport : le nœud lit tous ses ports à la fois et exécute ce qui arrive. C'est l'état d'un nœud sans programme. Piège : deux voisins qui écrivent en même temps donnent un mot faux (voir `ganglia_croise4.ga`)."),
    'cold': ('( - )', "Démarrage après une remise à zéro : le nœud de boot écoute sa broche ou son lien et exécute la trame de démarrage reçue."),
    'poly': ('( x n - x y )', "Polynôme par la méthode de Horner ; les n + 2 coefficients suivent l'appel dans le code. Modifie A."),
    'interp': ('( i m s - v )', "Interpolation linéaire dans une table placée à l'adresse 0. Modifie A."),
    'taps': ('( y x c - y\' x\' )', "Filtre FIR ou IIR : c + 1 paires (coefficient, case mémoire) suivent l'appel. Retourne à l'appelant de l'appelant : doit finir une définition."),
    '*.17': ('( a b - a a*b )', "Multiplication fractionnaire, 17 bits de fraction (0x20000 = 1,0). Modifie A."),
    '*.': ('( f1 f2 - f1 f1*f2 )', "Multiplication fractionnaire, 16 bits de fraction (0x10000 = 1,0). Modifie A."),
    'triangle': ('( x - y )', "Onde triangulaire ; base de `cos` et `sin` de `maths.ga`."),
    'clc': ('( - )', "Efface la retenue avant une suite d'additions en mode retenue (P9)."),
    '--u/mod': ('( h l -d - r q )', "Division non signée du nombre de 36 bits h:l par d, en passant -d. Base de `/mod`, `u/`, `umod`, `u/mod`, `muldiv` de `maths.ga`."),
    '-u/mod': ('', "Second point d'entrée de la division (bloc 1398)."),
    '-dac': ('( p a w - p )', "Un cycle du convertisseur numérique-analogique à rapport cyclique (nœuds analogiques), voir `analog.ga`."),
    'ser-exec': ('( - )', "Reçoit une trame de démarrage et l'exécute."),
    'ser-copy': ('( n - )', "Reçoit n mots et les range en RAM à l'adresse A."),
    'sget': ('( - w )', "Reçoit un mot de 18 bits par la liaison synchrone (horloge .17, donnée .1)."),
    '6in': ('( w - w\' )', "Reçoit 6 bits (un tiers de `sget`)."),
    '2in': ('( w - w\' )', "Reçoit 2 bits, un sur chaque front d'horloge."),
    'wait': ('( x - )', "Attend que la broche 17 monte."),
    'sync': ('( x - d )', "Mesure le temps de bit d sur le début du premier octet (vitesse automatique)."),
    'start': ('( d w - d w io )', "Attend le bit de départ, puis 1,5 bit, et lit la broche."),
    'delay': ('( - io )', "Attend un temps de bit et lit la broche. Utilisé par la liaison série sans vitesse fixe (`ga144_autoserial.py`)."),
    '18ibits': ('( x - d w io )', "Reçoit un mot de 18 bits envoyé en 3 octets (ou, en 705, 18 bits de la flash)."),
    'byte': ('', "Reçoit un octet (8 bits). Utilisé par la réception série de `ga144_autoserial.py`."),
    '4bits': ('', "Reçoit 4 bits."), '2bits': ('', "Reçoit 2 bits."), '1bit': ('', "Reçoit 1 bit."),
    'lsh': ('( x n - x\' )', "Décalage à gauche de **n + 1** crans (celui de `logic.ga` décale n fois)."),
    'rsh': ('( x n - x\' )', "Décalage à droite de **n + 1** crans (celui de `logic.ga` décale n fois)."),
    '8obits': ('( d b - d b\' )', "Envoie 8 bits sur la ligne SPI (mode 3)."),
    'ibit': ('', "Ajoute à l'accumulateur le bit lu."),
    'half': ('', "Attend une demi-période de l'horloge SPI."),
    'select': ('( d - d )', "Désélectionne puis sélectionne la flash (/CS)."),
    'obit': ('', "Envoie un bit."),
    'rbit': ('', "Un front d'horloge et lecture d'un bit."),
    'spi-boot': ('', "Démarrage depuis la flash SPI."),
    'spi-exec': ('', "Lit une trame de démarrage dans la flash et l'exécute."),
    'spi-copy': ('( d n - d x )', "Lit n mots de 18 bits dans la flash et les range en RAM à l'adresse A."),
    'rcv': ('( s - s n )', "Reçoit un mot 1-wire de 18 bits (copie en RAM : `ow.rcv` de `onewire.ga`)."),
    'bit': ('', "Reçoit un bit 1-wire."),
}

ROM_RAM = {'*.17': ('rom', 'r.*.17'), '*.': ('rom', 'r.*.'), 'triangle': ('rom', 'r.triangle'), 'poly': ('rom', 'r.poly'),
           'interp': ('rom', 'r.interp'), 'taps': ('rom', 'r.taps'), '--u/mod': ('rom', 'r.--u/mod'),
           'clc': ('maths', 'clc'), 'lsh': ('logic', 'lsh'), 'rsh': ('logic', 'rsh'),
           '18ibits': ('async', 'r.18ibits'), 'sget': ('sync', 'r.sget'), 'ser-copy': ('sync', 'r.scopy'),
           'rcv': ('onewire', 'ow.rcv'), 'select': ('spi', 'spi.cmd'), '8obits': ('spi', 'spi.out'),
           'rbit': ('spi', 'spi.in'), 'ibit': ('spi', 'spi.in'), 'start': ('async', 'r.start'),
           'wait': ('async', 'r.wait'), 'sync': ('async', 'r.sync'), 'delay': ('async', 'r.delay'),
           'byte': ('async', 'r.byte'), '1bit': ('async', 'r.1bit'), '2bits': ('async', 'r.2bits'),
           '4bits': ('async', 'r.4bits'), '2in': ('sync', 'r.2in'), '6in': ('sync', 'r.6in')}


def render_rom(ex):
    try:
        from ga_tools import ga144_rom as R
    except ImportError:
        return '<section class="ex" id="rom"><p class="err">ga_tools introuvable</p></section>'
    special = set()
    for _, _, nodes, _ in ROM_TYPES[1:]:
        special.update(nodes)
    h = ['<section class="ex" id="%s">' % ex['id'],
         '<header><h2>La ROM du GA144</h2><div class="file">ga_tools/ga144_rom.py</div></header>',
         '<div class="resume">' + fmt(
             "Chaque nœud a 64 mots de **ROM** (adresses 0x80 à 0xBF) en plus de ses 64 mots de RAM. Leur contenu dépend du "
             "rôle du nœud : calcul pour les nœuds ordinaires, code de démarrage pour les nœuds reliés à une broche de boot "
             "ou à la mémoire externe, convertisseurs pour les nœuds analogiques. Ces mots ne coûtent pas de RAM : en ga-tools "
             "on les appelle **par leur nom** dans un nœud qui les possède (`warm`, `*.17`, `--u/mod`…).\n\n"
             "Attention : un nœud de démarrage (708, 705, 300, 200…) n'a **pas** la ROM de calcul. Pour y calculer, il faut "
             "une copie en RAM (`rom.ga`, préfixe `r.`) ou faire le calcul dans un nœud ordinaire.\n\n"
             "Les adresses viennent de ga-tools. Les sources colorForth de ces mots sont dans `documentation/etherforth.html` "
             "(blocs 1382 à 1438, lisibles avec `cf2txt.py`) ; la colonne « copie en RAM » renvoie aux bibliothèques qui en "
             "reprennent le code.") + '</div>']
    # carte : un nœud colore par type de ROM
    kinds = {}
    for i, (titre, var, nodes, _) in enumerate(ROM_TYPES):
        for n in nodes or []:
            kinds[n] = (i, titre)
    cells = []
    for row in range(7, -1, -1):
        for col in range(18):
            n = row * 100 + col
            i, titre = kinds.get(n, (0, ROM_TYPES[0][0]))
            cells.append('<div class="r%d" title="%03d : %s"><span>%03d</span></div>' % (min(i, 7), n, html.escape(titre), n))
    h.append('<figure class="map rommap"><div class="grid">%s</div><figcaption>survoler un nœud pour son type de ROM</figcaption></figure>'
             % ''.join(cells))
    for i, (titre, var, nodes, bloc) in enumerate(ROM_TYPES):
        table = getattr(R, var, None)
        if not table:
            continue
        where = 'tous les autres nœuds' if nodes is None else ', '.join('%03d' % n for n in nodes)
        h.append('<div class="node"><h3><span class="nn r%d">%s</span> %s</h3>' % (min(i, 7), html.escape(where), html.escape(titre)))
        if bloc:
            h.append('<p class="todo">bloc %s</p>' % bloc)
        rows = []
        for name, adr in sorted(table.items(), key=lambda kv: (kv[1], kv[0])):
            pile, desc = ROM_DESC.get(name, ('', ''))
            ram = ''
            if name in ROM_RAM:
                lib, w = ROM_RAM[name]
                ram = '<a href="#lib-%s"><code>%s</code></a> (%s.ga)' % (lib, html.escape(w), lib)
            rows.append('<tr><td class="l">%s</td><td class="a">0x%02X</td><td class="a">%s</td><td class="p"><code>%s</code></td><td>%s</td><td>%s</td></tr>'
                        % (html.escape(name), adr, ROM_BLOC.get(name, bloc.split(',')[0] if name not in ('warm',) else '1438'),
                           html.escape(pile), fmt(desc)[3:-4], ram))
        h.append('<table class="rom"><tr><th>mot</th><th>adresse</th><th>bloc</th><th>pile</th><th>rôle</th><th>copie en RAM</th></tr>%s</table></div>'
                 % ''.join(rows))
    h.append('<div class="retenir"><ul><li>Les adresses 0x80 à 0xBF sont la ROM ; ga-tools accepte aussi des adresses '
             'hors de cette plage (0x2D5 = <code>--u/mod</code>) : le bit 9 met le nœud en mode retenue.</li>'
             '<li>Les contrôleurs de mémoire et eForth (nœuds 7, 8, 9, 105 à 108) ne sont pas utilisés par les exemples : '
             '<code>sram.ga</code> a son propre code en RAM.</li></ul></div></section>')
    return '\n'.join(h)


CSS = r'''
:root{--bg:#fbfaf7;--fg:#1f2328;--mute:#6b7280;--line:#e5e1d8;--code:#f4f1ea;--acc:#2f6f5e;--acc2:#e8f1ee;--k:#8a3ffc;--n:#b45309;--d:#0f62fe;--c:#7c8a7a}
@media (prefers-color-scheme:dark){:root{--bg:#16181c;--fg:#e6e6e6;--mute:#9aa1ab;--line:#2c3038;--code:#1e2127;--acc:#6cc3a8;--acc2:#1d2b27;--k:#c4a5ff;--n:#f0b35a;--d:#79a7ff;--c:#7f8f7d}}
*{box-sizing:border-box}
body{margin:0;font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--bg);color:var(--fg)}
nav{position:fixed;top:0;left:0;bottom:0;width:270px;overflow:auto;border-right:1px solid var(--line);padding:18px 14px;font-size:13.5px}
nav h1{font-size:16px;margin:0 0 4px}
nav .sub{color:var(--mute);font-size:12px;margin-bottom:12px}
nav input{width:100%;padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg);margin-bottom:10px}
nav h4{margin:14px 0 4px;font-size:11.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--mute)}
nav a{display:block;padding:2px 6px;border-radius:4px;color:var(--fg);text-decoration:none}
nav a:hover{background:var(--acc2)}
nav a.on{background:var(--acc);color:var(--bg)}
nav a .dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--acc);margin-right:6px;vertical-align:1px}
nav a .dot.off{background:transparent;border:1px solid var(--mute)}
main{margin-left:270px;padding:28px 40px 80px;max-width:1250px}
.intro{color:var(--mute);max-width:900px}
section.ex{display:none}
section.ex.on{display:block}
section.ex>header{display:flex;align-items:baseline;gap:14px;border-bottom:2px solid var(--acc);padding-bottom:6px;margin-bottom:14px}
h2{margin:0;font-size:24px}
.file{color:var(--mute);font-family:ui-monospace,Consolas,monospace;font-size:13px}
.top{display:flex;gap:28px;align-items:flex-start;flex-wrap:wrap}
.top>div:first-child{flex:1;min-width:380px}
.resume p{margin:.4em 0}
dl.facts{display:grid;grid-template-columns:max-content 1fr;gap:4px 14px;margin:12px 0}
dt{font-weight:600;color:var(--mute)}dd{margin:0}dd p{margin:0}
.map{margin:0}.map figcaption{font-size:12px;color:var(--mute);text-align:center}
.grid{display:grid;grid-template-columns:repeat(18,17px);gap:2px}
.grid div{width:17px;height:13px;border-radius:2px;background:var(--line);position:relative}
.grid div.u{background:var(--acc)}
.grid div span{display:none}
.grid div.u:hover span{display:block;position:absolute;top:-22px;left:-6px;background:var(--fg);color:var(--bg);font-size:11px;padding:1px 4px;border-radius:3px;z-index:2}
.node{margin-top:26px}
h3{font-size:17px;margin:0 0 8px}
.nn{display:inline-block;background:var(--acc);color:var(--bg);padding:1px 9px;border-radius:12px;font-size:14px;margin-right:6px}
.blk{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);gap:18px;align-items:start;border-top:1px solid var(--line);padding:8px 0}
.blk.noexpl{grid-template-columns:minmax(0,1fr)}
.blk.noexpl .expl{display:none}
pre.code{margin:0;background:var(--code);padding:8px 10px;border-radius:6px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.5 ui-monospace,Consolas,monospace;position:relative}
pre.head{margin:6px 0}
.adr{font-size:11px;color:var(--mute);margin:0 0 2px 2px;font-family:ui-monospace,Consolas,monospace}
.expl p{margin:.2em 0 .5em}
code{font:12.5px ui-monospace,Consolas,monospace;background:var(--code);padding:0 3px;border-radius:3px}
.c{color:var(--c);font-style:italic}.k{color:var(--k)}.n{color:var(--n)}.d{color:var(--d);font-weight:600}
details.asm{margin-top:8px}
details.asm summary{cursor:pointer;color:var(--mute);font-size:13px}
details.asm table{border-collapse:collapse;font:12.5px ui-monospace,Consolas,monospace;margin-top:6px}
details.asm td,details.asm th{padding:1px 10px;border-bottom:1px solid var(--line);text-align:left}
details.asm th{color:var(--mute);font-weight:500}
td.a,td.h{color:var(--mute)}td.l{color:var(--d);font-weight:600}
.retenir{margin-top:26px;background:var(--acc2);padding:10px 16px;border-radius:8px}
.retenir ul{margin:4px 0;padding-left:20px}
.todo{color:var(--mute);font-style:italic}
.err{color:#c0392b}
.rom{border-collapse:collapse;font-size:13.5px;margin:6px 0 4px;width:100%}.rom td,.rom th{padding:3px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}.rom td.p{white-space:nowrap}.rom th{color:var(--mute);font-weight:500}.rom td.l{font-family:ui-monospace,Consolas,monospace;white-space:nowrap}.rommap .grid div{background:#9aa1ab55}.grid div.r1,.nn.r1{background:#2f6f5e}.grid div.r2,.nn.r2{background:#8a3ffc}.grid div.r3,.nn.r3{background:#0f62fe}.grid div.r4,.nn.r4{background:#b45309}.grid div.r5,.nn.r5{background:#c0392b}.grid div.r6,.nn.r6{background:#d4a017}.grid div.r7,.nn.r7{background:#555}.rommap .grid div:hover span{display:block;position:absolute;top:-22px;left:-6px;background:var(--fg);color:var(--bg);font-size:11px;padding:1px 4px;border-radius:3px;z-index:2}.users{margin:8px 0;font-size:14px}.users a{margin-right:8px}
@media print{nav{display:none}main{margin:0;padding:0;max-width:none}section.ex{display:block!important;page-break-before:always}details.asm{display:none}.intro{display:none}}
'''

JS = r'''
const secs=[...document.querySelectorAll('section.ex')],links=[...document.querySelectorAll('nav a[data-id]')];
function show(){const id=location.hash.slice(1)||secs[0].id;secs.forEach(s=>s.classList.toggle('on',s.id===id));
links.forEach(a=>a.classList.toggle('on',a.dataset.id===id));window.scrollTo(0,0)}
addEventListener('hashchange',show);show();
document.getElementById('q').addEventListener('input',e=>{const q=e.target.value.toLowerCase();
links.forEach(a=>a.style.display=a.textContent.toLowerCase().includes(q)?'':'none')});
'''


def render(examples):
    cats = {}
    for ex in examples:
        cats.setdefault(ex['categorie'], []).append(ex)
    order = [c for c, _ in CATEGORIES] + ['Bibliothèques', LIBCAT, 'ROM du GA144', 'Divers']
    order += [c for c in cats if c not in order]
    nav = []
    for c in order:
        if c not in cats:
            continue
        nav.append('<h4>%s</h4>' % html.escape(c))
        for ex in sorted(cats[c], key=lambda e: (not e['annotations'], e['fichier'])):
            nav.append('<a href="#%s" data-id="%s"><span class="dot%s"></span>%s</a>'
                       % (ex['id'], ex['id'], '' if ex['annotations'] else ' off', html.escape(ex['fichier'])))
    done = sum(1 for e in examples if e['annotations'])
    body = '\n'.join(render_example(ex) for ex in sorted(examples, key=lambda e: (not e['annotations'], e['fichier'])))
    return ('<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>GA144 : les exemples expliqués</title><style>%s</style></head><body>'
            '<nav><h1>Exemples GA144</h1><div class="sub">%d exemples, %d expliqués '
            '(<span style="color:var(--acc)">●</span>)</div><input id="q" placeholder="Filtrer…">%s</nav>'
            '<main><p class="intro">Chaque exemple : le code source découpé par nœud et par mot, '
            'l\'explication à côté, l\'adresse de chaque mot et, en dépliant « Code assemblé », '
            'les mots de 18 bits produits par ga-tools (4 slots par mot). La carte montre les nœuds '
            'utilisés (ligne 7 en haut, colonne 0 à gauche).</p>%s</main><script>%s</script></body></html>'
            % (CSS, len(examples), done, ''.join(nav), body, JS))


LIBCAT = 'Bibliothèques (Libraries/)'
CHECK = '--verifier' in sys.argv   # controle des annotations seulement, sans compiler ni ecrire


def main():
    os.makedirs(ANNOT, exist_ok=True)
    files = sorted(f for f in glob.glob(os.path.join(EXAMPLES, '*.ga'))
                   if not os.path.basename(f).endswith('_.ga'))
    tmp = tempfile.mkdtemp(prefix='gadoc_')
    examples = []
    try:
        for f in glob.glob(os.path.join(EXAMPLES, '*.ga')):
            shutil.copy(f, tmp)
        for f in files:
            name = os.path.basename(f)
            stem = name[:-3]
            with open(f, encoding='utf-8', errors='replace') as fh:
                text = fh.read()
            entete, nodes = split_source(text)
            ann_path = os.path.join(ANNOT, stem + '.json')
            ann = None
            if os.path.exists(ann_path):
                with open(ann_path, encoding='utf-8') as fh:
                    ann = json.load(fh)
            library = all(n['cle'] == 'bibliotheque' for n in nodes)
            comp = compile_example(tmp, name) if not (library or CHECK) else {'erreur': None}
            # cles inconnues dans les annotations : signalees (fautes de frappe)
            if ann:
                keys = {n['cle']: {b['cle'] for b in n['blocs']} for n in nodes}
                for nk, nv in (ann.get('noeuds') or {}).items():
                    if nk not in keys:
                        print('  %s : noeud inconnu %r (connus : %s)' % (name, nk, list(keys)))
                        continue
                    for bk in (nv.get('code') or {}):
                        if bk not in keys[nk]:
                            print('  %s : noeud %s, bloc inconnu %r' % (name, nk, bk))
            cat = (ann or {}).get('categorie') or ('Bibliothèques' if library else categorie_auto(stem))
            examples.append({'id': re.sub(r'[^A-Za-z0-9_-]', '_', stem), 'fichier': name,
                             'categorie': cat, 'entete': entete, 'noeuds': nodes,
                             'annotations': ann, 'chips': comp.get('chips'),
                             'erreur': comp.get('erreur')})
            if not CHECK:
                print('%-28s %s%s' % (name, 'explique' if ann else '-',
                                      '' if comp.get('chips') or library else '  (compilation impossible)'))
        # bibliotheques de Libraries/ : pas de compilation, annotations lib_<nom>.json
        requires = {}
        for f in files:
            with open(f, encoding='utf-8', errors='replace') as fh:
                for line in fh:
                    m = re.match(r'\s*require\s+(\S+)', line)
                    if m:
                        requires.setdefault(m.group(1), []).append(os.path.basename(f)[:-3])
        for f in sorted(glob.glob(os.path.join(LIBRARIES, '*.ga'))):
            stem = os.path.basename(f)[:-3]
            with open(f, encoding='utf-8', errors='replace') as fh:
                entete, nodes = split_source(fh.read())
            ann_path = os.path.join(ANNOT, 'lib_' + stem + '.json')
            ann = None
            if os.path.exists(ann_path):
                with open(ann_path, encoding='utf-8') as fh:
                    ann = json.load(fh)
                keys = {b['cle'] for n in nodes for b in n['blocs']}
                for nv in (ann.get('noeuds') or {}).values():
                    for bk in (nv.get('code') or {}):
                        if bk not in keys:
                            print('  Libraries/%s.ga : bloc inconnu %r' % (stem, bk))
            examples.append({'id': 'lib-' + stem, 'fichier': stem + '.ga', 'chemin': 'Libraries/%s.ga' % stem,
                             'libnom': 'bibliothèque ' + stem, 'categorie': LIBCAT, 'entete': entete, 'noeuds': nodes,
                             'annotations': ann, 'chips': None, 'erreur': None,
                             'utilisateurs': sorted(set(requires.get(stem, [])))})
            if not CHECK:
                print('%-28s %s' % ('Libraries/' + stem + '.ga', 'explique' if ann else '-'))
        examples.append({'id': 'rom', 'fichier': 'ROM du GA144', 'special': 'rom', 'categorie': 'ROM du GA144',
                         'entete': '', 'noeuds': [], 'annotations': {'titre': 'ROM'}, 'chips': None, 'erreur': None})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if CHECK:
        print('%d fichiers, %d avec annotations' % (len(examples), sum(1 for e in examples if e['annotations'])))
        return
    page = render(examples)   # avant d'ouvrir le fichier : une erreur ne laisse pas une page vide
    with open(os.path.join(OUTDIR, 'exemples.html'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(page)
    with open(os.path.join(OUTDIR, 'exemples.json'), 'w', encoding='utf-8', newline='\n') as fh:
        json.dump({'exemples': examples}, fh, ensure_ascii=False, indent=1)
    print('-> %s' % os.path.join(OUTDIR, 'exemples.html'))


if __name__ == '__main__':
    main()
