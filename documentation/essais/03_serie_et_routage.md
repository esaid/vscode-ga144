# Liaison série et routage entre nœuds

## Liaison avec le PC (nœud 708)

| sens | broche | fichier |
|------|--------|---------|
| GA144 vers PC | 708.1 | `708serial.ga` (`send`) |
| PC vers GA144 | 708.17 | `708recv.ga` (`recv`) |

| programme (`examples/`) | ce qu'il fait | état |
|-------------------------|---------------|------|
| `fibonacci.ga` | suite de Fibonacci | vérifié par la liaison série |
| `fibonacci_key.ga` | un nombre par touche (1 1 2 3 5 8 13 21) | vérifié par la liaison série |
| `echo708.ga` | écho d'octets | vérifié par la liaison série |

- `send ( n - x )` consomme son argument : écrire `recv dup send drop` pour garder la
  touche.
- Les octets reçus pendant que `send` émet sont perdus.
- Pour taper au clavier, utiliser **Terminal** : `ga --port` ne fait qu'écouter.
- Ne pas charger avec `ga --no-listen` puis rouvrir le port : la réouverture réinitialise
  le circuit.

## Routage : les nœuds éloignés passent par leurs voisins

### `wire` (nœud passe-plat)

`ledkey.ga` : une touche tapée sur le PC suit la route 708 → 608 → 508 → … → 501 → 500 et
fait basculer la LED. Écho et routage vérifiés par la liaison série (20 touches), LED vue
sur la carte.

### `relay` (ROM)

| programme | ce qu'il fait | état |
|-----------|---------------|------|
| `relayled.ga` | des instructions envoyées de nœud en nœud commandent la LED | vu sur la carte |
| `relayflash.ga` | touche 1 à 9, la LED clignote N fois | vu sur la carte (3 éclairs pour la touche 3) |

`relay` doit être à la même adresse dans tous les nœuds : il ne faut pas le recopier dans
une bibliothèque.

## Regarder un port sans bloquer (`portpoll.ga`)

Lire un port arrête le nœud jusqu'à ce que le voisin écrive. Le registre `io` permet de
regarder d'abord si le voisin est en train d'écrire :

| port | bit « le voisin écrit » (1) | masque |
|------|-----------------------------|--------|
| right | 15 | `0x8000` |
| down | 13 | `0x2000` |
| left | 11 | `0x800` |
| up | 9 | `0x200` |

    : poll
        1 . +                          ( le travail fait en attendant )
        @b 0x800 and                   ( b = io )
        if drop report main ; then     ( non nul : on peut lire le port )
        drop poll ;

- `right`, `left`, `up` et `down` dépendent du nœud : pour le nœud 608, le port ouest
  (vers 607) est `left`.
- `if` exécute sa branche quand la valeur n'est **pas** nulle (erreur faite au premier
  essai).

**Résultat** (vérifié par la liaison série) : le nœud 607 écrit environ toutes les
millisecondes, le nœud 608 fait à peu près 25 600 tours de boucle entre deux valeurs et
reçoit bien 1, 2, 3…

## Lecture multiport (`multiport.ga`)

Un nœud dort en attendant **plusieurs voisins à la fois** et se réveille au premier qui
écrit. L'adresse combine les ports : `0x1F5` (right et left), `0x165` (left et up),
`0x1C5` (right et up).

    : rd 0x1F5 a! @ out ;          ( dort sur deux ports )

Règle du databook : **un seul voisin à la fois** doit écrire. La lecture n'indique pas qui
a écrit : il faut le mettre dans la valeur.

**Résultats sur la carte** (vérifiés par la liaison série) :

| essai | résultat |
|-------|----------|
| deux ports, les trois paires, nœuds 608 et 404 | toutes les lectures justes, dans l'ordre d'arrivée |
| règle violée : 255 et 3840 écrits en même temps | une seule lecture, valeur **2730** (aucune des deux), les deux écrivains libérés |
| trois ports (`0x1E5`), nœuds 608 et 404 | **valeurs fausses**, reproductibles ; cause inconnue |

Tant que le cas à trois ports n'est pas expliqué, se limiter à deux ports.

## Exemples de ga-tools

| programme | résultat | état |
|-----------|----------|------|
| `port-execution.ga` | nombres pairs de 0 à 20 | vérifié par la liaison série |
| `fast-ram-node.ga` | 2222 1111 | vérifié par la liaison série |
| `3-node-ram.ga`, `3-node-ram-ASM.ga` | 192 valeurs | vérifié par la liaison série |
| `counter.ga`, `715crystal.ga` | | non testés (quartz externe nécessaire) |
| `racecar.ga` | | non testé (oscilloscope nécessaire) |
| `variables.ga` | | non testé (aucune sortie) |
| `hmm-sim.ga` | | non testé (simulation seulement) |
