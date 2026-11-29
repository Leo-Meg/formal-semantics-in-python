# Formal semantics, from sentence to truth value

Logic implemented with no dependencies, where each class in the program is a clause of the mathematical definition.

**Léo Mégret**  
MSc Computational Linguistics, Université Paris Cité

> **Repository status** — step 3 of 5.

---

## Why this repository

This is the part of my Master's where I saw the exact correspondence between a
mathematical definition and a program. A language defined inductively, a semantics
defined clause by clause, and code that is its line-by-line translation.

The original assignment was marked on the code as much as on the result, with an
oral defence. The brief insisted, *"Make sure that your code is clear and well
commented. The quality of your code will be taken into account."* It is the
assignment that taught me the most about program design, and not only about
logic.

The chain runs end to end: a French sentence goes in, a truth value comes out.

---

## Steps

| | Step | Modules | Tests | Detailed note (French) |
|---|---|---|---:|---|
| **1** | Propositional logic: syntax, semantics, model checking | `src/propositionnel.py` | 28 | [`logique-propositionnelle`](notes/logique-propositionnelle.md) |
| **2** | Building models: normal forms and DPLL | `src/sat.py` | 20 | [`formes-normales-et-dpll`](notes/formes-normales-et-dpll.md) |
| **3** | First-order logic: to quantify is to split the atom | `src/premier_ordre.py` | 27 | [`logique-du-premier-ordre`](notes/logique-du-premier-ordre.md) |

**75** tests in total.

---

## What each step found

**1. Propositional logic: syntax, semantics, model checking**  
The solver does not answer *false*, it exhibits the counter-example: the ground is wet and it has not rained. That is the sprinkler.

**2. Building models: normal forms and DPLL**  
On a chain of implications DPLL makes zero decisions, a ×315 speed-up. On the pigeonhole principle it hits the wall — and Haken proved in 1985 that no resolution proof of polynomial size exists.

**3. First-order logic: to quantify is to split the atom**  
`∀x∃y loves(x,y)` is TRUE and `∃y∀x loves(x,y)` is FALSE. Same symbols, different order, opposite values — and French *tout le monde aime quelqu'un* is ambiguous between the two.

---

## Running it

```bash
python -m src.premier_ordre

python -m tests.test_propositionnel
python -m tests.test_sat
python -m tests.test_premier_ordre
```

---

## How I work

**Nothing to download.** The corpus is written into the code. All of my
Master's notebooks began with a `wget` to a university server or a Google Drive
mount. Two years later, half of them no longer run.

**Nothing is claimed without a measurement.** Every figure in this file
corresponds to a command you can re-run.

**Mistakes in my coursework are quoted, not erased.** Where a result I handed in
was wrong or incomplete, I say so and give the correct one.

**Negative results stay.** When an experiment shows the opposite of what I
expected, I write down what I found.

**The code is commented in French**, because that is the language I thought it
out in. The documentation is in English and in French.

---

*Français : [README_FR.md](README_FR.md)*
