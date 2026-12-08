# LED et bouton poussoir

## LED sur 500.17 (broche 7)

| programme (`examples/`) | ce qu'il fait | état |
|-------------------------|---------------|------|
| `blink500.ga` | 5 clignotements (`blink`) | vu sur la carte |
| `ledcos.ga` | LED qui « respire » (cosinus et PWM) | vu sur la carte |
| `candle.ga` | flamme de bougie (`rnd` et `pwm`) | vu sur la carte |
| `flashblink.ga` | clignotement permanent, pour la flash | exemple de la flash |
| `i2sled.ga` | la luminosité suit le son du microphone, aussi depuis la flash ([détail](09_microphone_inmp441.md)) | vu sur la carte |

Mots de `Libraries/gpio.ga` : `io.h`, `io.l`, `io.tog`, `?pin`, `wait.h`, `wait.l`,
`blink ( n - )` (250 ms allumée, 250 ms éteinte) et `pwm ( b - )` (une période de 2,6 ms,
`b` de 0 à 256).

## Bouton sur 600.17 (broche 6)

**Câblage :** bouton entre **1,8 V** (jamais 3,3 V) et la broche 6. Le rappel interne
faible vers la masse maintient la broche à 0 ; bouton appuyé = 1.

| programme | principe | état |
|-----------|----------|------|
| `bouton600.ga` | scrutation avec filtre anti-rebond de 30 ms, la LED bascule | vu sur la carte |
| `wakeup600.ga` | le nœud dort jusqu'au changement de la broche | vu sur la carte |
| `boutoninput.ga` (archivé) | première version | ne fonctionne pas (broche flottante, pas de route vers 708) |
| `inputwakeup.ga` (archivé) | premier essai de réveil | n'envoie rien |

Le réveil par broche utilise `wake.h`, `wake.l`, `wake.press` et `wake.release`. Avec le
Terminal, `wakeup600.ga` affiche `1` à l'appui et `0` au relâchement.

## Ce que nous avons appris

Une broche laissée en haute impédance réagit au simple toucher du doigt. C'est ce qui a
conduit à câbler le bouton vers 1,8 V avec le rappel interne vers la masse.

## Idées non réalisées

Appui court et long, compteur d'appuis, `wakeup600` écrit en flash.
