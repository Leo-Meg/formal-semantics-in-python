"""
Analyse syntaxique : l'algorithme d'Earley.

D'où ça vient
-------------
Un notebook de M1 (`earley_parser.ipynb`) où j'avais recopié une implémentation
d'Earley sans jamais l'exécuter sur autre chose que l'exemple fourni, et sans
extraire d'arbre. Le fichier contenait la classe `State` et la classe `Earley`,
et s'arrêtait là.

Je le reprends entièrement ici, avec ce qui manquait : la **reconstruction des
arbres**, le traitement de l'**ambiguïté**, et une grammaire du français qui
produit les structures dont j'aurai besoin à la version 5 pour construire des
formules logiques.

Pourquoi Earley plutôt que CYK ou un analyseur descendant
-----------------------------------------------------------
* Un analyseur **descendant récursif** naïf boucle indéfiniment sur une règle
  récursive à gauche (``NP -> NP PP``). Or la récursion à gauche est partout
  dans les grammaires de langues naturelles.
* **CYK** exige la forme normale de Chomsky : il faut réécrire la grammaire, ce
  qui déforme les arbres produits.
* **Earley** (1970) accepte **n'importe quelle grammaire hors-contexte**, telle
  qu'on l'a écrite. Il est en O(n³) dans le pire cas, O(n²) pour les grammaires
  non ambiguës, et O(n) pour les grammaires déterministes.

Le principe, en une phrase
---------------------------
On construit un **tableau** (*chart*) de ``n+1`` colonnes. La colonne ``i``
contient toutes les analyses partielles compatibles avec les ``i`` premiers
mots. Trois opérations le remplissent — *prédire*, *scanner*, *compléter* — et
la phrase est reconnue si la colonne finale contient une analyse complète de
l'axiome commencée en 0.

C'est de la programmation dynamique : on ne recalcule jamais deux fois la même
analyse partielle, et c'est ce qui fait passer d'exponentiel à cubique.
"""

from __future__ import annotations

from dataclasses import dataclass, field


# --------------------------------------------------------------------------- #
# 1. Grammaire
# --------------------------------------------------------------------------- #


class Grammaire:
    """Grammaire hors-contexte : un axiome et des règles ``A -> α``.

    Je distingue les règles **syntagmatiques** (parties droites de non-terminaux)
    du **lexique** (parties droites de mots). Ce n'est pas obligatoire, mais ça
    reflète la façon dont les linguistes écrivent les grammaires — et ça évite
    de mélanger deux choses de nature différente.
    """

    def __init__(self, axiome: str, regles: dict[str, list[list[str]]],
                 lexique: dict[str, list[str]]):
        self.axiome = axiome
        self.regles = regles
        self.lexique = lexique
        self.non_terminaux = set(regles)

    def productions(self, symbole: str) -> list[list[str]]:
        return self.regles.get(symbole, [])

    def categories(self, mot: str) -> list[str]:
        """Catégories possibles d'un mot. Plusieurs = ambiguïté lexicale."""
        return self.lexique.get(mot, [])

    def est_non_terminal(self, symbole: str) -> bool:
        return symbole in self.non_terminaux


# Une grammaire du français, volontairement petite mais **ambiguë** — c'est le
# point : une grammaire qui ne produit qu'une analyse par phrase ne montre rien
# de ce qui rend l'analyse syntaxique difficile.
GRAMMAIRE_FRANCAIS = Grammaire(
    axiome="P",
    regles={
        "P": [["GN", "GV"]],
        # Le français place ses adjectifs avant OU après le nom : « petit chat »
        # mais « chat noir ». Les deux règles sont nécessaires, et leur
        # coexistence est une source d'ambiguïté supplémentaire.
        "GN": [["Det", "N"], ["Det", "N", "GP"], ["NP"],
               ["Det", "Adj", "N"], ["Det", "N", "Adj"]],
        # Un verbe peut être suivi de plusieurs groupes prépositionnels : c'est
        # ce qui rend la grammaire réellement ambiguë, parce que chaque GP peut
        # aussi se rattacher au groupe nominal qui le précède.
        "GV": [["V"], ["V", "GN"], ["V", "GN", "GP"], ["V", "GP"],
               ["V", "GP", "GP"], ["V", "GN", "GP", "GP"]],
        # La récursion à gauche est ici : GP -> Prep GN -> Prep Det N GP -> …
        "GP": [["Prep", "GN"]],
    },
    lexique={
        "le": ["Det"], "la": ["Det"], "un": ["Det"], "une": ["Det"],
        "chat": ["N"], "chien": ["N"], "souris": ["N"], "jardin": ["N"],
        "télescope": ["N"], "homme": ["N"], "femme": ["N"], "voisin": ["N"],
        "anna": ["NP"], "paul": ["NP"],
        "dort": ["V"], "voit": ["V"], "mange": ["V"], "regarde": ["V"],
        "petit": ["Adj"], "grand": ["Adj"], "noir": ["Adj"],
        "dans": ["Prep"], "avec": ["Prep"], "sur": ["Prep"], "de": ["Prep"],
    },
)


# --------------------------------------------------------------------------- #
# 2. Les états du tableau
# --------------------------------------------------------------------------- #


@dataclass
class Etat:
    """Une règle **pointée** : ``A -> α • β``, avec la position de départ.

    Le point marque ce qui a déjà été reconnu. ``GN -> Det • N`` signifie :
    « je cherche un GN, j'ai vu le déterminant, il me manque le nom ».

    ``origine`` est la colonne où l'analyse a commencé — c'est ce qui permet de
    savoir, quand l'état est complet, quel segment de la phrase il couvre.

    ``enfants`` est mon ajout par rapport au notebook de M1 : les états
    complets qui ont servi à faire avancer le point. C'est ce qui permet de
    **reconstruire l'arbre** à la fin, au lieu de se contenter de « oui, la
    phrase est reconnue ».
    """

    gauche: str
    droite: tuple[str, ...]
    point: int
    origine: int
    enfants: tuple = field(default=(), compare=False, repr=False)

    def est_complet(self) -> bool:
        return self.point >= len(self.droite)

    def symbole_attendu(self) -> str | None:
        return None if self.est_complet() else self.droite[self.point]

    def avancer(self, enfant) -> Etat:
        """Fait avancer le point d'un cran, en mémorisant l'enfant consommé."""
        return Etat(self.gauche, self.droite, self.point + 1, self.origine,
                    self.enfants + (enfant,))

    def cle(self) -> tuple:
        """Identité d'un état, **sans** les enfants.

        Deux états ayant la même règle, le même point et la même origine sont
        le même état, même s'ils ont été construits par des chemins différents.
        C'est ce qui rend la programmation dynamique possible — et c'est aussi
        ce qui fait qu'une phrase ambiguë a *un* état final mais *plusieurs*
        arbres.
        """
        return (self.gauche, self.droite, self.point, self.origine)

    def __str__(self) -> str:
        avant = " ".join(self.droite[:self.point])
        apres = " ".join(self.droite[self.point:])
        return f"{self.gauche} -> {avant} • {apres} [{self.origine}]"


@dataclass
class Arbre:
    """Arbre d'analyse. Une feuille porte un mot, un nœud interne des enfants."""

    etiquette: str
    enfants: tuple = ()
    mot: str | None = None

    def est_feuille(self) -> bool:
        return self.mot is not None

    def mots(self) -> list[str]:
        if self.est_feuille():
            return [self.mot]
        return [m for enfant in self.enfants for m in enfant.mots()]

    def profondeur(self) -> int:
        return 1 if self.est_feuille() else 1 + max(
            (e.profondeur() for e in self.enfants), default=0)

    def parentheses(self) -> str:
        """Notation entre parenthèses : ``(P (GN (Det le) (N chat)) (GV (V dort)))``."""
        if self.est_feuille():
            return f"({self.etiquette} {self.mot})"
        return f"({self.etiquette} {' '.join(e.parentheses() for e in self.enfants)})"

    def dessiner(self, prefixe: str = "", dernier: bool = True) -> str:
        """Arbre en art ASCII, bien plus lisible que les parenthèses."""
        connecteur = "└── " if dernier else "├── "
        etiquette = f"{self.etiquette} : {self.mot}" if self.est_feuille() else self.etiquette
        lignes = [prefixe + connecteur + etiquette]
        suite = prefixe + ("    " if dernier else "│   ")
        for i, enfant in enumerate(self.enfants):
            lignes.append(enfant.dessiner(suite, i == len(self.enfants) - 1))
        return "\n".join(lignes)


# --------------------------------------------------------------------------- #
# 3. L'analyseur
# --------------------------------------------------------------------------- #


class AnalyseurEarley:
    """Analyseur d'Earley, avec reconstruction des arbres.

    Les trois opérations, et ce que chacune signifie :

    * **prédire** — l'état attend un non-terminal ``B`` : on ajoute dans la
      *même* colonne un état ``B -> • γ`` pour chaque production de ``B``.
      « Je cherche un GN ici, donc je pourrais commencer un Det ou un NP. »
    * **scanner** — l'état attend un terminal qui correspond au mot suivant :
      on fait avancer le point dans la colonne *suivante*. C'est la seule
      opération qui consomme de l'entrée.
    * **compléter** — un état est complet : on fait avancer tous les états de sa
      colonne d'origine qui l'attendaient. « J'ai fini ce GN, donc tous ceux qui
      espéraient un GN à cette position peuvent avancer. »
    """

    def __init__(self, grammaire: Grammaire):
        self.grammaire = grammaire

    def analyser(self, mots: list[str]) -> tuple[list[list[Etat]], list[Etat]]:
        """Construit le tableau. Renvoie ``(tableau, états finaux acceptants)``."""
        n = len(mots)
        tableau: list[list[Etat]] = [[] for _ in range(n + 1)]
        vus: list[dict] = [{} for _ in range(n + 1)]

        def ajouter(colonne: int, etat: Etat) -> None:
            """Ajoute un état, en évitant les doublons.

            Note importante : je garde le **premier** état pour une clé donnée.
            Sur une phrase ambiguë, les analyses alternatives ne sont donc pas
            toutes conservées dans le tableau — c'est pour cela que
            `construire_arbres` reconstruit les arbres depuis la grammaire
            plutôt que depuis les pointeurs du tableau.
            """
            cle = etat.cle()
            if cle not in vus[colonne]:
                vus[colonne][cle] = etat
                tableau[colonne].append(etat)

        for droite in self.grammaire.productions(self.grammaire.axiome):
            ajouter(0, Etat(self.grammaire.axiome, tuple(droite), 0, 0))

        for i in range(n + 1):
            j = 0
            while j < len(tableau[i]):
                etat = tableau[i][j]
                j += 1

                if etat.est_complet():
                    # COMPLÉTER
                    for antecedent in list(tableau[etat.origine]):
                        if antecedent.symbole_attendu() == etat.gauche:
                            ajouter(i, antecedent.avancer(etat))
                    continue

                attendu = etat.symbole_attendu()
                if self.grammaire.est_non_terminal(attendu):
                    # PRÉDIRE
                    for droite in self.grammaire.productions(attendu):
                        ajouter(i, Etat(attendu, tuple(droite), 0, i))
                elif i < n and attendu in self.grammaire.categories(mots[i]):
                    # SCANNER
                    ajouter(i + 1, etat.avancer(("mot", attendu, mots[i])))

        acceptants = [
            etat for etat in tableau[n]
            if (etat.gauche == self.grammaire.axiome and etat.est_complet()
                and etat.origine == 0)
        ]
        return tableau, acceptants

    def reconnait(self, mots: list[str]) -> bool:
        return bool(self.analyser(mots)[1])

    # ------------------------------------------------------------------ #
    # Reconstruction des arbres
    # ------------------------------------------------------------------ #

    def construire_arbres(self, mots: list[str], limite: int = 20) -> list[Arbre]:
        """Tous les arbres d'analyse de la phrase.

        Je reconstruis par programmation dynamique sur les **segments** : pour
        chaque triplet ``(symbole, début, fin)``, quels arbres couvrent
        exactement ce segment ? C'est plus simple à écrire correctement que de
        remonter les pointeurs du tableau d'Earley, et cela produit
        **toutes** les analyses d'une phrase ambiguë.

        Le coût : on recalcule des choses qu'Earley avait déjà établies. Sur des
        phrases courtes c'est sans importance, et la mémoïsation limite les
        dégâts. Un vrai analyseur construirait une *forêt d'analyse partagée*
        (SPPF) — structure compacte qui représente exponentiellement d'arbres en
        espace polynomial.
        """
        memo: dict[tuple[str, int, int], list[Arbre]] = {}

        def arbres(symbole: str, debut: int, fin: int) -> list[Arbre]:
            cle = (symbole, debut, fin)
            if cle in memo:
                return memo[cle]
            memo[cle] = []  # protection contre la récursion infinie
            resultats: list[Arbre] = []

            # Cas terminal : un seul mot, de la bonne catégorie.
            if fin - debut == 1 and symbole in self.grammaire.categories(mots[debut]):
                resultats.append(Arbre(symbole, mot=mots[debut]))

            for droite in self.grammaire.productions(symbole):
                for decoupage in self._decoupages(len(droite), debut, fin):
                    sous_arbres: list[list[Arbre]] = []
                    for sous_symbole, (d, f) in zip(droite, decoupage):
                        possibles = arbres(sous_symbole, d, f)
                        if not possibles:
                            sous_arbres = []
                            break
                        sous_arbres.append(possibles)
                    if not sous_arbres:
                        continue
                    for combinaison in self._produit(sous_arbres, limite):
                        resultats.append(Arbre(symbole, tuple(combinaison)))
                        if len(resultats) >= limite:
                            break

            memo[cle] = resultats[:limite]
            return memo[cle]

        return arbres(self.grammaire.axiome, 0, len(mots))

    @staticmethod
    def _decoupages(nb_parties: int, debut: int, fin: int):
        """Toutes les façons de couper ``[debut, fin)`` en ``nb_parties`` morceaux
        non vides."""
        if nb_parties == 1:
            yield [(debut, fin)]
            return
        for milieu in range(debut + 1, fin - nb_parties + 2):
            for reste in AnalyseurEarley._decoupages(nb_parties - 1, milieu, fin):
                yield [(debut, milieu)] + reste

    @staticmethod
    def _produit(listes: list[list[Arbre]], limite: int):
        """Produit cartésien borné, pour ne pas exploser sur les phrases très
        ambiguës."""
        import itertools
        for i, combinaison in enumerate(itertools.product(*listes)):
            if i >= limite:
                return
            yield list(combinaison)


def afficher_tableau(tableau: list[list[Etat]], mots: list[str],
                     colonnes: list[int] | None = None) -> str:
    """Affiche quelques colonnes du tableau, pour voir l'algorithme travailler."""
    lignes = []
    for i in (colonnes if colonnes is not None else range(len(tableau))):
        entete = f"  colonne {i}"
        if i > 0:
            entete += f"  (après « {' '.join(mots[:i])} »)"
        lignes.append(entete)
        for etat in tableau[i][:8]:
            marque = "•" if etat.est_complet() else " "
            lignes.append(f"    {marque} {etat}")
        if len(tableau[i]) > 8:
            lignes.append(f"    … et {len(tableau[i]) - 8} autres états")
        lignes.append("")
    return "\n".join(lignes)


if __name__ == "__main__":
    print("=== Analyse syntaxique : l'algorithme d'Earley ===\n")

    analyseur = AnalyseurEarley(GRAMMAIRE_FRANCAIS)

    # -- 1. Reconnaissance ---------------------------------------------------- #
    print("--- Reconnaître ou rejeter ---\n")
    phrases = [
        "le chat dort",
        "le petit chat mange une souris",
        "anna voit le chat dans le jardin",
        "le chat le chien dort",          # agrammaticale
        "dort le chat",                    # agrammaticale (ordre)
        "anna dort dans le jardin avec le chien",
    ]
    for phrase in phrases:
        mots = phrase.split()
        reconnue = analyseur.reconnait(mots)
        print(f"  {'OK ' if reconnue else 'NON'}  « {phrase} »")

    # -- 2. Le tableau -------------------------------------------------------- #
    print("\n--- Le tableau, colonne par colonne ---\n")
    mots = "le chat dort".split()
    tableau, acceptants = analyseur.analyser(mots)
    print(afficher_tableau(tableau, mots, colonnes=[0, 1, 3]))
    print(f"  états acceptants dans la dernière colonne : {len(acceptants)}")
    for etat in acceptants:
        print(f"    {etat}")

    print(
        "\n  Colonne 0 : que des PRÉDICTIONS — l'analyseur énumère ce qu'il\n"
        "  pourrait trouver. Colonne 1 : le déterminant a été SCANNÉ. Colonne 3 :\n"
        "  la phrase est COMPLÈTE, avec P -> GN GV • [0].\n"
    )

    # -- 3. L'arbre ----------------------------------------------------------- #
    print("--- Reconstruire l'arbre ---\n")
    arbres = analyseur.construire_arbres("le petit chat mange une souris".split())
    print(f"  {len(arbres)} analyse(s)\n")
    print(arbres[0].dessiner())
    print(f"\n  {arbres[0].parentheses()}")

    # -- 4. L'ambiguïté ------------------------------------------------------- #
    print("\n--- L'ambiguïté structurale ---\n")
    phrase = "anna voit le chat avec le télescope"
    arbres = analyseur.construire_arbres(phrase.split())
    print(f"  « {phrase} »")
    print(f"  {len(arbres)} analyses distinctes\n")
    for i, arbre in enumerate(arbres, 1):
        print(f"  Analyse {i} :")
        print("\n".join("  " + l for l in arbre.dessiner().splitlines()))
        print()

    print(
        "  Ces deux arbres correspondent à deux SENS différents :\n"
        "    1. le télescope est l'instrument d'Anna (rattachement au GV) ;\n"
        "    2. le chat possède un télescope (rattachement au GN).\n"
        "\n"
        "  C'est l'ambiguïté de rattachement du groupe prépositionnel, l'exemple\n"
        "  canonique de la syntaxe. Aucune information syntaxique ne permet de\n"
        "  trancher : il faut du sens, du contexte, ou des statistiques.\n"
        "\n"
        "  C'est exactement là que les analyseurs probabilistes puis neuronaux\n"
        "  sont intervenus — non pas pour analyser mieux, mais pour CHOISIR\n"
        "  parmi des analyses que la grammaire produit toutes légitimement.\n"
    )

    # -- 5. Le coût ----------------------------------------------------------- #
    print("--- Le coût de l'analyse ---\n")
    print(f"  {'longueur':>9} | {'états':>7} | {'analyses':>9} | phrase")
    print("  " + "-" * 60)
    croissantes = [
        "le chat dort",
        "le chat dort dans le jardin",
        "le chat dort dans le jardin avec le chien",
        "le chat dort dans le jardin avec le chien de le voisin",
    ]
    for phrase in croissantes:
        mots = phrase.split()
        tableau, _ = analyseur.analyser(mots)
        nb_etats = sum(len(colonne) for colonne in tableau)
        nb_arbres = len(analyseur.construire_arbres(mots, limite=100))
        apercu = phrase if len(phrase) <= 34 else phrase[:33] + "…"
        print(f"  {len(mots):>9} | {nb_etats:>7} | {nb_arbres:>9} | « {apercu} »")

    print(
        "\n  Le nombre d'états croît doucement (O(n²) en théorie). Le nombre\n"
        "  d'ANALYSES, lui, augmente dès qu'on empile des groupes prépositionnels :\n"
        "  chacun peut se rattacher au verbe ou à n'importe quel groupe nominal\n"
        "  qui le précède.\n"
        "\n"
        "  Ma grammaire est petite, donc la croissance reste modeste ici (1, 1, 2,\n"
        "  3). Avec une grammaire réaliste, le nombre d'analyses d'une phrase à n\n"
        "  groupes prépositionnels suit les nombres de Catalan — exponentiel.\n"
        "\n"
        "  C'est le paradoxe de l'analyse syntaxique : reconnaître une phrase est\n"
        "  polynomial, mais ÉNUMÉRER ses analyses ne l'est pas. D'où les forêts\n"
        "  partagées (SPPF), qui représentent exponentiellement d'arbres en\n"
        "  espace polynomial — et d'où l'intérêt de savoir en choisir un seul."
    )
