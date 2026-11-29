"""
Tests de la version 3 — logique du premier ordre.

    python -m tests.test_premier_ordre
"""

from __future__ import annotations

from src.premier_ordre import (
    Application,
    Assignation,
    ConjFOL,
    Constante,
    DisjFOL,
    Existe,
    ImplFOL,
    Interpretation,
    Modele,
    NegFOL,
    Pour_tout,
    Predicat,
    Variable,
    extension,
    modele_exemple,
    satisfaisants,
)

M, S = modele_exemple()
X, Y = Variable("x"), Variable("y")


# --------------------------------------------------------------------------- #
# Symboles
# --------------------------------------------------------------------------- #


def test_les_trois_sortes_de_symboles_sont_distinctes() -> None:
    """L'énoncé imposait trois classes séparées, et c'est justifié."""
    assert Constante("a") != Variable("a")
    assert Constante("a") == Constante("a")
    assert Variable("x") == Variable("x")
    # Un ensemble mixte doit contenir les deux.
    assert len({Constante("a"), Variable("a")}) == 2


def test_arite_fait_partie_de_l_identite_du_predicat() -> None:
    assert Predicat("aime", 2) != Predicat("aime", 3)
    assert Predicat("aime", 2) == Predicat("aime", 2)


def test_arite_verifiee_a_la_construction() -> None:
    try:
        Application(Predicat("dort", 1), [Constante("a"), Constante("b")])
    except AssertionError:
        return
    raise AssertionError("une arité incorrecte aurait dû être refusée")


# --------------------------------------------------------------------------- #
# Assignation
# --------------------------------------------------------------------------- #


def test_etendre_ne_modifie_pas_l_assignation_courante() -> None:
    """Condition de CORRECTION, pas de style.

    Un quantificateur boucle sur le domaine : si `etendre` modifiait sur place,
    les itérations se contamineraient.
    """
    g = Assignation({X: 1})
    h = g.etendre(X, 2)
    assert g.valeur(X) == 1, "l'assignation d'origine a été modifiée"
    assert h.valeur(X) == 2


def test_etendre_ajoute_une_variable_absente() -> None:
    """Le bug de mon rendu de M1 : `assign` levait une exception dans ce cas."""
    g = Assignation()
    h = g.etendre(X, 3)
    assert h.valeur(X) == 3


def test_variable_libre_leve_une_erreur() -> None:
    try:
        Assignation().valeur(X)
    except KeyError as erreur:
        assert "libre" in str(erreur)
        return
    raise AssertionError("une variable non assignée aurait dû lever KeyError")


# --------------------------------------------------------------------------- #
# Interprétation et modèle
# --------------------------------------------------------------------------- #


def test_predicat_non_interprete_a_une_extension_vide() -> None:
    inconnu = Predicat("vole", 1)
    assert extension(inconnu, M) == set()
    assert not Existe(X, Application(inconnu, [X])).evaluer_close(M)


def test_constante_non_interpretee_leve_une_erreur() -> None:
    try:
        Application(S["dort"], [Constante("zoé")]).evaluer_close(M)
    except KeyError as erreur:
        assert "zoé" in str(erreur)
        return
    raise AssertionError("une constante non interprétée aurait dû lever KeyError")


def test_domaine_vide_interdit() -> None:
    try:
        Modele(set(), Interpretation({}, {}))
    except AssertionError:
        return
    raise AssertionError("un domaine vide aurait dû être refusé")


# --------------------------------------------------------------------------- #
# Formules atomiques
# --------------------------------------------------------------------------- #


def test_application_de_predicat_unaire() -> None:
    assert Application(S["dort"], [S["anna"]]).evaluer_close(M) is True
    assert Application(S["dort"], [S["bruno"]]).evaluer_close(M) is False


def test_application_de_predicat_binaire_non_symetrique() -> None:
    """L'ordre des arguments compte : aime(anna, bruno) ≠ aime(bruno, anna)."""
    assert Application(S["aime"], [S["anna"], S["bruno"]]).evaluer_close(M) is True
    assert Application(S["aime"], [S["bruno"], S["anna"]]).evaluer_close(M) is False


def test_variables_libres_d_une_application() -> None:
    phi = Application(S["aime"], [X, S["anna"]])
    assert phi.variables_libres() == {X}
    assert not phi.est_close()


# --------------------------------------------------------------------------- #
# Quantificateurs — le cœur du sujet
# --------------------------------------------------------------------------- #


def test_existentiel() -> None:
    """La clause que mon rendu de M1 n'implémentait pas."""
    assert Existe(X, Application(S["dort"], [X])).evaluer_close(M) is True
    assert Existe(X, Application(S["chat"], [X])).evaluer_close(M) is False


def test_universel() -> None:
    assert Pour_tout(X, Application(S["humain"], [X])).evaluer_close(M) is True
    assert Pour_tout(X, Application(S["dort"], [X])).evaluer_close(M) is False


def test_dualite_des_quantificateurs() -> None:
    """``∀x φ`` équivaut à ``¬∃x ¬φ``, et réciproquement."""
    for phi in (Application(S["dort"], [X]), Application(S["humain"], [X]),
                NegFOL(Application(S["dort"], [X]))):
        universel = Pour_tout(X, phi).evaluer_close(M)
        via_existentiel = NegFOL(Existe(X, NegFOL(phi))).evaluer_close(M)
        assert universel == via_existentiel, str(phi)


def test_quantificateur_lie_la_variable() -> None:
    phi = Existe(X, Application(S["aime"], [X, Y]))
    assert phi.variables_libres() == {Y}
    assert Pour_tout(Y, phi).variables_libres() == set()
    assert Pour_tout(Y, phi).est_close()


def test_temoin_est_un_vrai_temoin() -> None:
    """Le programme ne dit pas « oui », il dit **lequel**."""
    phi = Existe(X, Application(S["dort"], [X]))
    temoin = phi.temoin(M)
    assert temoin is not None
    assert Application(S["dort"], [X]).evaluer(M, Assignation({X: temoin}))


def test_aucun_temoin_si_faux() -> None:
    assert Existe(X, Application(S["chat"], [X])).temoin(M) is None


def test_contre_exemple_universel() -> None:
    phi = Pour_tout(X, Application(S["dort"], [X]))
    contre = phi.contre_exemple(M)
    assert contre is not None
    assert not Application(S["dort"], [X]).evaluer(M, Assignation({X: contre}))


def test_aucun_contre_exemple_si_vrai() -> None:
    assert Pour_tout(X, Application(S["humain"], [X])).contre_exemple(M) is None


# --------------------------------------------------------------------------- #
# Les phénomènes qui font l'intérêt du premier ordre
# --------------------------------------------------------------------------- #


def test_vacuite_de_l_universelle() -> None:
    """« Tous les chats dorment » est VRAI dans un monde sans chat.

    C'est un des écarts les plus discutés entre logique classique et sémantique
    des langues naturelles.
    """
    assert extension(S["chat"], M) == set()
    assert Pour_tout(X, ImplFOL(Application(S["chat"], [X]),
                                Application(S["dort"], [X]))).evaluer_close(M)
    # …et même « tous les chats ne dorment pas » est vrai.
    assert Pour_tout(X, ImplFOL(Application(S["chat"], [X]),
                                NegFOL(Application(S["dort"], [X])))).evaluer_close(M)


def test_l_ordre_des_quantificateurs_change_le_sens() -> None:
    """L'ambiguïté de portée, désambiguïsée par la logique.

    « tout le monde aime quelqu'un » est ambigu en français ; les deux lectures
    ont ici des valeurs de vérité différentes.
    """
    chacun_aime = Pour_tout(X, Existe(Y, Application(S["aime"], [X, Y])))
    un_aime_de_tous = Existe(Y, Pour_tout(X, Application(S["aime"], [X, Y])))
    assert chacun_aime.evaluer_close(M) is True
    assert un_aime_de_tous.evaluer_close(M) is False


def test_l_existentiel_universel_implique_l_universel_existentiel() -> None:
    """``∃y ∀x φ`` implique ``∀x ∃y φ``, jamais l'inverse.

    C'est le seul sens d'implication valide entre les deux ordres, et il vaut
    dans tout modèle.
    """
    for predicat in (S["aime"],):
        fort = Existe(Y, Pour_tout(X, Application(predicat, [X, Y])))
        faible = Pour_tout(X, Existe(Y, Application(predicat, [X, Y])))
        if fort.evaluer_close(M):
            assert faible.evaluer_close(M)


# --------------------------------------------------------------------------- #
# Extensions calculées
# --------------------------------------------------------------------------- #


def test_extension_calculee() -> None:
    assert satisfaisants(Application(S["dort"], [X]), X, M) == {1, 3}
    assert satisfaisants(NegFOL(Application(S["dort"], [X])), X, M) == {2}


def test_extension_de_la_conjonction_est_une_intersection() -> None:
    dort = satisfaisants(Application(S["dort"], [X]), X, M)
    humain = satisfaisants(Application(S["humain"], [X]), X, M)
    conjonction = satisfaisants(
        ConjFOL(Application(S["dort"], [X]), Application(S["humain"], [X])), X, M)
    assert conjonction == dort & humain


def test_extension_de_la_disjonction_est_une_union() -> None:
    chat = satisfaisants(Application(S["chat"], [X]), X, M)
    dort = satisfaisants(Application(S["dort"], [X]), X, M)
    disjonction = satisfaisants(
        DisjFOL(Application(S["chat"], [X]), Application(S["dort"], [X])), X, M)
    assert disjonction == chat | dort


def test_formule_non_close_refusee() -> None:
    try:
        Application(S["dort"], [X]).evaluer_close(M)
    except ValueError as erreur:
        assert "non close" in str(erreur)
        return
    raise AssertionError("une formule ouverte aurait dû être refusée")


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
    print("=== Tests — version 3 : logique du premier ordre ===\n")
    executer_tous_les_tests()
