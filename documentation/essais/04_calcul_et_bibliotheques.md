# Calcul et bibliothèques

## `maths.ga`

Vérifiés par la liaison série (calcul dans le nœud 608, envoi par le 708) :

- `negate`, `abs`, `min`, `max`, `/mod`, et les mots ajoutés (`u/mod`, `u*`, `muldiv`,
  `sqrt`, `f*`, `cos`, `sin`, `rnd`…) ;
- double précision : `+u`, `+d`, `-d`, `2*d`, `2/d`, `sign`, `+s`
  (`0x3FFFF + 1` donne bien une retenue dans le mot fort).

Deux erreurs corrigées : `/mod` utilisait `swap`, absent de ga-tools ; `sign` avait une
faute de frappe.

Les mots à retenue exigent d'appeler `clc` avant une chaîne d'additions.

## `logic.ga`

`lsh`, `rsh`, `u2/`, `ior`, `xor`, comparaisons, `bit`, `popcnt`, `rol`, `ror` :
vérifiés par la liaison série.

Sur le F18A, **`or` est un « ou exclusif »** : utiliser `ior` pour le « ou » ordinaire.
`lsh` et `rsh` décalent maintenant exactement `n` fois (l'ancienne copie décalait `n+1`
fois).

## ROM mathématique et `rom.ga`

La ROM mathématique est absente des nœuds de démarrage (708 compris). `rom.ga` en fournit
des copies en RAM (`r.cos`, `r.taps`, `r.interp`, `r.f*`…), vérifiées dans le nœud 708 :
résultats identiques à la ROM pour `cos` et `taps`.

| programme (`examples/`) | ce qu'il fait | état |
|-------------------------|---------------|------|
| `interp708.ga` | interpolation dans le nœud 708 | exécuté sur la carte |
| `fir708.ga` | filtre FIR dans le nœud 708 | exécuté sur la carte |

- `*.`, `*.17`, `poly`, `interp` et `taps` modifient le registre `A`.
- `r.cos` remplit le nœud 708 à côté de `708serial.ga` ; `r.sin` n'y tient pas.
- Les données de ga-tools s'écrivent virgule avant la valeur : `, 450`.

## Filtre IIR avec `*.17`

`examples/iirnodes.ga` fait un passe-haut en deux sections, une par nœud. Sur 65 536
échantillons d'un signal connu, le résultat est identique à celui du même calcul sur le PC
(voir [le microphone](09_microphone_inmp441.md)).
