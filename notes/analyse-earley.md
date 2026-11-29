# Analyse syntaxique. L'algorithme d'Earley

> Étape 4 sur 5 du dépôt.

> **Où j'en suis.** Les versions 1 à 3 évaluent des formules logiques, sans dire
> d'où elles viennent. Elles viennent d'une phrase, et de sa structure. Cette
> version construit l'analyseur qui met cette structure au jour.

---

## Nouveautés par rapport à l'étape 3

| Fichier | Ce que j'ajoute |
|---|---|
| `src/earley.py` | Classe `Grammaire` (règles + lexique séparés), états pointés, **tableau d'Earley** complet (prédire / scanner / compléter), **reconstruction des arbres**, affichage ASCII, grammaire ambiguë du français. |
| `tests/test_earley.py` | 24 tests, dont l'accord entre reconnaissance et construction d'arbres. |

## Origine universitaire, et ce que j'y ajoute

Un notebook de M1 (`earley_parser.ipynb`) où j'avais recopié une implémentation
d'Earley **sans jamais l'exécuter** sur autre chose que l'exemple fourni, et
sans extraire d'arbre. Le fichier contenait `State` et `Earley`, et s'arrêtait
là.

Ce qui manquait, et que j'ajoute ici, la **reconstruction des arbres**, le
traitement de l'**ambiguïté**, et une grammaire du français conçue pour être
ambiguë, parce qu'une grammaire qui ne produit qu'une analyse ne montre rien de
ce qui rend l'analyse syntaxique difficile.

## Lancer le code

```bash
python -m src.earley
```

```bash
python -m tests.test_earley
```

---

## Pourquoi Earley

| algorithme | limite |
|---|---|
| descendant récursif | **boucle indéfiniment** sur la récursion à gauche (`GN -> GN GP`), omniprésente en langue naturelle |
| CYK | exige la forme normale de Chomsky, il faut réécrire la grammaire, ce qui **déforme les arbres** |
| **Earley** (1970) | accepte n'importe quelle grammaire hors-contexte, **telle qu'on l'a écrite** |

Complexité. O(n³) au pire, O(n²) pour les grammaires non ambiguës, O(n) pour
les déterministes.

Je vérifie la première ligne du tableau dans
`test_recursion_a_gauche_ne_boucle_pas`, sur une grammaire `A -> A b | a`.

---

## L'algorithme, vu de l'intérieur

Trois opérations remplissent un tableau de `n+1` colonnes.

- **prédire.** L'état attend un non-terminal, on ajoute, dans la *même*
  colonne, une entrée pour chacune de ses productions,
- **scanner.** L'état attend un terminal qui correspond au mot suivant, on
  avance dans la colonne *suivante*. Seule opération qui consomme de l'entrée,
- **compléter.** Un état est fini, on fait avancer tous les états de sa
  colonne d'origine qui l'attendaient.

Sur « le chat dort ».

```
colonne 0                          ← que des PRÉDICTIONS
    P  ->  • GN GV [0]
    GN ->  • Det N [0]
    GN ->  • NP [0]
    …

colonne 1  (après « le »)          ← le déterminant a été SCANNÉ
    GN -> Det • N [0]
    GN -> Det • Adj N [0]

colonne 3  (après « le chat dort »)
  • GV -> V • [2]
  • P  -> GN GV • [0]              ← analyse COMPLÈTE de l'axiome, depuis 0
```

C'est de la **programmation dynamique.** On ne recalcule jamais deux fois la
même analyse partielle. `test_pas_d_etats_dupliques` vérifie que la
déduplication fonctionne, c'est elle qui fait passer d'exponentiel à cubique.

---

## Ce que j'ai ajouté. Les arbres

Reconnaître une phrase, c'est répondre « oui ». **Analyser**, c'est produire sa
structure.

```
└── P
    ├── GN
    │   ├── Det : le
    │   ├── Adj : petit
    │   └── N : chat
    └── GV
        ├── V : mange
        └── GN
            ├── Det : une
            └── N : souris
```

Mes tests vérifient trois propriétés que je considère comme non négociables.

| propriété | test |
|---|---|
| l'arbre couvre **exactement** les mots de la phrase | `test_arbre_couvre_exactement_la_phrase` |
| chaque nœud interne correspond à une **vraie règle** de la grammaire | `test_noeuds_internes_correspondent_a_des_regles` |
| reconnaissance et construction s'**accordent** toujours | `test_accord_entre_reconnaissance_et_construction` |

Le dernier est le plus utile, ce sont deux implémentations indépendantes du
même jugement, et elles se contrôlent mutuellement.

---

## Le résultat central. L'ambiguïté structurale

> « anna voit le chat avec le télescope »

**Deux analyses, produites par la même grammaire :**

```
Analyse 1, le GP est dans le GN
  GV
   ├── V : voit
   └── GN
       ├── Det : le
       ├── N : chat
       └── GP  ← « avec le télescope » modifie « le chat »
```

```
Analyse 2, le GP est dans le GV
  GV
   ├── V : voit
   ├── GN (le chat)
   └── GP  ← « avec le télescope » modifie « voit »
```

Deux **sens** différents, le télescope est l'instrument d'Anna, ou bien le chat
en possède un.

C'est l'ambiguïté de rattachement du groupe prépositionnel, l'exemple canonique
de la syntaxe. **Aucune information syntaxique ne permet de trancher.** Il faut
du sens, du contexte, ou des statistiques.

C'est exactement là que les analyseurs probabilistes puis neuronaux sont
intervenus, non pas pour *analyser mieux*, mais pour **choisir** parmi des
analyses que la grammaire produit toutes légitimement. Je trouve la nuance
importante, le problème n'a jamais été de trouver les analyses, il a toujours
été de les départager.

---

## Le paradoxe de l'analyse syntaxique

| longueur | états | analyses |
|---:|---:|---:|
| 3 | 30 | 1 |
| 6 | 45 | 1 |
| 9 | 63 | 2 |
| 12 | 83 | 3 |

**Reconnaître** une phrase est polynomial. **Énumérer** ses analyses ne l'est
pas, chaque groupe prépositionnel peut se rattacher au verbe ou à n'importe
quel groupe nominal précédent, et le nombre d'arbres suit les nombres de
Catalan.

*(Ma grammaire est petite, donc la croissance reste modeste ici. Je le dis
plutôt que d'extrapoler.)*

C'est la raison d'être des **forêts d'analyse partagées** (SPPF), représenter
exponentiellement d'arbres en espace polynomial, en partageant les sous-analyses
communes. Ma reconstruction, elle, énumère, d'où le paramètre `limite`.

---

## Un choix de conception que je documente

Je reconstruis les arbres **par programmation dynamique sur les segments**
(« quels arbres couvrent exactement `[début, fin)` ? ») plutôt qu'en remontant
les pointeurs du tableau d'Earley.

C'est plus simple à écrire correctement, et surtout cela produit **toutes** les
analyses d'une phrase ambiguë, alors que mon tableau ne conserve qu'un état par
clé et perdrait les alternatives.

Le coût, on recalcule des choses qu'Earley avait déjà établies. Sur des phrases
courtes c'est sans importance, et la mémoïsation limite les dégâts. Je le
signale plutôt que de le cacher.

---

## Ce qui reste ouvert

J'ai l'arbre syntaxique d'un côté et la formule de l'autre, et rien qui les
relie.

Le passage de l'un à l'autre est le morceau qui manque, et je ne sais pas encore
quelle forme il prend.
