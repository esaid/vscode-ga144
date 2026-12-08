# Essais réalisés sur le GA144

État au 8 décembre 2026, sur la carte d'évaluation (port `COM12`, un seul GA144).

| fichier | sujet |
|---------|-------|
| [01_outils_et_methode.md](01_outils_et_methode.md) | chaîne de compilation, boutons, pièges rencontrés |
| [02_led_et_bouton.md](02_led_et_bouton.md) | LED, PWM, bouton poussoir, réveil par broche |
| [03_serie_et_routage.md](03_serie_et_routage.md) | liaison série avec le PC, `wire`, `relay`, ports sans blocage et multiport |
| [04_calcul_et_bibliotheques.md](04_calcul_et_bibliotheques.md) | maths, logique, ROM, double précision |
| [05_memoire_et_flash.md](05_memoire_et_flash.md) | SRAM externe, flash SPI, démarrage autonome, RTS |
| [06_analogique_et_fir.md](06_analogique_et_fir.md) | ADC, DAC, filtre FIR |
| [07_liaisons.md](07_liaisons.md) | réception 18 bits, 1-wire, liaison synchrone |
| [08_i2c.md](08_i2c.md) | maître I2C et capteur BMP280 |
| [09_microphone_inmp441.md](09_microphone_inmp441.md) | microphone I2S INMP441 : niveau, enregistrement WAV, filtre IIR, LED, analyseur de spectre |
| [BMP280 : Send, Terminal et trame](../bmp280_terminal_et_trame.md) | détail de la trame de mesure |

## Câblages qui partagent des broches

| connecteur | broche GA144 | microphone | autres essais |
|------------|--------------|------------|---------------|
| J21.3 | 517.17 | SCK | `sync_pins.ga` ; `onewire517.ga` (à laisser libre) |
| J21.4 | 417.17 | WS | `sync_pins.ga` |
| J21.5 | 317.17 | SD | I2C : SCL du BMP280 |
| J21.6 | 217.17 | | I2C : SDA du BMP280 |

Débrancher le montage qui ne sert pas avant de lancer l'autre. Le filtre FIR (J21.1 et
J21.2), le bouton (600.17) et la LED (500.17) ne gênent pas le microphone.

Extension VS Code à jour au 8 décembre 2026 : **1.14.1** (`ga144-1.14.1.vsix`).

Aide-mémoire sur une page : poster GreenArrays (plan des
nœuds, numéros des pins, registre `io`, adresses des ports, opcodes).

## Questions ouvertes

| question | détail |
|----------|--------|
| lecture multiport à trois ports : valeurs fausses | [03](03_serie_et_routage.md) |
| démarrage série parfois muet ou erroné | [01](01_outils_et_methode.md) |
| 64 mots à zéro, une fois, sur la liaison synchrone | [07](07_liaisons.md) |
| polyForth semblait démarrer avec le fil RTS direct | [05](05_memoire_et_flash.md) |

## Comment lire les états

- **vu sur la carte** : vous l'avez constaté vous-même (LED, bouton, affichage) ;
- **vérifié par la liaison série** : les résultats reçus par le PC ont été contrôlés ;
- **non testé** : le code existe, mais rien ne prouve qu'il fonctionne.
