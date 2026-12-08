# Analogique et filtre FIR

## ADC et DAC du nœud 617

| programme (`examples/`) | câblage | résultat (vérifié par la liaison série) |
|-------------------------|---------|-----------------------------------------|
| `adc617.ga` | aucun | VSS ≈ 13480, VDD ≈ 8520, broche libre ≈ 14 mV |
| `adc_617.ga` | aucun | lectures ≈ 5600 à 5750 (broche 69) |
| `dac617.ga` | J21.1–J21.2 et 75 Ω à la masse | balayage répétable à une dizaine de pas près |

| valeur du DAC | 0 | 128 | 256 | 352 | 511 |
|---------------|---|-----|-----|-----|-----|
| tension mesurée | ≈ 13 mV | 152 mV | 738 mV | 1353 mV | 1762 mV |

Sans la résistance de charge, l'entrée sature dès la valeur 2 du DAC : c'est normal pour
une source de courant sur une entrée à haute impédance. La réponse DAC vers ADC est une
courbe en S, non linéarisée.

## Filtre FIR

Un signal est produit dans le circuit (nœud 516), sort par le DAC, revient par l'ADC, puis
est filtré par un FIR à 8 coefficients (nœud 616).

**Câblage :** J21.1–J21.2 et 75 Ω à la masse.

| programme | script PC | rôle |
|-----------|-----------|------|
| `fir617_loop.ga` | `ga144_fir.py` | boucle sans filtre |
| `fir617_ma8.ga` | `ga144_fir.py` | moyenne glissante sur 8 points |
| `fir617_param.ga` | `ga144_fir_param.py` | coefficients et signal envoyés par le PC |

| filtre | périodes des sinus | gain mesuré | théorie |
|--------|--------------------|-------------|---------|
| moyenne | 64 / 8 | 0,976 / 0,001 | 0,975 / 0,000 |
| passe-haut | 64 / 8 | 0,048 / 0,000 | 0,048 / 0,000 |
| passe-bas 0,08 | 64 / 8 | 0,992 / 0,557 | 0,991 / 0,556 |
| passe-bas 0,15 | 32 / 4 | 0,978 / 0,192 | 0,978 / 0,192 |

La sortie du GA144 diffère du calcul du PC de moins d'un pas de l'ADC.

Un second type de filtre, **IIR**, a été essayé sur le son du microphone : voir
[le microphone](09_microphone_inmp441.md).

## Idées non réalisées

Sortie filtrée sur 117.ao pour un oscilloscope, plus de 16 coefficients sur plusieurs
nœuds, commande dans l'extension, potentiomètre sur l'ADC.
