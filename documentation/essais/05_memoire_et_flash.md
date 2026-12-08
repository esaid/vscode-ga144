# SRAM externe et flash SPI

## SRAM

Les nœuds 7, 8 et 9 pilotent la mémoire, le nœud 107 sert d'interface à un nœud maître.

| programme (`examples/`) | ce qu'il fait | état |
|-------------------------|---------------|------|
| `sram-demo.ga` | écrit puis relit | vérifié par la liaison série |
| `sramtest.ga` | 4096 mots répartis sur les 16 pages | vérifié par la liaison série : 0 et 0 erreur, puis 4096 erreurs voulues avec un faux motif |

La SRAM sert aussi à enregistrer le son : `i2srec.ga` et `i2sfilt.ga` y rangent 65 536
échantillons de 16 bits avant de les envoyer au PC.

## Référence de la mémoire flash

Tous les essais de flash ont été faits avec la **SST25WF080-75-4I-SAF** (kit version 1,
8 Mbit soit 1 Mo).

Il est possible de la remplacer par la **Winbond W25Q128FWSIG** (kit version 2, 128 Mbit
soit 16 Mo). Elle n'a pas été essayée ici : vérifier avec `ga144_flash.py` (`id`, puis
`write`, qui relit ce qu'il a écrit) et un démarrage sans J26.

`ga144_flash.py` reconnaît la puce installée à son identifiant, l'affiche et limite `save`,
`restore` et `erase` à sa capacité. Vérifié sur le kit en lecture (`id`, `dump`) avec la
SST ; le cas Winbond n'a été testé que sans carte, avec son identifiant simulé.

### Différences entre les deux mémoires (d'après les fiches)

| opération | instruction | SST25WF080B | W25Q128FW |
|-----------|-------------|-------------|-----------|
| lecture (aussi au démarrage) | `03h` + adresse 24 bits | 30 MHz max | 50 MHz max |
| autorisation d'écriture | `06h` | identique | identique |
| écriture d'une page | `02h` + adresse + 1 à 256 octets | identique | identique |
| effacement d'un secteur de 4 Ko | `20h` + adresse | 40 ms typique, 150 max | 100 ms typique, 400 max |
| fin d'opération | `05h`, bit 0 (BUSY) | identique | identique |
| modes SPI | | 0 et 3 | 0 et 3 |

La différence porte sur la protection en écriture : la SST a un registre de statut, la
Winbond trois. `01h 00` ne remet à zéro que le premier, et le bit `CMP` du deuxième
*inverse* la protection (toute la mémoire est protégée si `CMP` = 1 et le premier registre
vaut 0). Il vaut 0 sur une puce neuve. Pour la Winbond, le script envoie aussi `31h 00`
avant d'écrire (pas essayé sur une vraie W25Q128FW). Le troisième registre (`WPS`, 0 en
sortie d'usine) n'est pas modifié.

- SST25WF080-75-4I-SAF est la référence de la nomenclature du kit version 1. La puce testée
  s'identifie comme une **SST25WF080B** (identifiant JEDEC `62 16 14`, `id` affiche
  `0x1614`).
- **Vérifier le boîtier avant de souder** : la W25Q128FWSIG est en SOIC 8 broches de
  **208 mil**, la fiche de la SST25WF080B indique un SOIC de **150 mil**. La Winbond est plus
  large et risque de ne pas tenir sur les pastilles prévues pour le boîtier étroit.
- D'après sa fiche, la W25Q128FWSIG a l'identifiant `EF 60 18` (`id` devrait afficher
  `0x6018`) et porte le marquage `25Q128FWSG`.

## Lecture de la flash

`spiflash.ga` (nœud 705) : identifiant JEDEC `62 16 14` (1 Mo) et 8 premiers octets,
identiques à `ga144_flash.py dump`. Vérifié par la liaison série.

## Démarrage depuis la flash

Terminé et vu sur la carte : Compile, Send, **Stream**, **Flash** et **Flash file** dans
VS Code.

1. Compiler et essayer avec **Send**.
2. **Stream** crée `foo_stream_.bin`.
3. Mettre le cavalier **J26**.
4. **Flash** (le début de la flash est effacé).
5. Retirer **J26** et appuyer sur reset.

Avec J26 retiré, le chargement série ne répond pas.

Dernier programme noté en flash (8 décembre 2026) : `i2sled.ga`, la LED qui suit le son.

**Essai avec la version 1.14.2** (8 décembre 2026, kit version 1) : **Flash** reconnaît la
SST25WF080B (`0x1614`, 1 Mo), écrit 2694 octets (11 pages) et les relit à l'identique.
Cavalier J26 retiré, le programme démarre bien depuis la flash.

Avant d'écrire, sauvegarder le contenu existant :
`python ga144_flash.py COM12 save sauvegarde.bin`. Une copie des 64 premiers Ko de
polyForth se trouve dans `polyforth.bin`.

## La panne « ne démarre pas après coupure »

La cause était **matérielle** : le fil RTS de l'USB, soudé sur votre carte, maintenait le
GA144 en réinitialisation tant qu'aucun programme n'ouvrait le port.

**Correction :** un condensateur de 220 nF en série à la place du fil. Vérifié : démarrage
sur un chargeur, bouton reset, écriture de la flash depuis le PC.

La diode Schottky vers 1,8 V , recommandée en protection, n'est
pas montée , sauf la résistance en serie avec la capacite .

`python ga144_rts.py COM12` permet de tester la ligne de réinitialisation.

**Resté inexpliqué :** polyForth semblait démarrer après une coupure avec le fil direct.

**Leçon :** devant un « ça démarre parfois », vérifier la ligne reset et les conditions
d'observation avant de modifier l'image.
