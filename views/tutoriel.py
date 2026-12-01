"""Page Tutoriel : comment utiliser Mr investor, du premier lancement à la routine quotidienne et hebdomadaire."""

# DÉROGATION règle 4 : page Streamlit exécutée de haut en bas à chaque interaction ;
# le contenu est déclaré dans STEPS, la page ne fait qu'afficher.
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from brvm import db, glossary, ui

VIDEO = Path(__file__).resolve().parent.parent / "assets" / "tutoriel.mp4"


@dataclass(frozen=True)
class Step:
    """Une étape du tutoriel : page concernée, objectif, gestes à faire, conseil."""

    title: str
    page: str
    icon: str
    goal: str
    how: tuple[str, ...]
    tip: str


STEPS = (
    Step(
        "Charger les données",
        "views/reglages.py",
        ":material/settings:",
        "Avoir les cours des 48 actions et des indices sur plusieurs années : tout le reste en dépend.",
        (
            "Ouvre **Réglages**.",
            "Dans « Télécharger depuis Sika Finance », laisse 10 ans et clique sur **Télécharger / compléter l'historique** "
            "(2 à 3 minutes la première fois, quelques secondes ensuite).",
            "Recopie la **grille de frais de ta SGI** (courtage, minimum par ordre, droits de garde) et clique sur "
            "**Enregistrer les frais**.",
        ),
        "Le bandeau à gauche indique la date des derniers cours. Sur la page Accueil, **Mettre à jour les cours** "
        "rafraîchit la séance du jour.",
    ),
    Step(
        "Trouver ton profil de risque",
        "views/optimiseur.py",
        ":material/tune:",
        "Savoir quelle part d'actions et quelles actions conviennent à ta tolérance au risque.",
        (
            "Ouvre **Mon portefeuille idéal** et réponds aux 6 questions (ou règle le **Goût du risque** à la main "
            "dans « Choisir directement »).",
            "À l'étape 2, indique ton **capital** et, si besoin, les contraintes : poids maximum par action et par secteur, "
            "obligations autorisées ou non.",
            "Lis le résultat : répartition, rendement espéré, volatilité, « mauvaise année » et la liste des **ordres "
            "d'achat**, frais compris, à transmettre à ta SGI.",
        ),
        "La frontière efficiente montre où se situe ton portefeuille par rapport aux profils prudent, modéré et "
        "dynamique. Les performances passées sont volontairement rabotées : 2024-2026 ne se répéteront pas forcément.",
    ),
    Step(
        "Projeter ton plan d'épargne",
        "views/simulations.py",
        ":material/insights:",
        "Voir où le plan peut t'amener dans 10 ans, et avec quelle probabilité tu atteins ton objectif.",
        (
            "Ouvre **Simuler mon plan**, saisis le capital de départ, le versement mensuel, la durée et l'objectif.",
            "Choisis la source du rendement : le portefeuille de l'optimiseur, un profil type, ton portefeuille virtuel "
            "ou tes propres hypothèses.",
            "Lis la **fourchette** (médiane, 50 % et 90 % des cas) et la **probabilité d'atteindre l'objectif**, puis "
            "clique sur **Calculer le versement nécessaire**.",
        ),
        "Regrouper les versements en un ordre tous les 2 ou 3 mois réduit le poids du courtage minimum.",
    ),
    Step(
        "Créer la copie de ton portefeuille réel",
        "views/portefeuille.py",
        ":material/account_balance_wallet:",
        "Suivre ton vrai portefeuille au cours du jour, frais, dividendes et impôt compris.",
        (
            "Depuis **Mon portefeuille idéal**, **Suivre ce portefeuille** reprend les ordres proposés ; sinon, "
            "**Mon portefeuille › Nouveau portefeuille**.",
            "Pour un achat, une vente, un dépôt ou un dividende, le bouton **Nouvelle opération** de l'Accueil suffit "
            "(frais calculés tout seuls). Pour le reste, **Mon portefeuille › Saisir une opération** : recopie chaque "
            "avis d'opéré : dépôt, achat, vente (quantité, cours, frais "
            "réels), dividende reçu, droits de garde.",
            "**Positions et performance** donne la valeur, la plus-value, la valeur si tout était vendu aujourd'hui et la "
            "comparaison avec le BRVM Composite. **Dividendes à recevoir** propose ceux du calendrier auxquels tu as droit.",
        ),
        "Les achats antérieurs au fractionnement Sonatel sont convertis automatiquement en actions actuelles. "
        "**Import / export** accepte un CSV si tu as déjà un historique.",
    ),
    Step(
        "Suivre l'actualité qui fait bouger tes actions",
        "views/veille.py",
        ":material/radar:",
        "Repérer les nouvelles (Côte d'Ivoire, UEMOA, Afrique, monde) qui peuvent peser sur une action.",
        (
            "Ouvre **Veille** et lance la collecte des actualités, puis l'analyse des nouveaux articles.",
            "Chaque article reçoit une portée, une catégorie (propre à la société ou extérieure) et un score de -2 à +2 "
            "pour les actions concernées.",
            "Le **signal** de chaque action résume les 60 derniers jours ; les **indicateurs** suivent cacao, pétrole, "
            "change et taux.",
        ),
        "Sans clé API Claude, l'analyse des articles se fait par mots-clés, plus grossière ; la note du jour (étape 7) "
        "relit la veille et l'actualité avec Claude. Les scores aident à lire l'actualité, ce ne sont pas des conseils "
        "d'achat ou de vente.",
    ),
    Step(
        "Lire les documents officiels",
        "views/documents.py",
        ":material/description:",
        "Disposer des chiffres officiels de la BRVM : cours, PER, rendements, assemblées, comptes annuels.",
        (
            "Onglet **Bulletins de la cote** : **Importer les derniers BOC**, puis choisis une séance. Le graphique "
            "PER / rendement repère en ambre les actions moins chères que le marché et rapportant plus de 5 %.",
            "Onglet **États financiers** : choisis une société, mets à jour la liste de ses rapports, puis **Analyser ce "
            "rapport** pour extraire chiffre d'affaires, résultat net, capitaux propres…",
            "Onglet **Agenda des émetteurs** : communiqués, dividendes annoncés et assemblées générales.",
        ),
        "Les rapports scannés sont lus par reconnaissance de caractères, ou par l'IA si la clé API Claude est configurée. "
        "Les chiffres lus par règles sont marqués "
        "« confiance faible » : vérifie-les sur le document avant de t'en servir.",
    ),
    Step(
        "Fixer tes objectifs et lire la note du jour",
        "views/objectifs.py",
        ":material/flag:",
        "Donner un cap à ta semaine et recevoir chaque matin l'analyse de Claude : ce qui a bougé et ce qu'il faut étudier.",
        (
            "Ouvre **Objectifs et note du jour**, choisis la semaine et clique sur **Ajouter un objectif**.",
            "Choisis la nature : **Action à mener** (verser 20 000 F, ramener une ligne sous 15 %, lire un rapport) ou "
            "**Objectif chiffré** (une valeur visée, avec son unité). Coche-le quand il est atteint, ou abandonne-le.",
            "Le lendemain matin, lis la **note du jour** : marché, portefeuille, veille, avancement de tes objectifs et "
            "pistes d'ajustement avec leur coût en frais. Un résumé s'affiche aussi sur l'Accueil.",
        ),
        "La note n'est pas écrite au moment où tu saisis un objectif : Claude passe chaque matin du mardi au samedi "
        "vers 6 h 45 et analyse la séance de la veille. Pour une analyse tout de suite, lance la tâche "
        "« Mr investor — note du jour » depuis tes tâches planifiées sur claude.ai. Claude propose, tu décides : "
        "aucun ordre n'est passé.",
    ),
)

ROUTINE = (
    (
        "Tout seul, sans rien faire",
        "Les bots mettent à jour les cours et le bulletin officiel (BOC) chaque soir de séance, la veille et les "
        "indicateurs trois fois par jour, la liste des rapports des sociétés le dimanche ; Claude écrit la note du jour "
        "du mardi au samedi vers 6 h 45.",
    ),
    (
        "Chaque matin",
        "Accueil : coup d'œil au portefeuille, aux plus fortes variations et au résumé de la note du jour ; "
        "la note complète est dans **Objectifs et note du jour**.",
    ),
    (
        "Chaque lundi",
        "**Objectifs et note du jour** › fixe un ou deux objectifs pour la semaine ; coche ceux de la semaine passée.",
    ),
    (
        "À chaque opération",
        "Accueil › **Nouvelle opération** (achat, vente, dépôt, dividende) ; Mon portefeuille › **Saisir une opération** "
        "pour les autres cas ou pour recopier les frais exacts de l'avis d'opéré.",
    ),
    (
        "Chaque saison de dividendes (avril-septembre)",
        "Mon portefeuille › **Dividendes à recevoir** ; Réglages › calendrier des dividendes.",
    ),
    (
        "Chaque année",
        "Mon portefeuille idéal avec tes nouveaux montants ; Simuler mon plan pour vérifier que l'objectif "
        "reste atteignable ; rééquilibrage si une ligne s'est trop écartée de sa cible.",
    ),
)

FAQ = (
    (
        "Les cours sont-ils en temps réel ?",
        "Ils viennent de Sika Finance (ou de brvm.org en secours) tels que publiés pendant la séance, avec leur délai "
        "éventuel. C'est suffisant pour un placement à 10 ans, pas pour du trading.",
    ),
    (
        "Le logiciel passe-t-il des ordres ?",
        "Non. Il calcule les ordres ; tu les transmets toi-même à ta SGI, puis tu saisis l'avis d'opéré reçu.",
    ),
    (
        "Où sont mes données ?",
        "Dans la base indiquée dans Réglages : ta base Supabase privée pour la version en ligne, le fichier "
        "data/brvm.db pour la version installée sur ton ordinateur.",
    ),
    (
        "Pourquoi mon résultat diffère-t-il d'un simulateur de banque ?",
        "Le logiciel déduit tous les frais (courtage minimum, BRVM, DC/BR, AMF, TVA, droits de garde) et l'impôt sur "
        "les dividendes, et il réduit volontairement les rendements passés exceptionnels.",
    ),
    (
        "Quand Claude analyse-t-il mes objectifs ?",
        "Au passage suivant de la tâche planifiée : chaque matin du mardi au samedi vers 6 h 45 (heure d'Abidjan), sur "
        "la séance de la veille. Un objectif saisi à 9 h est donc pris en compte le lendemain matin. Pour une analyse "
        "immédiate, lance la tâche « Mr investor — note du jour » depuis tes tâches planifiées sur claude.ai.",
    ),
    (
        "Que lit Claude pour écrire la note du jour ?",
        "Tes objectifs de la semaine, ton portefeuille (opérations, cours, poids des lignes), le bulletin officiel de la "
        "cote (PER et rendement de tes titres comparés au marché), l'agenda des sociétés, les dividendes annoncés, les "
        "rapports publiés, les articles de veille des trois derniers jours avec leurs scores, et l'actualité récente qu'il "
        "cherche lui-même sur le web (BRVM, tes sociétés, BCEAO, matières premières). Il signale quand les cours ne sont "
        "pas à jour. La note est aussi envoyée par e-mail au propriétaire du compte. Il ne passe aucun ordre et n'écrit "
        "que la note.",
    ),
    (
        "Comment discuter avec l'analyste et vérifier ses conseils ?",
        "Dans claude.ai, ouvre le projet « Investissement » et demande par exemple : « Analyse mon portefeuille avec le "
        "dernier bulletin et propose un plan d'ordres ». Claude lit ta base, cite ses sources et compte les frais. Chaque "
        "ordre proposé, là ou dans la note du jour, s'inscrit dans le Journal de l'analyste : tu y indiques si tu l'as "
        "passé, et le journal calcule à l'échéance ce qu'il a vraiment rapporté, frais et dividendes compris.",
    ),
    (
        "Faut-il une clé API Claude ?",
        "Pas pour la note du jour : elle passe par ton compte Claude et le connecteur de ta base. La clé API reste utile "
        "pour l'analyse fine des articles dans la page Veille et pour lire les rapports scannés avec plus de fiabilité.",
    ),
    ("Une page affiche « Aucun cours en base »", "Les données ne sont pas encore chargées : commence par l'étape 1 (Réglages)."),
)


def render_step(number: int, step: Step) -> None:
    """Affiche une étape : objectif, gestes numérotés, conseil et lien vers la page."""
    if number < 1:
        raise ValueError(f"numéro d'étape invalide : {number}")
    st.markdown(f"**Objectif.** {step.goal}")
    st.markdown("\n".join(f"{i}. {h}" for i, h in enumerate(step.how, 1)))
    st.info(step.tip, icon=":material/lightbulb:")
    st.page_link(step.page, label=f"Ouvrir : {step.title}", icon=step.icon)


ui.setup(
    "Tutoriel",
    f"Bien démarrer avec {ui.APP_NAME}",
    "Sept étapes pour passer d'une application vide à un portefeuille suivi au franc près, puis la routine pour "
    "le garder à jour. Chaque étape a un lien direct vers la page concernée.",
)

has_prices = not db.df("SELECT 1 FROM prices LIMIT 1").empty
if not has_prices:
    st.warning("Aucun cours en base pour l'instant : commence par l'étape 1.", icon=":material/flag:")

tab_video, tab_start, tab_steps, tab_routine, tab_faq, tab_words = st.tabs(
    ["Vidéo", "En bref", "Pas à pas", "Routine", "Questions fréquentes", "Glossaire"]
)

with tab_video:
    ui.section("En vidéo", "Mr investor en une minute et demie")
    if not VIDEO.exists():
        st.warning("La vidéo du tutoriel est introuvable dans le dossier assets.")
    else:
        st.video(str(VIDEO))
        st.caption(
            "Treize étapes, de la création du compte au suivi du portefeuille. Les chiffres affichés sont des données "
            "de démonstration. Le détail écrit de chaque étape est dans l'onglet « Pas à pas »."
        )

with tab_start:
    ui.section("Le principe", "Cinq questions, cinq pages")
    st.markdown(
        "- **Quel portefeuille pour mon niveau de risque ?** → Mon portefeuille idéal\n"
        "- **Où peut-il m'amener ?** → Simuler mon plan\n"
        "- **Où en est mon vrai portefeuille, frais compris ?** → Mon portefeuille\n"
        "- **Qu'est-ce qui peut faire bouger mes actions ?** → Veille et Documents officiels\n"
        "- **Que faire cette semaine pour avancer ?** → Objectifs et note du jour"
    )
    ui.section("Les étapes", "Dans l'ordre")
    st.markdown("\n".join(f"{i}. {s.title}" for i, s in enumerate(STEPS, 1)))
    st.caption("Ouvre l'onglet « Pas à pas » pour le détail de chaque étape.")

with tab_steps:
    for i, step in enumerate(STEPS, 1):
        with st.expander(f"Étape {i} · {step.title}", expanded=(i == 1 and not has_prices), icon=step.icon):
            render_step(i, step)

with tab_routine:
    ui.section("Routine", "Garder le portefeuille à jour")
    for when, what in ROUTINE:
        st.markdown(f"**{when}** : {what}")
    st.caption(
        "La version en ligne se met à jour seule (bots planifiés sur GitHub). Sur ton Mac, « Lancer les bots.command » "
        "fait la même collecte pour la version installée."
    )

with tab_faq:
    for question, answer in FAQ:
        with st.expander(question):
            st.markdown(answer)

with tab_words:
    ui.section("Glossaire", "Les mots de la bourse, en clair")
    query = st.text_input("Chercher un mot", placeholder="PER, dividende, SGI…", label_visibility="collapsed")
    found = glossary.search(query)
    if not found:
        st.info("Aucun mot trouvé. Essaie un autre terme.")
    for word in sorted(found, key=str.lower):
        st.markdown(f"**{word}** — {found[word]}")
