# Logique du premier ordre. Quantifier, c'est décomposer l'atome

> Étape 3 sur 5 du dépôt.

> **Où j'en suis.** En propositionnel, « Anna dort » est un atome opaque, on ne
> peut rien en déduire sur « quelqu'un dort ». Cette étape décompose l'atome,
> et corrige deux fonctions que mon rendu de M1 avait laissées fausses.

---

## Nouveautés par rapport à l'étape 2

| Fichier | Ce que j'ajoute |
|---|---|
| `src/premier_ordre.py` | `Constante` / `Variable` / `Predicat` (trois classes distinctes), `Interpretation`, `Modele`, `Assignation` immuable, formules atomiques et connecteurs, **quantificateurs ∃ et ∀** avec extraction de témoin et de contre-exemple, extensions calculées. |
| `tests/test_premier_ordre.py` | 27 tests, dont la dualité des quantificateurs et la vacuité de l'universelle. |

## Origine universitaire, et deux bugs que je corrige

Seconde partie du devoir de M1 (Timothée Bernard). *« FOL, model checking »*.

En relisant mon rendu, deux fonctions étaient fausses.

```python
# Mon code de M1 :
def assign(self, x, d):
    if self._dic[x] != d:              # KeyError si x n'est pas déjà assignée…
        new_assignment = VarAssignment({x:d})   # …et l'ancienne assignation est perdue
    return new_assignment

def check(self, m, f):                 # quantificateur existentiel
    return self._v, self._phi          # renvoie un TUPLE, pas un booléen
```

La seconde n'était pas seulement un bug. **le quantificateur n'était pas
implémenté du tout**. Sans lui, la logique du premier ordre n'est qu'une
logique propositionnelle plus verbeuse. C'était le cœur du sujet.

## Lancer le code

```bash
python -m src.premier_ordre
```

```bash
python -m tests.test_premier_ordre
```

---

## Trois objets là où le propositionnel n'en demandait qu'un

| | propositionnel | premier ordre |
|---|---|---|
| ce qu'il faut fournir | une valuation | un **domaine**, une **interprétation**, une **assignation** |
| ce qu'un atome dénote | un booléen | l'appartenance d'un n-uplet à une relation |

L'évaluation d'un atome tient en trois temps, et **toute la logique du premier
ordre est là**, le reste n'est que composition.

```python
individus = [interpréter(arg) for arg in arguments]   # constante ou variable
return tuple(individus) in relation(predicat)
```

### Pourquoi trois classes distinctes

L'énoncé imposait `C`, `V`, `P` séparées plutôt que des chaînes de caractères.
Avec des chaînes, on ne peut plus distinguer une constante d'une variable, or
c'est exactement la distinction qui décide de *où* chercher sa valeur.

- une **constante** est interprétée par le modèle, une fois pour toutes,
- une **variable** est interprétée par l'assignation, que les quantificateurs
  modifient.

---

## Le point de conception que je retiens

`Assignation.etendre()` **ne modifie pas** l'assignation courante, elle en
renvoie une nouvelle.

C'est une condition de correction, et non un choix de style. Un quantificateur
boucle sur tout le domaine.

```python
any(phi.evaluer(m, g.etendre(x, d)) for d in m.domaine)
```

Si `etendre` modifiait `g` sur place, l'itération pour `d = 2` verrait la
valeur laissée par `d = 1`. C'est exactement le bug de mon rendu de M1, et
`test_etendre_ne_modifie_pas_l_assignation_courante` le verrouille.

---

## Résultat n°1, le témoin et le contre-exemple

Comme en étape 1, mes quantificateurs ne se contentent pas de répondre.

```
F  ∀x dort(x)
     « tout le monde dort »
     contre-exemple : individu 2        ← Bruno ne dort pas

V  ∃x dort(x)
     « il existe quelqu'un qui dort »
     témoin : individu 1                ← Anna
```

Un vérificateur qui répond « faux » est un juge. Un vérificateur qui exhibe
l'individu fautif est un **outil de diagnostic**.

---

## Résultat n°2, « Tous les chats dorment » dans un monde sans chat

```
extension de « chat » : ∅
∀x (chat(x) → dort(x))        : VRAI
∀x (chat(x) → ¬dort(x))       : VRAI aussi
```

C'est la **vacuité de la quantification universelle.** `∀x (P(x) → Q(x))` est
vraie dès que `P` n'a aucune extension, puisqu'aucun contre-exemple ne peut
exister.

Linguistiquement, « toutes les licornes sont roses » devrait être *bizarre*, pas
*vrai*. C'est un des écarts les plus discutés entre la logique classique et la
sémantique des langues naturelles, et un des endroits où l'on voit clairement
ce que le formalisme capture et ce qu'il rate.

---

## Résultat n°3, l'ambiguïté de portée, désambiguïsée

```
∀x ∃y aime(x, y)  : VRAI
  « chacun aime quelqu'un », le « quelqu'un » peut varier

∃y ∀x aime(x, y)  : FAUX
  « il y a quelqu'un que tout le monde aime », le même pour tous
```

**Les mêmes symboles, dans un ordre différent, et des valeurs de vérité
opposées.**

La phrase française « tout le monde aime quelqu'un » est ambiguë entre ces deux
lectures. La logique du premier ordre ne *résout* pas l'ambiguïté, elle la rend
**explicite**, en donnant deux formules distinctes là où la langue n'a qu'une
phrase.

C'est précisément le service que la sémantique formelle rend à la linguistique.
un langage où l'on ne peut pas être ambigu par accident.

Je teste aussi le seul sens d'implication valide entre les deux.
`∃y ∀x φ` implique `∀x ∃y φ`, jamais l'inverse.

---

## Les extensions calculées

Plutôt que de se contenter d'un booléen, je calcule ce qu'une formule **dit** du
modèle.

| formule φ(x) | extension |
|---|---|
| `dort(x)` | {1, 3} |
| `¬dort(x)` | {2} |
| `∃y aime(x,y)` | {1, 2, 3} |
| `dort(x) ∧ humain(x)` | {1, 3} |

Et je vérifie les propriétés algébriques attendues, l'extension d'une
conjonction est une **intersection**, celle d'une disjonction une **union**.

C'est le vocabulaire de la sémantique formelle, l'**extension** d'un prédicat
est l'ensemble des objets dont il est vrai, son **intension** est la fonction
qui, à chaque monde possible, associe une extension. La logique classique ne
modélise que l'extension, d'où les logiques modales pour aller plus loin.

---

## Une limite théorique, et pourquoi mon code la suppose

Mes quantificateurs énumèrent le domaine. C'est possible **parce que le domaine
est fini**, et mon `Modele` l'impose.

En domaine infini, le model checking du premier ordre est **indécidable**
(Church, Turing, 1936). Ce n'est pas une limite d'implémentation, aucun
programme ne peut le faire. C'est la raison pour laquelle toute la sémantique
computationnelle travaille sur des modèles finis, et pour laquelle la
démonstration automatique en premier ordre est semi-décidable au mieux.

---

## Ce qui reste ouvert

J'écris mes formules à la main.

D'où elles viennent, c'est-à-dire comment on passe d'une phrase française à une
formule, reste entier. C'est le trou le plus visible du projet à ce stade.
