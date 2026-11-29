"""
Tests de la version 4 — analyse syntaxique par l'algorithme d'Earley.

    python -m tests.test_earley
"""

from __future__ import annotations

from src.earley import (
    GRAMMAIRE_FRANCAIS,
    AnalyseurEarley,
    Arbre,
    Etat,
    Grammaire,
)

ANALYSEUR = AnalyseurEarley(GRAMMAIRE_FRANCAIS)


# --------------------------------------------------------------------------- #
# États pointés
# --------------------------------------------------------------------------- #


def test_etat_complet_ou_non() -> None:
    etat = Etat("GN", ("Det", "N"), 0, 0)
    assert not etat.est_complet()
    assert etat.symbole_attendu() == "Det"
    assert etat.avancer(None).avancer(None).est_complet()


def test_avancer_ne_modifie_pas_l_etat_courant() -> None:
    etat = Etat("GN", ("Det", "N"), 0, 0)
    suivant = etat.avancer(("mot", "Det", "le"))
    assert etat.point == 0, "l'état d'origine a été modifié"
    assert suivant.point == 1


def test_cle_ignore_les_enfants() -> None:
    """Deux chemins différents vers la même analyse partielle sont le même état."""
    a = Etat("GN", ("Det", "N"), 1, 0, enfants=("x",))
    b = Etat("GN", ("Det", "N"), 1, 0, enfants=("y",))
    assert a.cle() == b.cle()


def test_affichage_de_l_etat() -> None:
    assert str(Etat("GN", ("Det", "N"), 1, 0)) == "GN -> Det • N [0]"


# --------------------------------------------------------------------------- #
# Reconnaissance
# --------------------------------------------------------------------------- #


def test_phrases_grammaticales_reconnues() -> None:
    for phrase in [
        "le chat dort",
        "le petit chat mange une souris",
        "anna voit le chat dans le jardin",
        "anna dort dans le jardin avec le chien",
        "paul regarde le grand chien de le voisin",
    ]:
        assert ANALYSEUR.reconnait(phrase.split()), phrase


def test_phrases_agrammaticales_rejetees() -> None:
    for phrase in [
        "le chat le chien dort",
        "dort le chat",
        "chat dort",           # pas de déterminant
        "le chat",             # pas de verbe
        "le dort chat",
    ]:
        assert not ANALYSEUR.reconnait(phrase.split()), phrase


def test_mot_hors_lexique_rejete() -> None:
    assert not ANALYSEUR.reconnait("le zorglub dort".split())


def test_phrase_vide() -> None:
    assert not ANALYSEUR.reconnait([])


def test_recursion_a_gauche_ne_boucle_pas() -> None:
    """Un analyseur descendant naïf bouclerait indéfiniment ici.

    C'est la raison principale d'utiliser Earley plutôt qu'un analyseur
    descendant récursif.
    """
    grammaire = Grammaire(
        axiome="A",
        regles={"A": [["A", "b"], ["a"]]},
        lexique={"a": ["a"], "b": ["b"]},
    )
    analyseur = AnalyseurEarley(grammaire)
    assert analyseur.reconnait(["a"])
    assert analyseur.reconnait(["a", "b", "b", "b"])
    assert not analyseur.reconnait(["b", "a"])


# --------------------------------------------------------------------------- #
# Le tableau
# --------------------------------------------------------------------------- #


def test_le_tableau_a_n_plus_un_colonnes() -> None:
    mots = "le chat dort".split()
    tableau, _ = ANALYSEUR.analyser(mots)
    assert len(tableau) == len(mots) + 1


def test_colonne_zero_ne_contient_que_des_predictions() -> None:
    tableau, _ = ANALYSEUR.analyser("le chat dort".split())
    assert all(etat.point == 0 and etat.origine == 0 for etat in tableau[0])


def test_etat_acceptant_couvre_toute_la_phrase() -> None:
    mots = "le chat dort".split()
    _, acceptants = ANALYSEUR.analyser(mots)
    assert len(acceptants) >= 1
    for etat in acceptants:
        assert etat.gauche == GRAMMAIRE_FRANCAIS.axiome
        assert etat.est_complet()
        assert etat.origine == 0


def test_pas_d_etats_dupliques() -> None:
    """La déduplication est ce qui rend Earley polynomial."""
    tableau, _ = ANALYSEUR.analyser(
        "anna voit le chat dans le jardin avec le chien".split())
    for colonne in tableau:
        cles = [etat.cle() for etat in colonne]
        assert len(cles) == len(set(cles))


# --------------------------------------------------------------------------- #
# Arbres
# --------------------------------------------------------------------------- #


def test_arbre_couvre_exactement_la_phrase() -> None:
    """Un arbre qui ne couvre pas tous les mots n'est pas une analyse."""
    for phrase in ["le chat dort", "le petit chat mange une souris",
                   "anna voit le chat dans le jardin"]:
        mots = phrase.split()
        for arbre in ANALYSEUR.construire_arbres(mots):
            assert arbre.mots() == mots, (phrase, arbre.parentheses())


def test_racine_est_l_axiome() -> None:
    for arbre in ANALYSEUR.construire_arbres("le chat dort".split()):
        assert arbre.etiquette == GRAMMAIRE_FRANCAIS.axiome


def test_feuilles_ont_la_bonne_categorie() -> None:
    def verifier(arbre: Arbre) -> None:
        if arbre.est_feuille():
            assert arbre.etiquette in GRAMMAIRE_FRANCAIS.categories(arbre.mot)
        else:
            for enfant in arbre.enfants:
                verifier(enfant)

    for arbre in ANALYSEUR.construire_arbres(
            "anna voit le chat dans le jardin".split()):
        verifier(arbre)


def test_noeuds_internes_correspondent_a_des_regles() -> None:
    """Chaque nœud doit correspondre à une production réelle de la grammaire."""
    def verifier(arbre: Arbre) -> None:
        if arbre.est_feuille():
            return
        droite = [e.etiquette for e in arbre.enfants]
        assert droite in GRAMMAIRE_FRANCAIS.productions(arbre.etiquette), (
            f"{arbre.etiquette} -> {' '.join(droite)} n'est pas une règle"
        )
        for enfant in arbre.enfants:
            verifier(enfant)

    for phrase in ["le petit chat mange une souris",
                   "anna voit le chat avec le télescope"]:
        for arbre in ANALYSEUR.construire_arbres(phrase.split()):
            verifier(arbre)


def test_pas_d_arbre_pour_une_phrase_rejetee() -> None:
    assert ANALYSEUR.construire_arbres("dort le chat".split()) == []


def test_accord_entre_reconnaissance_et_construction() -> None:
    """Si la phrase est reconnue, il doit exister au moins un arbre — et
    réciproquement. Deux implémentations indépendantes doivent s'accorder."""
    phrases = ["le chat dort", "dort le chat", "anna voit le chat",
               "le chat le chien dort", "paul mange une souris",
               "anna dort dans le jardin"]
    for phrase in phrases:
        mots = phrase.split()
        assert ANALYSEUR.reconnait(mots) == bool(
            ANALYSEUR.construire_arbres(mots)), phrase


def test_notation_parenthesee_et_dessin() -> None:
    arbre = ANALYSEUR.construire_arbres("le chat dort".split())[0]
    parenthesee = arbre.parentheses()
    assert parenthesee.startswith("(P ")
    assert parenthesee.count("(") == parenthesee.count(")")
    assert "chat" in arbre.dessiner()


def test_profondeur() -> None:
    feuille = Arbre("N", mot="chat")
    assert feuille.profondeur() == 1
    assert Arbre("GN", (feuille,)).profondeur() == 2


# --------------------------------------------------------------------------- #
# Ambiguïté
# --------------------------------------------------------------------------- #


def test_ambiguite_de_rattachement() -> None:
    """L'exemple canonique : « voit le chat avec le télescope ».

    Deux analyses, deux sens : l'instrument d'Anna, ou le télescope du chat.
    """
    arbres = ANALYSEUR.construire_arbres(
        "anna voit le chat avec le télescope".split())
    assert len(arbres) >= 2, len(arbres)
    # Les analyses doivent être réellement différentes.
    assert len({a.parentheses() for a in arbres}) == len(arbres)
    # …tout en couvrant les mêmes mots.
    assert len({tuple(a.mots()) for a in arbres}) == 1


def test_l_ambiguite_croit_avec_les_groupes_prepositionnels() -> None:
    nombres = []
    for phrase in [
        "le chat dort",
        "le chat dort dans le jardin",
        "le chat dort dans le jardin avec le chien",
        "le chat dort dans le jardin avec le chien de le voisin",
    ]:
        nombres.append(len(ANALYSEUR.construire_arbres(phrase.split(), limite=100)))
    assert nombres == sorted(nombres), nombres
    assert nombres[-1] > nombres[0], nombres


def test_phrase_non_ambigue_a_une_seule_analyse() -> None:
    assert len(ANALYSEUR.construire_arbres("le chat dort".split())) == 1


def executer_tous_les_tests() -> None:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    echecs = 0
    for test in tests:
        try:
            test()
            print(f"  [OK]     {test.__name__}")
        except AssertionError as e:
            echecs += 1
            print(f"  [ÉCHEC]  {test.__name__} : {e}")
    print(f"\n{len(tests) - echecs}/{len(tests)} tests passés.")
    if echecs:
        raise SystemExit(1)


if __name__ == "__main__":
    print("=== Tests — version 4 : analyse syntaxique ===\n")
    executer_tous_les_tests()
