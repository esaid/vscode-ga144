# Microphone I2S INMP441

Essais du 8 décembre 2026.

## Câblage

| module | nœud | pin du circuit | connecteur |
|--------|------|----------------|------------|
| SCK | 517.17 | 60 | J21.3 |
| WS | 417.17 | 59 | J21.4 |
| SD | 317.17 | 52 | J21.5 |
| VDD | **1,8 V** | | |
| GND et L/R | masse (L/R à la masse = canal gauche) | | |

- Le micro accepte 1,8 V à 3,3 V : alimenté en 1,8 V, il se branche directement.
- J21.5 est aussi le SCL de l'I2C : débrancher le BMP280.
- Ne pas envoyer d'horloge à un micro non alimenté.
- Le rappel vers la masse sur SD est le rappel interne du nœud 317.

Broches écartées : les nœuds 001 et 701 sont des broches SERDES (pas des GPIO), et la
pin 18 (200.17) sert à la liaison série TX sur la carte.

## Ce que demande le micro

- SCK entre 0,5 et 3,2 MHz, avec 64 périodes par période de WS.
- Données sur 24 bits signés, bit de poids fort en premier, une période de SCK après le
  changement de WS.
- SD en haute impédance en dehors de son canal.
- Des zéros pendant les 262 144 premières périodes de SCK.

Source : fiche technique InvenSense DS-INMP441-00, révision 1.1.

## Les nœuds (`examples/i2snodes.ga`)

| nœud | rôle |
|------|------|
| 417 | maître : produit WS, commande SCK et la lecture |
| 517 | recopie sur sa broche le niveau de SCK reçu du 417 |
| 317 | lit SD et assemble les 18 bits de poids fort |

Chaque échantillon sort par le nœud 317 vers le 217. La cadence mesurée est d'environ
**15 500 échantillons par seconde** (SCK proche de 1 MHz). Elle est fixée par des boucles
d'attente, pas par un quartz.

## Indicateur de niveau (`i2smic.ga`)

Le nœud 208 cherche le minimum et le maximum de 4096 échantillons (environ 0,26 s).

Bouton **Terminal** (extension 1.13.0 ou plus récente) ou :

    python ga144_inmp441.py COM12 examples/i2smic_.ga

Résultat obtenu : bruit de fond vers −45 dBFS, claquements de doigts entre −2 et 0 dBFS.
Le « décalage » affiché est une dérive lente, retirée du niveau ; il est très fort juste
après le démarrage.

## Enregistrement (`i2srec.ga`)

Le nœud 106 range 65 536 échantillons dans la SRAM (environ 4 s), puis les envoie au PC.
La SRAM étant sur 16 bits, on garde les 16 bits de poids fort.

    python ga144_wav.py COM12 examples/i2srec_.ga --normalise --coupe 200
    start micro.wav

| option | effet |
|--------|-------|
| `-o nom.wav` | nom du fichier (`micro.wav` par défaut) |
| `--normalise` | amplifie au maximum, bruit compris |
| `--coupe HZ` | retire les graves sous cette fréquence |

Parler à 5 ou 10 cm du micro quand `Parlez` s'affiche. Le transfert prend environ 6 s :
la liaison série est trop lente pour transmettre le son en direct.

**Résultat à l'écoute :** voix bien reconnaissable, ce qui confirme que les bits sont lus à
la bonne position. Le son est beaucoup mieux avec `--coupe 200`.

## Procédure : enregistrer un fichier WAV

**1. Dans VS Code**

- Ouvrir `examples/i2srec.ga` et cliquer sur **Compile** : cela crée `examples/i2srec_.ga`.
- Fermer le terminal du micro s'il tourne encore (`i2smic`) : un seul programme peut
  utiliser le port COM12.

**2. Dans un terminal PowerShell** (menu *Terminal → Nouveau terminal*)

    cd D:\ga144
    python ga144_wav.py COM12 examples/i2srec_.ga --normalise --coupe 200

**3. Parler** à 5 ou 10 cm du micro quand `Parlez` s'affiche :

    Parlez (4 secondes)...
    Transfert (6 secondes)...
    D:\ga144\micro.wav : 65536 échantillons, 15510 éch/s, ...

**4. Écouter**

    start micro.wav

**Avec le filtre du GA144**, faire de même avec `i2sfilt.ga` (**Compile**, puis) :

    python ga144_wav.py COM12 examples/i2sfilt_.ga --brut --normalise

| option | effet |
|--------|-------|
| `-o voix.wav` | choisit le nom du fichier, pour ne pas écraser `micro.wav` |
| `--normalise` | amplifie au maximum |
| `--coupe 200` | filtre les graves sur le PC (pour `i2srec`) |
| `--brut` | aucun filtre sur le PC (pour `i2sfilt`) |

**En cas de problème**

| message | que faire |
|---------|-----------|
| `Access is denied` | un autre programme utilise encore le port : le fermer |
| `rien reçu, nouveau démarrage` | attendre, le script recharge la carte de lui-même |
| fichier introuvable | vérifier le dossier `D:\ga144` et refaire **Compile** |

## Le bruit de fond

Mesure sur un enregistrement sans parole (le silence de la pièce n'était pas contrôlé) :

- −53,6 dBFS efficace, surtout sous 500 Hz et variable d'un instant à l'autre ;
- au-dessus de 1 kHz, très faible, proche du bruit propre du micro.

| coupure | niveau du bruit | gain |
|---------|-----------------|------|
| 40 Hz (toujours appliquée) | −53,6 dBFS | |
| 100 Hz | −57,7 dBFS | 4 dB |
| 200 Hz | −60,0 dBFS | 6 dB |
| 300 Hz | −62,4 dBFS | 9 dB |

## Filtre passe-haut dans le GA144 (`i2sfilt.ga`)

Deux sections IIR du premier ordre, une par nœud (216 puis 215), dans la chaîne entre le
micro et la SRAM (`examples/iirnodes.ga`) :

    y = k × (y + x − x_précédent)

k = 120870 / 0x20000 = 0,922 pour 200 Hz, multiplication par la ROM (`*.17`). Le nœud 216
divise d'abord l'échantillon par 2 pour éviter tout débordement. Pour une autre fréquence F,
changer les deux constantes en 131072 × exp(−2π F / 15510).

    python ga144_wav.py COM12 examples/i2sfilt_.ga --brut --normalise

`--brut` désactive tout filtrage sur le PC.

| fréquence | 50 Hz | 100 Hz | 200 Hz | 300 Hz | 500 Hz | 1 kHz | 4 kHz |
|-----------|-------|--------|--------|--------|--------|-------|-------|
| atténuation (calculée) | 25 dB | 15 dB | 7 dB | 4 dB | 2 dB | 1 dB | 0,7 dB |

**Vérification sur la carte :** avec un signal pseudo-aléatoire connu à la place du micro,
les 65 536 échantillons calculés par le GA144 sont **identiques** à ceux du même calcul sur
le PC. **À l'écoute** avec le micro : le son est bon.

Un FIR avec une coupure aussi basse demanderait environ 250 coefficients.

## La LED suit le son (`i2sled.ga`)

La luminosité de la LED (500.17, pin 7) suit le niveau sonore. Rien n'est envoyé au PC :
ouvrir `examples/i2sled.ga`, **Compile**, puis **Send**.

| nœud | rôle |
|------|------|
| 317, 417, 517 | lecture du micro |
| 216, 215 | filtre passe-haut : les bruits graves n'allument pas la LED |
| 501 | suit les crêtes, qui retombent avec une constante de 1024 échantillons (66 ms) |
| 500 | modulation sigma-delta de la LED, à chaque échantillon |

Réglages dans le nœud 501 :

| constante | effet |
|-----------|-------|
| `-400` (seuil) | `-200` : plus sensible ; `-1000` : ignore davantage de bruit |
| `-8192` et les quatre `2*` | son nécessaire pour la pleine luminosité, à changer ensemble (`-4096` avec cinq `2*` : deux fois plus lumineux) |

**Essais :** dans le calme, luminosité à 0 % après un bref éclat au démarrage du micro
(niveaux contrôlés par la liaison série) ; la LED réagit bien à la voix (vu sur la carte).

**En flash**, pour fonctionner sans PC : **Compile**, **Stream**, mettre le cavalier
**J26**, **Flash**, puis retirer J26 et appuyer sur reset. Essayé sur la carte : tout est
correct. Le début de la flash est effacé par cette opération.

## Analyseur de spectre (`spectre.ga`)

Huit bandes : 125, 220, 380, 650, 1100, 1900, 3200 et 5500 Hz, affichées en barres environ
15 fois par seconde.

    python ga144_spectre.py COM12 examples/spectre_.ga

ou le bouton **Terminal** (extension 1.14.0 ou plus récente), après **Compile**.

| nœuds | rôle |
|-------|------|
| 317, 417, 517 | lecture du micro |
| 217 | divise l'échantillon par 2 |
| 109 à 116, 208 à 215 | 16 processeurs, deux sections passe-bande (Q = 2) par bande |
| 216 | rassemble les 8 niveaux et les envoie au PC |

Chaque nœud transmet l'échantillon à son voisin, puis calcule. Après 1024 échantillons,
chaque bande ajoute son niveau de crête derrière ceux des bandes précédentes.

Le programme est écrit par `source_python/gen_spectre.py` : modifier `BANDS` ou `Q`, le
relancer, puis pré-compiler. Si `BANDS` ou `GAINS` changent, modifier aussi
`ga144_spectre.py`.

### Deux défauts rencontrés et corrigés

1. **Bande 125 Hz toujours allumée.** Les arrondis de `*.17` s'accumulent aux basses
   fréquences : −47 dB au lieu de −71 dB en calcul précis. Correction : gain interne de 8,
   4 et 2 pour les bandes 125, 220 et 380 Hz, divisé ensuite par le PC.
2. **Bandes bloquées à un niveau élevé.** Avec ce gain, la bouffée du micro au démarrage
   faisait déborder le calcul, qui s'auto-entretenait. Correction : l'entrée `x − x2` de
   ces trois filtres est limitée. En contrepartie, un son grave très fort est écrêté.

**Leçon :** un signal de test modéré ne montre pas les débordements. Il faut aussi simuler
une bouffée très forte suivie du silence.

### Essais

- Avec un signal connu à la place du micro, les niveaux calculés par le GA144 sont
  identiques à ceux de la simulation (vérifié par la liaison série).
- Avec le micro au repos : −64, −64, −60, −65, −69, −69, −73, −73 dB.
- Le pic se déplace bien d'une barre à l'autre en sifflant (vu sur la carte).
- Les barres s'affichent correctement avec le bouton **Terminal** de VS Code.

## Suite possible

Filtre aussi dans `i2smic.ga`, passe-bas, affichage de l'analyseur sur des LED.
