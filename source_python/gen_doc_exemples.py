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

Version anglaise : les memes fichiers traduits dans documentation/exemples/annotations_en/<nom>.json
(memes cles, textes en anglais) ; la meme execution ecrit aussi examples.html (une seule compilation
pour les deux langues). Un fichier absent de annotations_en/ reprend le texte francais.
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
ANNOT_EN = os.path.join(OUTDIR, 'annotations_en')

LANG = 'fr'   # langue de la page en cours de rendu ('fr' ou 'en'), voir render()

# textes de l'interface en anglais (cle = texte francais) ; tr() choisit selon LANG
EN = {
    'Premiers pas': 'First steps',
    'Liaison série et terminal': 'Serial link and terminal',
    'LED, bouton et broches': 'LED, button and pins',
    'Relais (ROM relay)': 'Relay (ROM relay)',
    'Analogique (ADC, DAC, filtres)': 'Analog (ADC, DAC, filters)',
    'Audio I2S (DAC PCM5102A)': 'I2S audio (PCM5102A DAC)',
    'Audio I2S (micro INMP441)': 'I2S audio (INMP441 microphone)',
    'I2C (BMP280)': 'I2C (BMP280)',
    'Mémoire flash et SRAM': 'Flash memory and SRAM',
    'PSRAM (kit2)': 'PSRAM (kit2)',
    'Carte EVB002 (Host et Target)': 'EVB002 board (Host and Target)',
    'Ganglia (AN017)': 'Ganglia (AN017)',
    'Divers': 'Miscellaneous',
    'Bibliothèques': 'Libraries',
    'Bibliothèques (Libraries/)': 'Libraries (Libraries/)',
    'ROM du GA144': 'GA144 ROM',
    'puce ': 'chip ',
    'Exemple pas encore expliqué : le code source et le code assemblé sont affichés tels quels.':
        'Example not explained yet: the source code and the assembled code are shown as they are.',
    'Lancement': 'How to run',
    'Résultat attendu': 'Expected result',
    'Matériel': 'Hardware',
    'Utilisée par': 'Used by',
    'aucun exemple (inclusion par <code>include</code> ou copie)':
        'no example (included with <code>include</code> or copied)',
    'Compilation impossible : ': 'Compilation failed: ',
    'nœud ': 'node ',
    'bibliothèque ': 'library ',
    'bibliothèque': 'library',
    'même code que le nœud %s': 'same code as node %s',
    'Même code que le nœud %s : voir ses explications plus haut.':
        'Same code as node %s: see its explanations above.',
    'adresse %02X': 'address %02X',
    'À retenir': 'Key points',
    'Code assemblé : %d mot%s sur 64%s': 'Assembled code: %d word%s out of 64%s',
    ' · départ ': ' · start ',
    'adr': 'addr', 'mot': 'word', 'instructions (slots)': 'instructions (slots)', 'hex': 'hex',
    'ga_tools introuvable': 'ga_tools not found',
    'La ROM du GA144': 'The GA144 ROM',
    'survoler un nœud pour son type de ROM': 'hover over a node to see its ROM type',
    'tous les autres nœuds': 'all the other nodes',
    'bloc %s': 'block %s',
    'adresse': 'address', 'bloc': 'block', 'pile': 'stack', 'rôle': 'role', 'copie en RAM': 'RAM copy',
    'GA144 : les exemples expliqués': 'GA144: the examples explained',
    'Exemples GA144': 'GA144 examples',
    '%d exemples, %d expliqués': '%d examples, %d explained',
    'Filtrer…': 'Filter…',
}


def tr(s):
    return EN.get(s, s) if LANG == 'en' else s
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
    ('Audio I2S (DAC PCM5102A)', ('clk417', 'i2sclk', 'i2ssine', 'sramplay', 'flashplay')),
    ('Audio I2S (micro INMP441)', ('i2s', 'spectre')),
    ('I2C (BMP280)', ('i2c',)),
    ('Mémoire flash et SRAM', ('flash', 'spiflash', 'sram')),
    ('PSRAM (kit2)', ('psram',)),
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
    return (('<details class="asm"><summary>' + tr('Code assemblé : %d mot%s sur 64%s') + '</summary>'
             '<table><tr><th>%s</th><th>%s</th><th>%s</th><th>%s</th></tr>%s</table>'
             '</details>') % (len(ram), 's' if len(ram) > 1 else '',
                              (tr(' · départ ') + html.escape(regs)) if regs else '',
                              tr('adr'), tr('mot'), tr('instructions (slots)'), tr('hex'), ''.join(rows)))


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
        title = (tr('puce ') + chip) if chip and len(chips) > 1 else ''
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
        h.append('<p class="todo">%s</p>' % tr('Exemple pas encore expliqué : le code source et le code '
                                                 'assemblé sont affichés tels quels.'))
    top = []
    if a.get('resume'):
        top.append('<div class="resume">%s</div>' % fmt(a['resume']))
    elif ex['entete']:
        top.append('<pre class="code head">%s</pre>' % colorize(ex['entete']))
    facts = []
    for k, label in (('lancement', 'Lancement'), ('resultat', 'Résultat attendu'), ('materiel', 'Matériel')):
        if a.get(k):
            facts.append('<dt>%s</dt><dd>%s</dd>' % (tr(label), fmt(a[k])))
    if facts:
        top.append('<dl class="facts">%s</dl>' % ''.join(facts))
    if ex.get('utilisateurs') is not None:
        us = ex['utilisateurs']
        top.append('<div class="users"><strong>%s</strong>%s %s</div>' % (
            tr('Utilisée par'), ':' if LANG == 'en' else ' :',
            ' '.join('<a href="#%s">%s</a>' % (u, html.escape(u)) for u in us) if us else
            '<span class="todo">%s</span>' % tr('aucun exemple (inclusion par <code>include</code> ou copie)')))
    carte = '' if ex.get('chemin') else chip_map(ex['chips'], ex['noeuds'], ann_nodes)
    h.append('<div class="top"><div>%s</div>%s</div>' % (''.join(top), carte))
    if ex.get('erreur'):
        h.append('<p class="err">%s<code>%s</code></p>'
                 % (tr('Compilation impossible : '), html.escape(ex['erreur'].splitlines()[-1] if ex['erreur'] else '')))
    for n in ex['noeuds']:
        an = ann_nodes.get(n['cle']) or {}
        d = compiled_node(ex['chips'], n)
        syms = ram_symbols(d) if d else {}
        label = n['nom'] if not n['chip'] or len(ex['chips'] or {}) < 2 else '%s · %s' % (n['chip'], n['nom'])
        h.append('<div class="node"><h3><span class="nn">%s</span> %s</h3>'
                 % (html.escape(tr('bibliothèque ') + ex['fichier'][:-3] if n['cle'] == 'bibliotheque' and ex.get('libnom')
                                else tr(label) if n['cle'] == 'bibliotheque' else tr('nœud ') + label), fmt(an.get('role', ''))[3:-4] if an.get('role') else ''))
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
                    tr('même code que le nœud %s') % ref))
            own = [b for b in blocs if b['cle'] in codes]
            rest = [b for b in blocs if b['cle'] not in codes]
            blocs = own
            if rest:
                blocs = own + [{'cle': None, 'lignes': sum((b['lignes'] for b in rest), [])}]
                codes = dict(codes)
                codes[None] = tr('Même code que le nœud %s : voir ses explications plus haut.') % ref
        for b in blocs:
            adr = syms.get(b['cle']) if b['cle'] else None
            badge = '<div class="adr">%s</div>' % (tr('adresse %02X') % adr) if adr is not None else ''
            expl = codes.get(b['cle'])
            cls = 'blk' + ('' if expl else ' noexpl')
            h.append('<div class="%s"><div>%s<pre class="code">%s</pre></div><div class="expl">%s</div></div>'
                     % (cls, badge, colorize('\n'.join(b['lignes'])), fmt(expl)))
        if d:
            h.append(asm_table(d))
        h.append('</div>')
    if a.get('a_retenir'):
        h.append('<div class="retenir"><h3>%s</h3><ul>%s</ul></div>'
                 % (tr('À retenir'), ''.join('<li>%s</li>' % fmt(x)[3:-4] for x in a['a_retenir'])))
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


# version anglaise de la page ROM
for _fr, _en in (('Nœuds ordinaires : ROM de calcul', 'Ordinary nodes: math ROM'),
                 ('Nœuds analogiques', 'Analog nodes'),
                 ('SERDES (liaison rapide entre puces)', 'SERDES (fast link between chips)'),
                 ('Démarrage synchrone', 'Synchronous boot'),
                 ('Démarrage série asynchrone', 'Asynchronous serial boot'),
                 ('Démarrage SPI (flash)', 'SPI boot (flash)'),
                 ('Démarrage 1-wire', '1-wire boot'),
                 ('Contrôleur mémoire externe : adresses', 'External memory controller: addresses'),
                 ('Contrôleur mémoire externe : commande', 'External memory controller: control'),
                 ('Contrôleur mémoire externe : données', 'External memory controller: data'),
                 ('Contrôleur mémoire externe : multiplexeur', 'External memory controller: multiplexer'),
                 ('Contrôleur mémoire externe : attente', 'External memory controller: idle'),
                 ('eForth : interpréteur (bitsy)', 'eForth: interpreter (bitsy)'),
                 ('eForth : piles', 'eForth: stacks')):
    EN[_fr] = _en

ROM_RESUME_EN = (
    "Each node has 64 words of **ROM** (addresses 0x80 to 0xBF) in addition to its 64 words of RAM. Their content depends "
    "on the role of the node: math for the ordinary nodes, boot code for the nodes connected to a boot pin or to the "
    "external memory, converters for the analog nodes. These words cost no RAM: in ga-tools they are called **by name** "
    "in a node that has them (`warm`, `*.17`, `--u/mod`…).\n\n"
    "Beware: a boot node (708, 705, 300, 200…) does **not** have the math ROM. To compute there, use a RAM copy "
    "(`rom.ga`, prefix `r.`) or do the calculation in an ordinary node.\n\n"
    "The addresses come from ga-tools. The colorForth sources of these words are in `documentation/etherforth.html` "
    "(blocks 1382 to 1438, readable with `cf2txt.py`); the “RAM copy” column links to the libraries that reuse their code.")

ROM_NOTES_EN = (
    '<div class="retenir"><ul><li>Addresses 0x80 to 0xBF are the ROM; ga-tools also accepts addresses outside this '
    'range (0x2D5 = <code>--u/mod</code>): bit 9 puts the node in carry mode.</li>'
    '<li>The memory controllers and eForth (nodes 7, 8, 9, 105 to 108) are not used by the examples: '
    '<code>sram.ga</code> has its own code in RAM.</li></ul></div></section>')

ROM_DESC_EN = {
    'relay': "Forwards a packet from port to port up to a distant node (see `relayled.ga`). Must stay at the same address in every node: never copy it into RAM.",
    'warm': "Multiport wait: the node reads all its ports at once and executes what arrives. This is the state of a node without a program. Pitfall: two neighbours writing at the same time give a wrong word (see `ganglia_croise4.ga`).",
    'cold': "Startup after a reset: the boot node listens to its pin or its link and executes the boot frame it receives.",
    'poly': "Polynomial by Horner's method; the n + 2 coefficients follow the call in the code. Changes A.",
    'interp': "Linear interpolation in a table placed at address 0. Changes A.",
    'taps': "FIR or IIR filter: c + 1 pairs (coefficient, memory cell) follow the call. Returns to the caller of the caller: must end a definition.",
    '*.17': "Fractional multiplication, 17 fraction bits (0x20000 = 1.0). Changes A.",
    '*.': "Fractional multiplication, 16 fraction bits (0x10000 = 1.0). Changes A.",
    'triangle': "Triangle wave; basis of `cos` and `sin` in `maths.ga`.",
    'clc': "Clears the carry before a chain of additions in carry mode (P9).",
    '--u/mod': "Unsigned division of the 36-bit number h:l by d, passing -d. Basis of `/mod`, `u/`, `umod`, `u/mod`, `muldiv` in `maths.ga`.",
    '-u/mod': "Second entry point of the division (block 1398).",
    '-dac': "One cycle of the duty-cycle digital-to-analog converter (analog nodes), see `analog.ga`.",
    'ser-exec': "Receives a boot frame and executes it.",
    'ser-copy': "Receives n words and stores them in RAM at address A.",
    'sget': "Receives an 18-bit word through the synchronous link (clock .17, data .1).",
    '6in': "Receives 6 bits (a third of `sget`).",
    '2in': "Receives 2 bits, one on each clock edge.",
    'wait': "Waits for pin 17 to go high.",
    'sync': "Measures the bit time d on the start of the first byte (automatic speed).",
    'start': "Waits for the start bit, then 1.5 bits, and reads the pin.",
    'delay': "Waits one bit time and reads the pin. Used by the serial link without a fixed speed (`ga144_autoserial.py`).",
    '18ibits': "Receives an 18-bit word sent as 3 bytes (or, in 705, 18 bits from the flash).",
    'byte': "Receives a byte (8 bits). Used by the serial reception of `ga144_autoserial.py`.",
    '4bits': "Receives 4 bits.", '2bits': "Receives 2 bits.", '1bit': "Receives 1 bit.",
    'lsh': "Shift left by **n + 1** steps (the one in `logic.ga` shifts n times).",
    'rsh': "Shift right by **n + 1** steps (the one in `logic.ga` shifts n times).",
    '8obits': "Sends 8 bits on the SPI line (mode 3).",
    'ibit': "Adds the bit read to the accumulator.",
    'half': "Waits half a period of the SPI clock.",
    'select': "Deselects then selects the flash (/CS).",
    'obit': "Sends one bit.",
    'rbit': "One clock edge and reading of one bit.",
    'spi-boot': "Boot from the SPI flash.",
    'spi-exec': "Reads a boot frame from the flash and executes it.",
    'spi-copy': "Reads n 18-bit words from the flash and stores them in RAM at address A.",
    'rcv': "Receives an 18-bit 1-wire word (RAM copy: `ow.rcv` in `onewire.ga`).",
    'bit': "Receives one 1-wire bit.",
}


def render_rom(ex):
    try:
        from ga_tools import ga144_rom as R
    except ImportError:
        return '<section class="ex" id="rom"><p class="err">%s</p></section>' % tr('ga_tools introuvable')
    special = set()
    for _, _, nodes, _ in ROM_TYPES[1:]:
        special.update(nodes)
    h = ['<section class="ex" id="%s">' % ex['id'],
         '<header><h2>%s</h2><div class="file">ga_tools/ga144_rom.py</div></header>' % tr('La ROM du GA144'),
         '<div class="resume">' + fmt(ROM_RESUME_EN if LANG == 'en' else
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
            cells.append('<div class="r%d" title="%03d : %s"><span>%03d</span></div>' % (min(i, 7), n, html.escape(tr(titre)), n))
    h.append('<figure class="map rommap"><div class="grid">%s</div><figcaption>%s</figcaption></figure>'
             % (''.join(cells), tr('survoler un nœud pour son type de ROM')))
    for i, (titre, var, nodes, bloc) in enumerate(ROM_TYPES):
        table = getattr(R, var, None)
        if not table:
            continue
        where = tr('tous les autres nœuds') if nodes is None else ', '.join('%03d' % n for n in nodes)
        h.append('<div class="node"><h3><span class="nn r%d">%s</span> %s</h3>' % (min(i, 7), html.escape(where), html.escape(tr(titre))))
        if bloc:
            h.append('<p class="todo">%s</p>' % (tr('bloc %s') % bloc))
        rows = []
        for name, adr in sorted(table.items(), key=lambda kv: (kv[1], kv[0])):
            pile, desc = ROM_DESC.get(name, ('', ''))
            if LANG == 'en' and name in ROM_DESC_EN:
                desc = ROM_DESC_EN[name]
            ram = ''
            if name in ROM_RAM:
                lib, w = ROM_RAM[name]
                ram = '<a href="#lib-%s"><code>%s</code></a> (%s.ga)' % (lib, html.escape(w), lib)
            rows.append('<tr><td class="l">%s</td><td class="a">0x%02X</td><td class="a">%s</td><td class="p"><code>%s</code></td><td>%s</td><td>%s</td></tr>'
                        % (html.escape(name), adr, ROM_BLOC.get(name, bloc.split(',')[0] if name not in ('warm',) else '1438'),
                           html.escape(pile), fmt(desc)[3:-4], ram))
        h.append('<table class="rom"><tr>%s</tr>%s</table></div>'
                 % (''.join('<th>%s</th>' % tr(c) for c in ('mot', 'adresse', 'bloc', 'pile', 'rôle', 'copie en RAM')),
                    ''.join(rows)))
    h.append(ROM_NOTES_EN if LANG == 'en' else '<div class="retenir"><ul><li>Les adresses 0x80 à 0xBF sont la ROM ; ga-tools accepte aussi des adresses '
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
nav a.lang{display:inline-block;font-size:12px;padding:1px 8px;border:1px solid var(--line);border-radius:10px;margin:0 0 8px}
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


def render(examples, lang='fr', ann_en=None):
    """page HTML ; lang = 'en' : annotations anglaises (ann_en, par id) et textes de l'interface traduits"""
    global LANG
    LANG = lang
    if lang == 'en':
        ann_en = ann_en or {}
        examples = [dict(ex, annotations=ann_en.get(ex['id']) or ex['annotations'],
                         categorie=tr(ex['categorie'])) for ex in examples]
    cats = {}
    for ex in examples:
        cats.setdefault(ex['categorie'], []).append(ex)
    order = [tr(c) for c, _ in CATEGORIES] + [tr(c) for c in ('Bibliothèques', LIBCAT, 'ROM du GA144', 'Divers')]
    order += [c for c in cats if c not in order]
    nav = []
    for c in order:
        if c not in cats:
            continue
        nav.append('<h4>%s</h4>' % html.escape(c))
        for ex in sorted(cats[c], key=lambda e: (not e['annotations'], e['fichier'])):
            nav.append('<a href="#%s" data-id="%s"><span class="dot%s"></span>%s</a>'
                       % (ex['id'], ex['id'], '' if ex['annotations'] else ' off', html.escape(tr(ex['fichier']))))
    done = sum(1 for e in examples if e['annotations'])
    body = '\n'.join(render_example(ex) for ex in sorted(examples, key=lambda e: (not e['annotations'], e['fichier'])))
    if lang == 'en':
        intro = ('Each example: the source code split by node and by word, the explanation next to it, the '
                 'address of each word and, when “Assembled code” is unfolded, the 18-bit words produced by '
                 'ga-tools (4 slots per word). The map shows the nodes used (row 7 at the top, column 0 on the left).')
        other = '<a class="lang" href="exemples.html">Français</a>'
    else:
        intro = ('Chaque exemple : le code source découpé par nœud et par mot, '
                 'l\'explication à côté, l\'adresse de chaque mot et, en dépliant « Code assemblé », '
                 'les mots de 18 bits produits par ga-tools (4 slots par mot). La carte montre les nœuds '
                 'utilisés (ligne 7 en haut, colonne 0 à gauche).')
        other = '<a class="lang" href="examples.html">English</a>'
    return ('<!DOCTYPE html><html lang="%s"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s</title><style>%s</style></head><body>'
            '<nav><h1>%s</h1>%s<div class="sub">%s '
            '(<span style="color:var(--acc)">●</span>)</div><input id="q" placeholder="%s">%s</nav>'
            '<main><p class="intro">%s</p>%s</main><script>%s</script></body></html>'
            % (lang, html.escape(tr('GA144 : les exemples expliqués')), CSS, html.escape(tr('Exemples GA144')), other,
               tr('%d exemples, %d expliqués') % (len(examples), done), tr('Filtrer…'), ''.join(nav),
               html.escape(intro), body, JS))


LIBCAT = 'Bibliothèques (Libraries/)'
CHECK = '--verifier' in sys.argv   # controle des annotations seulement, sans compiler ni ecrire


def main():
    os.makedirs(ANNOT, exist_ok=True)
    files = sorted(f for f in glob.glob(os.path.join(EXAMPLES, '*.ga'))
                   if not os.path.basename(f).endswith('_.ga')
                   # assembleur_*.ga : anciens listings de ga restés là, pas des programmes
                   and not os.path.basename(f).startswith('assembleur_')
                   # essais PSRAM non fiables, non publiés
                   and os.path.basename(f) not in ('psram_diag.ga', 'psram_qpi.ga'))
    tmp = tempfile.mkdtemp(prefix='gadoc_')
    examples = []
    ann_en = {}   # annotations anglaises, par id (hors de exemples.json)

    def load_en(fname, ex_id):
        path = os.path.join(ANNOT_EN, fname)
        if os.path.exists(path):
            with open(path, encoding='utf-8') as fh:
                ann_en[ex_id] = json.load(fh)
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
            load_en(stem + '.json', re.sub(r'[^A-Za-z0-9_-]', '_', stem))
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
            load_en('lib_' + stem + '.json', 'lib-' + stem)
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
    # annotations anglaises : memes cles que les francaises (sinon le texte serait perdu en silence)
    for ex in examples:
        fr, en = ex['annotations'], ann_en.get(ex['id'])
        if ex.get('special'):
            continue
        if fr and not en:
            print('  %s : pas de traduction dans annotations_en/' % ex['fichier'])
        elif fr and en:
            def keys(a):
                return {(n, b) for n, v in (a.get('noeuds') or {}).items() for b in (v.get('code') or {})} | set(a)
            if keys(fr) != keys(en):
                print('  %s : cles differentes entre annotations/ et annotations_en/' % ex['fichier'])
    page = render(examples)   # avant d'ouvrir le fichier : une erreur ne laisse pas une page vide
    page_en = render(examples, 'en', ann_en)
    with open(os.path.join(OUTDIR, 'exemples.html'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(page)
    with open(os.path.join(OUTDIR, 'examples.html'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(page_en)
    with open(os.path.join(OUTDIR, 'exemples.json'), 'w', encoding='utf-8', newline='\n') as fh:
        json.dump({'exemples': examples}, fh, ensure_ascii=False, indent=1)
    print('-> %s, examples.html' % os.path.join(OUTDIR, 'exemples.html'))


if __name__ == '__main__':
    main()
