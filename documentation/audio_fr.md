# Audio avec le GA144 et un DAC PCM5102A

Jouez vos fichiers MP3 ou WAV depuis un kit GA144, à travers un module PCM5102A : 46,875 kHz, en mono ou en
stéréo.

| ce que vous voulez | bouton (vue *Send*) | compression | le PC est-il nécessaire pendant la lecture ? | durée maximale |
|---|---|---|---|---|
| écouter tout de suite un fichier du PC | **Stream audio** | oui (ADPCM 4 bits) | oui | pas de limite due au kit |
| mettre un morceau dans le kit, qui le joue seul | **Flash audio** | oui (ADPCM 4 bits) | seulement pour l'écrire | 5 min 35 en stéréo (essayé), 11 min en mono (calculé), sur une flash de 16 Mo |

Vous n'avez rien à compresser vous-même : choisissez un fichier MP3 ou WAV ordinaire, le PC le compresse et la
puce le décompresse.

## 1. Le matériel

- Un kit GA144. **Stream audio** demande la SRAM externe (jamais avec la PSRAM). **Flash audio** demande une
  flash SPI de plus de 1 Mo (le son est rangé à partir de 1 Mo) ; essayé avec une Winbond de 16 Mo.
- Un module PCM5102A et un adaptateur de niveaux TXS0108E.
- Un FT232RL qui fournit l'horloge du son à 6 MHz.

Schéma de câblage : [pcm5102a_cablage.pdf](pcm5102a_cablage.pdf)

| GA144 | TXS0108E (1,8 V vers 3,3 V) | module PCM5102A |
|-------|-----------------------------|-----------------|
| broche 52 (317.17) | A1 -> B1 | BCK |
| broche 60 (517.17) | A2 -> B2 | DIN |
| broche 51 (217.17), 100 Ω en série | A3 -> B3 | LCK |

- **Les broches du module sont SCK, BCK, DIN, LCK, GND, VIN** : DIN est avant LCK. Les inverser donne un
  silence.
- L'horloge vient de l'extérieur : 6 MHz de la broche CBUS3 d'un FT232RL (réglée sur CLK6 avec FT_PROG,
  VCCIO **1,8 V**) vers la broche 59 (417.17). BCK = 3 MHz, LCK = 46,875 kHz.
- Module : pont de soudure SCK fermé (le DAC fabrique son horloge à partir de BCK), H1L = L, H2L = L,
  H3L (XSMT) = H, H4L (FMT) = L. TXS0108E : VA et OE = 1,8 V, VB = 3,3 V (broche A3V3 du module).
- Les sorties sont des sorties ligne : un casque fonctionne, à faible volume.
- **Pour Flash audio : une résistance de pull-up de 1 kΩ entre CS# de la flash (broche 1) et 1,8 V.** Sans
  elle, le lecteur peut ne pas redémarrer après un reset, et seule une coupure d'alimentation le relance
  (avec elle : 10 redémarrages sur 10 resets).

## 2. Les logiciels (une seule fois)

- L'extension, Python, puis :
  `python -m pip install numpy pyserial https://github.com/mschuldt/ga-tools/archive/refs/heads/master.zip`
- `ffmpeg`, pour le MP3 et les formats autres que WAV (`winget install Gyan.FFmpeg` sous Windows,
  `sudo apt install ffmpeg` sous Linux). Fermez puis rouvrez VS Code ensuite.
- Choisissez le port série du kit : **Configuration Serial Port** (vue *Config serial*).

L'audio a été essayé sous Windows.

## 3. Écouter un fichier envoyé par le PC (Stream audio)

1. Mettez le cavalier **J26**.
2. Cliquez sur **Stream audio**, choisissez le fichier, puis *Stereo* ou *Mono*.
3. Le son démarre après quelques secondes. Le panneau de tâche indique le remplissage du tampon de la puce.
4. Pour arrêter, fermez le panneau de tâche, ou cliquez sur un autre bouton série (Send, Terminal, Test...).

## 4. Jouer depuis la flash, sans PC (Flash audio)

1. Mettez le cavalier **J26**.
2. Cliquez sur **Flash audio**, choisissez le fichier, puis *Stereo* ou *Mono*, et confirmez. **Le contenu de
   la flash est effacé** (sauvegardez-le d'abord avec `ga144_flash.py <port> save` si vous en avez besoin).
3. Attendez le message *Sound written*.
4. **Retirez J26** et faites un reset : le morceau joue en boucle.

Le kit joue ensuite à chaque mise sous tension, même sur un chargeur USB (le FT232RL fournit toujours les
6 MHz). Pour changer de morceau, recommencez.

## 5. En cas de problème

| ce qui se passe | à vérifier |
|---|---|
| aucun son | DIN et LCK inversés sur le module (ses broches sont SCK, BCK, **DIN, LCK**) ; présence des 6 MHz sur la broche 59 |
| la puce ne répond pas, ou l'écriture échoue | cavalier J26 **mis** ; bon port série ; aucun autre programme ne l'utilise |
| rien ne joue après **Flash audio** | cavalier J26 **retiré**, puis reset |
| joue une fois après l'écriture, mais pas après un reset | la résistance de 1 kΩ sur CS# de la flash |
| le son sature | baissez le niveau : `--peak -24` en ligne de commande |
| erreur au sujet de `ffmpeg` | installez-le puis redémarrez VS Code, ou donnez un fichier WAV |
| Stream s'arrête sur *the chip does not answer* | relancez **Stream audio** ; essayez *Mono* (il demande une liaison deux fois moins rapide) |

## En ligne de commande

Depuis le dossier de l'extension ou du dépôt (`python3` sous Linux) :

```
python source_python/stream.py    COM14 fichier.mp3 [--stereo] [--start S] [--seconds S] [--peak DB]
python source_python/flashplay.py COM14 fichier.mp3 [--mono]   [--pcm] [--start S] [--seconds S] [--peak DB]
```

Sans option, `stream.py` joue en **mono** et `flashplay.py` écrit en **stéréo**. `--start` et `--seconds`
prennent une partie du fichier. `--peak` est le niveau, -18 dBFS par défaut (une légère saturation a été
entendue à -12). `--pcm` range dans la flash des échantillons 16 bits sans compression (80 s en stéréo, 160 s en
mono, niveau -12 par défaut).

Un court extrait peut aussi être joué depuis la SRAM, sans compression, en boucle tant que le script tourne :

```
python source_python/sramplay.py COM14 fichier.mp3 [--mono] [--start S] [--seconds S] [--peak DB] [--keep S]
```

11 s en stéréo, 22 s en mono ; le chargement de toute la SRAM prend environ 70 s à 460800 bauds (921600
donnait des sommes fausses avec ce script).

## Comment ça marche

- L'**ADPCM** range sur 4 bits la différence avec l'échantillon précédent, avec un pas qui suit le signal :
  quatre fois moins de données qu'avec des échantillons 16 bits. Ici la table des pas compte 8 mots au lieu des
  89 de l'IMA ADPCM, pour tenir dans un nœud (48,7 dB de rapport signal/bruit sur le morceau de test, comme
  l'IMA).
- Le **décodeur** occupe trois nœuds : 513 découpe un mot en 4 codes, 514 calcule le pas, 515 l'échantillon (en
  stéréo, 514 et 515 gardent un état par canal).
- **Stream** (`stream.ga`) : le nœud 708 reçoit, le nœud 106 range les mots dans la SRAM (5,6 s en mono, 2,8 s
  en stéréo) et les donne au décodeur ; après chaque bloc, la puce indique au PC le remplissage du tampon.
  460800 bauds en mono, 921600 en stéréo.
- **Flash** (`flashadpcm.ga`) : le nœud 705 lit les mots dans la flash, sans la SRAM ; le lecteur est à
  l'adresse 0, le son à 1 Mo, et le mot 0xFFFF marque sa fin.
- Les échantillons sont décalés vers le bit de signe (17) par `2* 2*` avant que le nœud 517 ne pilote le DAC.

Vérifié : la somme de contrôle de 196 608 échantillons décodés dans la puce, depuis la liaison série et depuis
la flash, est égale à celle du modèle du PC (`adpcm.py` ; `adpcmtest.py` compare le décodeur seul). Depuis la
flash, 5 min 35 d'un morceau en stéréo ont été jouées jusqu'au bout, proprement, puis ont repris au début. En
streaming depuis le PC, un morceau de 7 min 06 a bien été joué en stéréo. Il arrive que la puce ne
réponde pas au premier bloc d'un streaming (cause inconnue) : `stream.py` la redémarre alors, jusqu'à 3 fois.
