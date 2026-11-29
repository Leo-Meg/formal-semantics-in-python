"""
Logique du premier ordre : quantificateurs, assignations, model checking.

D'où ça vient
-------------
Seconde partie du devoir de M1 (Timothée Bernard) : *« FOL — model checking »*.
L'énoncé imposait la même architecture qu'en propositionnel — trois classes
distinctes pour les constantes (`C`), les variables (`V`) et les prédicats (`P`),
une fonction d'interprétation, un modèle, et une assignation de variables.

Ce que j'ai raté à l'époque, et que je corrige ici
--------------------------------------------------
En relisant mon rendu, deux fonctions étaient fausses ou incomplètes :

* `VarAssignment.assign` levait une exception si la variable n'était pas déjà
  assignée, alors que son rôle est justement d'en **ajouter** une ;
* `Ex.check` (le quantificateur existentiel) renvoyait `self._v, self._phi` —
  c'est-à-dire un tuple, pas un booléen. La fonction n'était pas implémentée.

Ce n'est pas anodin : **le quantificateur est le cœur du sujet**. Sans lui, la
logique du premier ordre n'est qu'une logique propositionnelle plus verbeuse.
Je le réimplémente donc entièrement, et je teste ce qu'il doit faire.

Ce que la logique du premier ordre ajoute
------------------------------------------
En propositionnel, « Anna dort » est un atome opaque : on ne peut rien en
déduire sur « quelqu'un dort ». Le premier ordre décompose l'atome :

    dort(anna)      un prédicat appliqué à une constante
    ∃x dort(x)      « il existe un individu qui dort »
    ∀x (chat(x) → dort(x))   « tous les chats dorment »

Le prix à payer : il faut un **domaine** d'individus, une fonction
d'**interprétation** qui envoie les constantes vers des individus et les
prédicats vers des relations, et une **assignation** pour les variables libres.
C'est trois objets là où le propositionnel n'en demandait qu'un.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

Individu = int  # les individus du domaine sont représentés par des entiers


# --------------------------------------------------------------------------- #
# 1. Les trois sortes de symboles
# --------------------------------------------------------------------------- #


class Constante:
    """Un nom propre : « anna », « le chat de la voisine ».

    Sa valeur ne dépend **pas** du contexte : elle est fixée une fois pour
    toutes par la fonction d'interprétation du modèle. C'est ce qui la
    distingue d'une variable.
    """

    def __init__(self, nom: str):
        self.nom = nom

    def __eq__(self, autre: object) -> bool:
        return isinstance(autre, Constante) and self.nom == autre.nom

    def __hash__(self) -> int:
        return hash(("C", self.nom))

    def __str__(self) -> str:
        return self.nom

    __repr__ = __str__


class Variable:
    """Une variable individuelle : le « x » de ∀x, ∃x.

    Sa valeur dépend de l'**assignation**, elle-même modifiée par les
    quantificateurs. C'est la distinction que l'énoncé du devoir voulait rendre
    visible en imposant trois classes séparées : constante, variable, prédicat.
    Avec des chaînes de caractères partout, on ne peut plus les distinguer.
    """

    def __init__(self, nom: str):
        self.nom = nom

    def __eq__(self, autre: object) -> bool:
        return isinstance(autre, Variable) and self.nom == autre.nom

    def __hash__(self) -> int:
        return hash(("V", self.nom))

    def __str__(self) -> str:
        return self.nom

    __repr__ = __str__


class Predicat:
    """Un prédicat, avec son **arité** : ``dort`` (1), ``mange`` (2), ``donne`` (3).

    L'arité fait partie de l'identité du prédicat : ``aimer`` binaire et
    ``aimer`` ternaire sont deux symboles différents. C'est pourquoi elle entre
    dans l'égalité et le hachage.
    """

    def __init__(self, nom: str, arite: int):
        assert arite >= 1
        self.nom = nom
        self.arite = arite

    def __eq__(self, autre: object) -> bool:
        return (isinstance(autre, Predicat) and self.nom == autre.nom
                and self.arite == autre.arite)

    def __hash__(self) -> int:
        return hash(("P", self.nom, self.arite))

    def __str__(self) -> str:
        return self.nom

    __repr__ = __str__


# --------------------------------------------------------------------------- #
# 2. Modèle et assignation
# --------------------------------------------------------------------------- #


class Interpretation:
    """La fonction ⟦·⟧ : constantes -> individus, prédicats -> relations.

    Une relation d'arité *n* est un **ensemble de n-uplets** d'individus.
    ``⟦dort⟧ = {(1,), (3,)}`` se lit « les individus 1 et 3 dorment ».

    Détail Python que le devoir signalait explicitement : le 1-uplet contenant
    ``x`` s'écrit ``(x,)`` et non ``(x)``, qui est simplement ``x``. C'est une
    source d'erreurs silencieuses redoutable — ``(1)`` vaut ``1``, et
    ``1 in {(1,)}`` est faux.
    """

    def __init__(self, constantes: dict[Constante, Individu],
                 predicats: dict[Predicat, set[tuple[Individu, ...]]]):
        self.constantes = constantes
        self.predicats = predicats

    def valeur_constante(self, c: Constante) -> Individu:
        if c not in self.constantes:
            raise KeyError(f"la constante « {c} » n'est pas interprétée")
        return self.constantes[c]

    def relation(self, p: Predicat) -> set[tuple[Individu, ...]]:
        """Un prédicat non interprété dénote la relation **vide**.

        Ce choix — celui de l'énoncé — est cohérent : un prédicat dont on ne
        dit rien n'est vrai de personne. C'est l'hypothèse du monde clos.
        """
        return self.predicats.get(p, set())

    def __str__(self) -> str:
        parties = [f"{c}↦{v}" for c, v in self.constantes.items()]
        parties += [f"{p}↦{sorted(r)}" for p, r in self.predicats.items()]
        return "{" + ", ".join(parties) + "}"


class Modele:
    """Un domaine (ensemble fini d'individus) et une interprétation."""

    def __init__(self, domaine: set[Individu], interpretation: Interpretation):
        assert domaine, "le domaine ne peut pas être vide"
        self.domaine = domaine
        self.interpretation = interpretation

    def __str__(self) -> str:
        return f"⟨D={sorted(self.domaine)}, I={self.interpretation}⟩"


class Assignation:
    """Assignation **partielle** de variables à des individus.

    Point de conception essentiel, et l'erreur que j'avais commise en M1 :
    ``etendre`` ne modifie **pas** l'assignation courante, elle en renvoie une
    nouvelle. C'est indispensable, parce qu'un quantificateur explore tout le
    domaine en boucle : si l'assignation était modifiée sur place, les
    itérations se contamineraient les unes les autres.

    L'immuabilité n'est pas ici une élégance de style, c'est une condition de
    correction.
    """

    def __init__(self, valeurs: dict[Variable, Individu] | None = None):
        self.valeurs = dict(valeurs or {})

    def etendre(self, x: Variable, d: Individu) -> Assignation:
        """Renvoie une **nouvelle** assignation où ``x`` vaut ``d``."""
        nouvelles = dict(self.valeurs)
        nouvelles[x] = d
        return Assignation(nouvelles)

    def valeur(self, x: Variable) -> Individu:
        if x not in self.valeurs:
            raise KeyError(
                f"la variable « {x} » est libre : aucune valeur ne lui est "
                "assignée. La formule n'est pas close."
            )
        return self.valeurs[x]

    def __str__(self) -> str:
        return "{" + ", ".join(f"{x}↦{d}" for x, d in self.valeurs.items()) + "}"


# --------------------------------------------------------------------------- #
# 3. Les formules
# --------------------------------------------------------------------------- #


class FormuleFOL(ABC):
    """Formule du premier ordre."""

    @abstractmethod
    def evaluer(self, m: Modele, g: Assignation) -> bool:
        """Valeur de vérité dans le modèle ``m`` sous l'assignation ``g``."""

    @abstractmethod
    def variables_libres(self) -> set[Variable]:
        """Variables non liées par un quantificateur."""

    def est_close(self) -> bool:
        """Une formule close a une valeur de vérité indépendante de l'assignation."""
        return not self.variables_libres()

    def evaluer_close(self, m: Modele) -> bool:
        """Évalue une formule close, en partant de l'assignation vide.

        C'est le ``check_closed`` de l'énoncé. Je vérifie explicitement la
        clôture plutôt que de laisser une `KeyError` surgir au fond de la
        récursion — le message d'erreur est bien plus utile.
        """
        libres = self.variables_libres()
        if libres:
            raise ValueError(
                f"formule non close : variables libres {sorted(str(v) for v in libres)}"
            )
        return self.evaluer(m, Assignation())

    def __and__(self, autre): return ConjFOL(self, autre)
    def __or__(self, autre): return DisjFOL(self, autre)
    def __invert__(self): return NegFOL(self)
    def __rshift__(self, autre): return ImplFOL(self, autre)


class Application(FormuleFOL):
    """Application d'un prédicat à ses arguments : ``dort(x)``, ``mange(anna, y)``.

    C'est le cas atomique. Son évaluation en trois temps :

      1. chaque argument est **interprété** — une constante par la fonction
         d'interprétation, une variable par l'assignation ;
      2. on forme le n-uplet des individus obtenus ;
      3. on teste son appartenance à la relation.

    Toute la logique du premier ordre tient dans ces trois lignes ; le reste
    n'est que composition.
    """

    def __init__(self, predicat: Predicat, arguments: list):
        assert len(arguments) == predicat.arite, (
            f"{predicat} attend {predicat.arite} argument(s), "
            f"{len(arguments)} fourni(s)"
        )
        self.predicat = predicat
        self.arguments = arguments

    def evaluer(self, m: Modele, g: Assignation) -> bool:
        individus = []
        for argument in self.arguments:
            if isinstance(argument, Constante):
                individus.append(m.interpretation.valeur_constante(argument))
            elif isinstance(argument, Variable):
                individus.append(g.valeur(argument))
            else:
                raise TypeError(f"argument invalide : {type(argument)}")
        return tuple(individus) in m.interpretation.relation(self.predicat)

    def variables_libres(self) -> set[Variable]:
        return {a for a in self.arguments if isinstance(a, Variable)}

    def __str__(self) -> str:
        return f"{self.predicat}({', '.join(str(a) for a in self.arguments)})"

    __repr__ = __str__


class NegFOL(FormuleFOL):
    def __init__(self, phi: FormuleFOL):
        self.phi = phi

    def evaluer(self, m, g): return not self.phi.evaluer(m, g)
    def variables_libres(self): return self.phi.variables_libres()
    def __str__(self): return f"¬{self.phi}"
    __repr__ = __str__


class _BinaireFOL(FormuleFOL):
    symbole = "?"

    def __init__(self, gauche: FormuleFOL, droite: FormuleFOL):
        self.gauche, self.droite = gauche, droite

    def variables_libres(self):
        return self.gauche.variables_libres() | self.droite.variables_libres()

    def __str__(self): return f"({self.gauche} {self.symbole} {self.droite})"
    __repr__ = __str__


class ConjFOL(_BinaireFOL):
    symbole = "∧"
    def evaluer(self, m, g):
        return self.gauche.evaluer(m, g) and self.droite.evaluer(m, g)


class DisjFOL(_BinaireFOL):
    symbole = "∨"
    def evaluer(self, m, g):
        return self.gauche.evaluer(m, g) or self.droite.evaluer(m, g)


class ImplFOL(_BinaireFOL):
    symbole = "→"
    def evaluer(self, m, g):
        return (not self.gauche.evaluer(m, g)) or self.droite.evaluer(m, g)


class Existe(FormuleFOL):
    """``∃x φ`` : vraie s'il existe **au moins un** individu du domaine qui,
    assigné à ``x``, rend ``φ`` vraie.

    C'est la clause que mon rendu de M1 n'implémentait pas. Sa traduction en
    Python est pourtant limpide :

        any(phi.evaluer(m, g.etendre(x, d)) for d in m.domaine)

    Deux choses la rendent correcte :

    * ``g.etendre`` renvoie une **nouvelle** assignation, donc les itérations
      ne se contaminent pas ;
    * le domaine est **fini**, donc l'énumération termine. En domaine infini,
      le model checking du premier ordre est indécidable — c'est le théorème de
      Church-Turing, et c'est pourquoi tout ce module suppose un domaine fini.
    """

    def __init__(self, variable: Variable, phi: FormuleFOL):
        self.variable = variable
        self.phi = phi

    def evaluer(self, m: Modele, g: Assignation) -> bool:
        return any(self.phi.evaluer(m, g.etendre(self.variable, d))
                   for d in sorted(m.domaine))

    def variables_libres(self) -> set[Variable]:
        return self.phi.variables_libres() - {self.variable}

    def temoin(self, m: Modele, g: Assignation | None = None) -> Individu | None:
        """Renvoie un individu qui rend la formule vraie, ou ``None``.

        L'analogue du contre-exemple de la version 1 : au lieu de répondre
        « oui, il en existe un », le programme dit **lequel**. C'est ce qui
        transforme un vérificateur en outil de diagnostic.
        """
        g = g or Assignation()
        for d in sorted(m.domaine):
            if self.phi.evaluer(m, g.etendre(self.variable, d)):
                return d
        return None

    def __str__(self) -> str:
        return f"∃{self.variable} {self.phi}"

    __repr__ = __str__


class Pour_tout(FormuleFOL):
    """``∀x φ`` : vraie si **tous** les individus du domaine rendent ``φ`` vraie.

    On pourrait l'écrire ``¬∃x ¬φ`` — les deux quantificateurs sont duaux — mais
    je l'implémente directement : le code est plus lisible et le contre-exemple
    plus facile à extraire.

    Le piège classique du domaine vide : ``∀x φ`` est **vraie** sur un domaine
    vide (aucun contre-exemple possible), alors que ``∃x φ`` est fausse. Mon
    `Modele` interdit le domaine vide, ce qui évite d'avoir à trancher.
    """

    def __init__(self, variable: Variable, phi: FormuleFOL):
        self.variable = variable
        self.phi = phi

    def evaluer(self, m: Modele, g: Assignation) -> bool:
        return all(self.phi.evaluer(m, g.etendre(self.variable, d))
                   for d in sorted(m.domaine))

    def variables_libres(self) -> set[Variable]:
        return self.phi.variables_libres() - {self.variable}

    def contre_exemple(self, m: Modele, g: Assignation | None = None) -> Individu | None:
        """Renvoie un individu qui **viole** la formule, ou ``None``."""
        g = g or Assignation()
        for d in sorted(m.domaine):
            if not self.phi.evaluer(m, g.etendre(self.variable, d)):
                return d
        return None

    def __str__(self) -> str:
        return f"∀{self.variable} {self.phi}"

    __repr__ = __str__


# --------------------------------------------------------------------------- #
# 4. Outils
# --------------------------------------------------------------------------- #


def extension(predicat: Predicat, m: Modele) -> set[tuple[Individu, ...]]:
    """L'extension d'un prédicat : l'ensemble des n-uplets qui le satisfont.

    Vocabulaire de sémantique formelle : l'**extension** d'un prédicat, c'est
    l'ensemble des objets dont il est vrai. Son **intension**, c'est la
    fonction qui, à chaque monde possible, associe une extension. La logique du
    premier ordre classique ne modélise que l'extension — d'où les logiques
    modales et intensionnelles pour aller plus loin.
    """
    return m.interpretation.relation(predicat)


def satisfaisants(phi: FormuleFOL, x: Variable, m: Modele) -> set[Individu]:
    """Les individus qui rendent ``φ(x)`` vraie.

    C'est l'extension **calculée** d'une formule à une variable libre — ce que
    Montague appelle la dénotation d'un prédicat complexe. Utile pour
    comprendre ce qu'une formule « dit » d'un modèle, plutôt que de se
    contenter d'un booléen.
    """
    g = Assignation()
    return {d for d in m.domaine if phi.evaluer(m, g.etendre(x, d))}


def modele_exemple() -> tuple[Modele, dict]:
    """Un petit monde : trois individus, quelques propriétés et relations.

    Domaine : 1 = Anna, 2 = Bruno, 3 = Clara.
    """
    anna, bruno, clara = Constante("anna"), Constante("bruno"), Constante("clara")
    dort = Predicat("dort", 1)
    chat = Predicat("chat", 1)
    humain = Predicat("humain", 1)
    aime = Predicat("aime", 2)

    interpretation = Interpretation(
        constantes={anna: 1, bruno: 2, clara: 3},
        predicats={
            dort: {(1,), (3,)},               # Anna et Clara dorment
            humain: {(1,), (2,), (3,)},        # tous sont humains
            chat: set(),                       # aucun chat dans ce monde
            aime: {(1, 2), (2, 3), (3, 1)},    # un cycle d'affection
        },
    )
    symboles = {"anna": anna, "bruno": bruno, "clara": clara,
                "dort": dort, "chat": chat, "humain": humain, "aime": aime}
    return Modele({1, 2, 3}, interpretation), symboles


if __name__ == "__main__":
    print("=== Logique du premier ordre : model checking ===\n")

    m, s = modele_exemple()
    x, y = Variable("x"), Variable("y")
    print(f"  modèle : {m}")
    print("  (1 = Anna, 2 = Bruno, 3 = Clara)\n")

    # -- 1. Formules atomiques ----------------------------------------------- #
    print("--- Formules atomiques ---\n")
    for phi in [
        Application(s["dort"], [s["anna"]]),
        Application(s["dort"], [s["bruno"]]),
        Application(s["aime"], [s["anna"], s["bruno"]]),
        Application(s["aime"], [s["bruno"], s["anna"]]),
    ]:
        print(f"  {'V' if phi.evaluer_close(m) else 'F'}  {phi}")

    # -- 2. Quantificateurs --------------------------------------------------- #
    print("\n--- Quantificateurs ---\n")
    formules = [
        ("il existe quelqu'un qui dort",
         Existe(x, Application(s["dort"], [x]))),
        ("tout le monde dort",
         Pour_tout(x, Application(s["dort"], [x]))),
        ("tout le monde est humain",
         Pour_tout(x, Application(s["humain"], [x]))),
        ("il existe un chat",
         Existe(x, Application(s["chat"], [x]))),
        ("tous les chats dorment",
         Pour_tout(x, ImplFOL(Application(s["chat"], [x]),
                              Application(s["dort"], [x])))),
        ("tout le monde aime quelqu'un",
         Pour_tout(x, Existe(y, Application(s["aime"], [x, y])))),
        ("quelqu'un est aimé de tous",
         Existe(y, Pour_tout(x, Application(s["aime"], [x, y])))),
    ]
    for description, phi in formules:
        valeur = phi.evaluer_close(m)
        print(f"  {'V' if valeur else 'F'}  {phi}")
        print(f"       « {description} »")
        if isinstance(phi, Existe) and valeur:
            print(f"       témoin : individu {phi.temoin(m)}")
        if isinstance(phi, Pour_tout) and not valeur:
            print(f"       contre-exemple : individu {phi.contre_exemple(m)}")
        print()

    # -- 3. Le vide et le paradoxe ------------------------------------------- #
    print("--- « Tous les chats dorment » est VRAI dans un monde sans chat ---\n")
    print("  C'est la vacuité de la quantification universelle : ∀x (P(x) → Q(x))")
    print("  est vraie dès que P n'a aucune extension. Aucun contre-exemple ne")
    print("  peut exister, donc la formule tient.\n")
    print("  Linguistiquement, « toutes les licornes sont roses » devrait être")
    print("  bizarre, pas vrai. C'est un des écarts les plus discutés entre la")
    print("  logique classique et la sémantique des langues naturelles.\n")

    # -- 4. L'ordre des quantificateurs --------------------------------------- #
    print("--- L'ordre des quantificateurs change tout ---\n")
    tous_aiment = Pour_tout(x, Existe(y, Application(s["aime"], [x, y])))
    un_aime_de_tous = Existe(y, Pour_tout(x, Application(s["aime"], [x, y])))
    print(f"  ∀x ∃y aime(x,y) : {tous_aiment.evaluer_close(m)}")
    print("    « chacun aime quelqu'un » — le « quelqu'un » peut varier\n")
    print(f"  ∃y ∀x aime(x,y) : {un_aime_de_tous.evaluer_close(m)}")
    print("    « il y a quelqu'un que tout le monde aime » — le même pour tous\n")
    print("  Les deux formules ont exactement les mêmes symboles, dans un ordre")
    print("  différent, et des sens complètement différents. C'est l'ambiguïté")
    print("  de portée (scope ambiguity), et c'est précisément ce que la logique")
    print("  du premier ordre permet de DÉSAMBIGUÏSER — là où la phrase française")
    print("  « tout le monde aime quelqu'un » reste ambiguë.\n")

    # -- 5. Extensions calculées ---------------------------------------------- #
    print("--- Ce que le modèle « dit » : les extensions ---\n")
    print(f"  {'formule φ(x)':>40} | extension")
    print("  " + "-" * 58)
    for description, phi in [
        ("dort(x)", Application(s["dort"], [x])),
        ("¬dort(x)", NegFOL(Application(s["dort"], [x]))),
        ("∃y aime(x,y)", Existe(y, Application(s["aime"], [x, y]))),
        ("∃y aime(y,x)", Existe(y, Application(s["aime"], [y, x]))),
        ("dort(x) ∧ humain(x)", ConjFOL(Application(s["dort"], [x]),
                                        Application(s["humain"], [x]))),
    ]:
        print(f"  {description:>40} | {sorted(satisfaisants(phi, x, m))}")

    # -- 6. Formules non closes ------------------------------------------------ #
    print("\n--- Une formule non close n'a pas de valeur de vérité ---\n")
    ouverte = Application(s["dort"], [x])
    print(f"  formule : {ouverte}")
    print(f"  variables libres : {sorted(str(v) for v in ouverte.variables_libres())}")
    try:
        ouverte.evaluer_close(m)
    except ValueError as erreur:
        print(f"  erreur attendue : {erreur}")
    print("\n  « x dort » n'est ni vrai ni faux tant qu'on ne sait pas qui est x.")
    print("  C'est la raison d'être de l'assignation — et la différence de fond")
    print("  avec une variable propositionnelle, qui, elle, est un énoncé complet.")
