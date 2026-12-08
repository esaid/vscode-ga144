# Outils et méthode

## La chaîne

| étape | outil | résultat |
|-------|-------|----------|
| écrire `foo.ga` | éditeur, avec `require <bibliothèque>` | |
| pré-compiler | `gaparser2` | `foo_.ga` |
| compiler | `ga` (ga-tools) | `foo_assembleur_.ga` (listing) |
| charger | `ga foo_.ga --port COM12` | programme en RAM, perdu à la réinitialisation |

On modifie toujours `foo.ga`, jamais les fichiers terminés par `_.ga`.

Dans VS Code : **Compile**, puis **Send** (mots bruts) ou **Terminal** (clavier et affichage
décodé).

Une ligne `\ terminal: nom` dans le programme demande à **Terminal** un affichage adapté :
`bmp280` (°C et hPa), `inmp441` (niveau sonore) ou `spectre` (analyseur 8 bandes).

Des nœuds communs à plusieurs programmes se placent dans un fichier à inclure
(`include`) : `i2cnodes.ga`, `i2snodes.ga`, `iirnodes.ga`.

## Règles des bibliothèques

- Un mot **seul sur sa ligne** est ajouté une fois au programme et appelé.
- Un mot **dans une ligne** est recopié sur place, sauf s'il contient un `;` de sortie
  anticipée.
- Les mots de bibliothèque sont ajoutés au **dernier nœud** du source.
- Un mot que vous définissez remplace celui de la bibliothèque.

## Pièges rencontrés

- Un nœud n'a que **64 mots de RAM**. Un dépassement peut produire une erreur trompeuse,
  par exemple `unresolved reference: push`.
- Dans le commentaire d'un mot de bibliothèque, ne pas écrire `: ` (utiliser `,`).
- ga-tools ne connaît pas le mot `xor` hors bibliothèque : sur le F18A, `or` est déjà le
  « ou exclusif » (`dup or` donne 0).
- `if` exécute sa branche quand la valeur n'est **pas** nulle, `-if` quand elle est
  positive ou nulle (bit 17 à 0).
- Les mots mathématiques de la ROM sont absents du nœud 708 et des autres nœuds de
  démarrage.
- Les mots de la ROM ne sont pas appelables depuis le code de démarrage d'un nœud :
  utiliser `: main`.
- Un seul programme à la fois peut ouvrir le port série. « Access is denied » signifie que
  le port est déjà pris ; les droits administrateur n'y changent rien.
- Une écriture sur un port bloque jusqu'à la lecture, mais une chaîne de nœuds garde
  plusieurs mots en attente : « tout a été envoyé » ne prouve pas que le dernier nœud a
  tout reçu.

## Problème non résolu

Un démarrage série est parfois **muet ou erroné**, même avec `fibonacci.ga`. La cause est
inconnue. Relancer le programme avant de chercher une erreur dans le code.

Quand un chargement échoue, le PC peut aussi continuer à recevoir les données du
**programme précédent** (vu une fois). Des valeurs sans rapport avec le programme chargé
sont le signe de ce cas. Pour savoir si la carte répond, lancer `fibonacci.ga`.

## Limites connues

- Les binaires Linux `gaparser2` et `ga` sont anciens.
- La vue Simulation de l'extension n'est pas réalisée.
- `prime.ga` ne compile pas (déplacé dans `archive/exemples_non_fonctionnels/`).
- Un `if` sans `then` fait planter ga_tools.
