# Réception 18 bits, 1-wire et liaison synchrone

J21.3 et J21.4 servent aussi au microphone : le débrancher avant les essais 1-wire et
liaison synchrone sur broches.

## Réception de mots de 18 bits (`async.ga`)

Vitesse détectée automatiquement. Exemple `echo18.ga`, côté PC :

    python ga144_terminal.py COM12 examples/echo18_.ga --words

| version | vitesses vérifiées |
|---------|--------------------|
| ROM du nœud 708 | 460800 (écho) ; 460800, 115200, 57600 (blocs) |
| copie en RAM (testée dans le nœud 708) | 30 mots sur 30 de 19200 à 921600 |

Non testé : la copie en RAM sur une autre broche que 708.17.

## 1-wire (`onewire.ga`)

`onewire517.ga` : de 517.17 vers le nœud 617, sans câblage (laisser J21.3 libre).
6 puis 64 mots, aucune erreur.

Non testé : `ow.rcv` avec un fil externe.

## Liaison synchrone (`sync.ga`)

Horloge sur la broche .17, données sur la broche .1.

| programme | principe | état |
|-----------|----------|------|
| `sync300.ga` | liaison simulée par les ports | vérifié par la liaison série (29 essais sur 30) |
| `sync_pins.ga` | vraies broches : J21.3 vers 300.17, J21.4 vers 300.1 | vérifié par la liaison série |

Sur les vraies broches, série finale de 80 essais :

| résultat | nombre |
|----------|--------|
| 64 mots exacts | 74 |
| aucune sortie | 4 |
| sortie brouillée | 1 |
| 64 mots à zéro (avec `r.sget`) | 1 |

Les sorties absentes ou brouillées se produisent aussi sans cette liaison. La cause des
zéros est inconnue.

Non testé : l'émetteur `s.send` (un seul nœud pour les deux broches) sur de vraies
broches. La carte n'a qu'un GA144 : ne pas utiliser le chargement `708-300`.
