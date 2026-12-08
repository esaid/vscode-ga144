# BMP280 : Send, Terminal et trame de mesure

Ce document concerne le programme `examples/i2cpress.ga` (température et pression d'un
BMP280 sur le bus I2C du GA144).

## 1. Matériel

| signal | nœud | broche du circuit | connecteur |
|--------|------|-------------------|------------|
| SCL | 317.17 | 52 | J21.5 |
| SDA | 217.17 | 51 | J21.6 |

- Une résistance de rappel de 4,7 kΩ vers **1,8 V** sur SCL et une autre sur SDA (un module
  peut déjà en avoir : vérifier vers quelle tension).
- Masse commune entre le module et la carte.
- **Jamais de 3,3 V ni de 5 V** sur ces broches : alimenter le module en 1,8 V, ou utiliser
  un adaptateur de niveau.
- Adresse du capteur : `0x76`.

## 2. Send ou Terminal ?

Dans VS Code, on commence par **Compile**. Les deux boutons chargent ensuite le même
programme dans le GA144 ; seul l'affichage diffère.

| bouton | ce qu'il lance | affichage |
|--------|----------------|-----------|
| **Send** | `ga --port` | les mots bruts reçus, un par ligne |
| **Terminal** | `ga144_terminal.py` | les valeurs calculées (°C, hPa, altitude) |

**Terminal** décode la trame grâce à cette ligne du programme :

    \ terminal: bmp280

Exemple d'affichage avec **Terminal** :

    19.37 °C   1001.84 hPa   altitude 95 m (atmosphère standard)

Un seul programme à la fois peut utiliser le port série.

## 3. La trame

Environ une fois par seconde, le GA144 envoie **39 mots puis `999`**.

| mots | contenu | exemple |
|------|---------|---------|
| 1 à 3 | accusés de réception (ACK) de l'écriture de la configuration | `0 0 0` |
| 4 à 6 | ACK de la lecture de la calibration | `0 0 0` |
| 7 à 30 | 24 octets de calibration (registres `0x88` à `0x9F`) | `123 111 … 112 23` |
| 31 à 33 | ACK de la lecture de la mesure | `0 0 0` |
| 34 à 36 | pression brute (registres `0xF7` à `0xF9`) | `95 103 176` |
| 37 à 39 | température brute (registres `0xFA` à `0xFC`) | `126 131 128` |
| 40 | fin de trame | `999` |

- Un ACK à `0` signifie que le capteur répond. Une autre valeur signale un problème de
  câblage, d'alimentation ou d'adresse.
- Les octets de calibration sont propres à chaque capteur et identiques d'une trame à
  l'autre.
- Les octets de mesure varient légèrement : c'est le bruit de la mesure.

## 4. Des octets aux valeurs

Le GA144 ne fait aucun calcul : le PC (`ga144_bmp280.py`) applique les formules de la
fiche technique du BMP280.

**Mesure brute (20 bits)**, à partir de trois octets `msb lsb xlsb` :

    brut = msb × 4096 + lsb × 16 + xlsb / 16     (division entière)

Avec l'exemple : pression brute `95 103 176` → 390779 ; température brute
`126 131 128` → 518200.

**Coefficients de calibration** : 12 valeurs de 16 bits, octet de poids faible en premier
(T1, T2, T3, puis P1 à P9). T1 et P1 sont non signés, les autres sont signés. Avec
l'exemple : T1 = 28539, T2 = 26283, T3 = 50.

**Résultat** pour la trame d'exemple : 19,30 °C et 1001,89 hPa, altitude 95 m.

L'altitude suppose une pression de 1013,25 hPa au niveau de la mer. Elle change avec la
météo : seules les différences sur un temps court sont fiables.

## 5. Et avec un autre terminal série ?

Un terminal série ordinaire n'affiche pas la même chose, pour deux raisons.

**Les données sont binaires, pas du texte.** La liaison est à 460800 bauds. Chaque mot
occupe 4 octets :

| octet | contenu |
|-------|---------|
| 1 | `0` (code « mot ») |
| 2 | bits 0 à 7 |
| 3 | bits 8 à 15 |
| 4 | bits 16 et 17 |

Par exemple, `999` arrive sous la forme `00 E7 03 00` (en hexadécimal).

**Le programme est chargé par le port série.** La ligne RTS réinitialise le GA144 : ouvrir
le port avec un autre logiciel peut donc effacer le programme qui vient d'être chargé.

## 6. En ligne de commande

Après la pré-compilation (qui produit `i2cpress_.ga`) :

    python ga144_bmp280.py COM12 examples/i2cpress_.ga
    python ga144_bmp280.py COM12 examples/i2cpress_.ga --count 5

Ce script redémarre la carte de lui-même si rien n'arrive. Le bouton **Terminal** ne le
fait pas : il faut cliquer à nouveau.
