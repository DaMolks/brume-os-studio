# Brume OS Studio — plan d’implantation V0

Base : `eb3f21c`, PR #3. Début du développement autorisé le 26 décembre 2026 à 15:20:28 Europe/Paris. J0 = socle existant, non une validation de la V0. Périmètre : sections 1 à 23 de l’inventaire. Les éléments bleus de la section 24 restent hors V0. Chaque élément a un identifiant stable. Le statut évolue dans les tickets GitHub, pas dans cette photographie initiale.

## Ordre et preuves

1. Commencer par reproduire la perte de texte à la fermeture puis sécuriser la saisie et la reprise avant toute extension. Préserver les données existantes par migrations testées sur copie.
2. Livrer par parcours utilisable, tests en échec avant correction, puis régression, build Release, contrôle des cas limites. Les spécialistes et le relecteur sont des sessions GPT-6 Luna distinctes en max. Le pilote examine les résultats et tranche. Après deux corrections infructueuses, documenter le blocage et passer à une partie indépendante. Aucun changement de modèle silencieux.
3. Recette sur données temporaires. Exclusivement bureau Win32 privé contrôlé avant lancement, jamais de bascule ni de fenêtre sur le bureau personnel. Toute interface doit être observée, corrigée et recapturée. Les captures applicatives ne prouvent pas le rendu du compositeur Windows.
4. Par identifiant : consigner réalisation, tests et résultats, preuves, révision, limites et relecture. Ne cocher qu’après vérification et envoi du commit. Pour chaque jalon, vérifier le SHA sur GitHub, rattacher la PR, reprendre les critères un à un et clôturer seulement si tous sont prouvés. Ne jamais forcer un push, publier des secrets, données locales, ISO, ou fusionner une candidate OS sans accord.
5. Si un accès, un équipement, une dépense ou une décision utilisateur manque, isoler le blocage sans simuler une réussite. Tester la publication à blanc. Conserver les autorisations du produit : cadrage ≠ exécution ≠ publication.

## Suivi GitHub

- [J1 — Sauvegarde, reprise et projets](https://github.com/DaMolks/brume-os-studio/issues/4) — Fermeture par croix et Alt+F4, conflit puis redémarrage : aucune saisie perdue, restauration testée sur copie.
- [J2 — Dialogue de cadrage](https://github.com/DaMolks/brume-os-studio/issues/5) — Un projet est cadré sans formulaire, une question à la fois, sans décision implicite.
- [J3 — Exigences, mémoire et versions](https://github.com/DaMolks/brume-os-studio/issues/6) — Modifier une exigence sans écraser une révision validée ; retracer son impact.
- [J4 — Fournisseurs, profils et secours](https://github.com/DaMolks/brume-os-studio/issues/7) — Simuler un quota en test isolé puis prouver la sélection du modèle réel, sans fuite de secrets.
- [J5 — Pilotage et suivi des tâches](https://github.com/DaMolks/brume-os-studio/issues/8) — Reprendre après redémarrage un plan avec dépendances, blocages et tâches parallèles.
- [J6 — Spécialistes, isolation et permissions](https://github.com/DaMolks/brume-os-studio/issues/9) — Démontrer le refus hors mandat et la reprise sans double exécution dans deux espaces distincts.
- [J7 — Relecture et corrections bornées](https://github.com/DaMolks/brume-os-studio/issues/10) — Provoquer un défaut, vérifier refus, correction, nouvelle preuve et arrêt à la limite.
- [J8 — Git et GitHub par projet](https://github.com/DaMolks/brume-os-studio/issues/11) — Vérifier sur dépôt de test autorisé le lien tâche–commit–PR et le retour arrière.
- [J9 — Environnement Linux et VM agent](https://github.com/DaMolks/brume-os-studio/issues/12) — Recréer un environnement isolé et restaurer son instantané sans toucher au bureau actif.
- [J10 — Construction Arch et ISO](https://github.com/DaMolks/brume-os-studio/issues/13) — Reconstruire une ISO identifiée et vérifier en VM installation, redémarrage et persistance UEFI et BIOS.
- [J11 — Recette automatisée et preuves](https://github.com/DaMolks/brume-os-studio/issues/14) — Rejouer au clavier et à la souris, conserver captures et résultats datés, détecter une régression.
- [J12 — Catalogue de composants](https://github.com/DaMolks/brume-os-studio/issues/15) — Comparer des composants sourcés et refuser une dépendance incompatible.
- [J13 — Design et itération visuelle](https://github.com/DaMolks/brume-os-studio/issues/16) — Relier une annotation à une reconstruction testée, comparer les captures et restaurer la version antérieure.
- [J14 — VM utilisateur et acceptation](https://github.com/DaMolks/brume-os-studio/issues/17) — Charger dans une VM distincte, refuser une candidate puis proposer la correction ; accord humain non simulé.
- [J15 — Livraison contrôlée](https://github.com/DaMolks/brume-os-studio/issues/18) — Prouver le blocage sans preuve ou accord, tester le parcours de publication à blanc. Aucune release réelle sans accord.
- [J16 — Interface, bureau 3D et distribution Windows](https://github.com/DaMolks/brume-os-studio/issues/19) — Vérifier installation propre, mise à niveau, désinstallation, accessibilité et rendu multi-DPI.

## Inventaire de référence

## J1 — Sauvegarde, reprise et projets

Prérequis : J0.

**Recette obligatoire** : Fermeture par croix et Alt+F4, conflit puis redémarrage : aucune saisie perdue, restauration testée sur copie.


### 1.2. Accueil
- [ ] J1.001 Reprise immédiate du dernier projet utilisé.
- [ ] J1.002 Affichage de la dernière modification réelle.
- [ ] J1.003 Recherche de projets.
- [ ] J1.004 Tri et filtrage.
- [ ] J1.005 Renommage.
- [ ] J1.006 Duplication.
- [ ] J1.007 Archivage et désarchivage.
- [ ] J1.008 Suppression avec confirmation.
- [ ] J1.009 Importation et exportation d’un projet.
- [ ] J1.010 Affichage de l’avancement réel.
- [ ] J1.011 Indication des projets nécessitant une intervention.

### 1.3. Écran Projet
- [ ] J1.012 [Partiel] Présentation du projet actif.
- [ ] J1.013 Modification directe du nom et de la mission.
- [ ] J1.014 Affichage de la phase de développement.
- [ ] J1.015 Résumé des changements depuis la dernière visite.
- [ ] J1.016 Affichage de la prochaine action pertinente.
- [ ] J1.017 Consultation des décisions importantes.
- [ ] J1.018 Accès aux exigences.
- [ ] J1.019 Accès aux versions.
- [ ] J1.020 Accès aux références graphiques.
- [ ] J1.021 Accès aux tâches et blocages.
- [ ] J1.022 Accès aux conversations.
- [ ] J1.023 Accès aux résultats de tests.

### 3. Sauvegarde, persistance et reprise
- [ ] J1.024 [Partiel] Sauvegarde lors des changements de vue.
- [x] J1.025 Correction de la perte de données à la fermeture.
- [x] J1.026 Sauvegarde automatique après modification.
- [x] J1.027 Sauvegarde lors de `Alt + F4`.
- [ ] J1.028 [Partiel] Raccourci `Ctrl + S` (test du geste isolé, sans frappe UI de bout en bout).
- [x] J1.029 Indicateur discret de sauvegarde.
- [x] J1.030 Conservation d’une réponse conversationnelle non envoyée.
- [ ] J1.031 Récupération après plantage.
- [ ] J1.032 Restauration après interruption brutale.
- [ ] J1.033 Résolution graphique des conflits de modifications.
- [ ] J1.034 Reprise exacte du dernier écran.
- [ ] J1.035 Reprise de la position de rédaction.
- [ ] J1.036 Sauvegardes automatiques de sécurité.
- [ ] J1.037 Restauration d’une sauvegarde.
- [ ] J1.038 Migration de la base de données entre les versions du logiciel.
- [ ] J1.039 Exportation complète de l’état d’un projet.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J2 — Dialogue de cadrage

Prérequis : J1.

**Recette obligatoire** : Un projet est cadré sans formulaire, une question à la fois, sans décision implicite.


### 4.1. Dialogue avec l’agent
- [ ] J2.001 [Partiel] Guidage conversationnel progressif.
- [ ] J2.002 Déduction automatique des informations déjà fournies.
- [ ] J2.003 Détection des sujets manquants.
- [ ] J2.004 Détection des ambiguïtés.
- [ ] J2.005 Détection des contradictions.
- [ ] J2.006 Questions adaptées aux réponses précédentes.
- [ ] J2.007 Propositions de plusieurs solutions comparables.
- [ ] J2.008 Recommandation argumentée.
- [ ] J2.009 Possibilité de répondre librement ou de choisir une proposition.
- [ ] J2.010 Possibilité de reporter une décision.
- [ ] J2.011 Modification d’un ancien choix par conversation.
- [ ] J2.012 Reprise naturelle après plusieurs jours d’absence.
- [ ] J2.013 Interruption d’une génération en cours.
- [ ] J2.014 Régénération d’une réponse.
- [ ] J2.015 Affichage progressif des réponses.
- [ ] J2.016 Gestion des erreurs du fournisseur.
- [ ] J2.017 Ajout de documents et d’images à la conversation.

### 4.2. Structure interne du cadrage
- [ ] J2.018 Analyse de la vision et de l’intention.
- [ ] J2.019 Identification des utilisateurs et usages.
- [ ] J2.020 Définition des parcours utilisateur.
- [ ] J2.021 Définition des fonctionnalités.
- [ ] J2.022 Définition des contraintes techniques.
- [ ] J2.023 Définition des limites et exclusions.
- [ ] J2.024 Définition des critères d’acceptation.
- [ ] J2.025 Synthèse complète et éditable.
- [ ] J2.026 Détection automatique du niveau de complétude.
- [ ] J2.027 Génération d’un cahier des charges structuré.
- [ ] J2.028 Validation partielle de certaines sections.
- [ ] J2.029 Transmission du cadrage validé au chef de projet.

### 9.1. Agent de cadrage
- [ ] J2.030 [Partiel] Dialogue avec l’utilisateur.
- [ ] J2.031 Production d’un cahier des charges exploitable.
- [ ] J2.032 Structuration automatique des exigences.
- [ ] J2.033 Production d’un dossier de transmission.
- [ ] J2.034 Transmission au chef de projet.
- [ ] J2.035 Gestion des demandes de clarification ultérieures.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J3 — Exigences, mémoire et versions

Prérequis : J1, J2.

**Recette obligatoire** : Modifier une exigence sans écraser une révision validée ; retracer son impact.


### 5. Gestion des exigences
- [ ] J3.001 [Partiel] Création d’une première exigence.
- [ ] J3.002 Création d’un nombre quelconque d’exigences.
- [ ] J3.003 Modification et suppression.
- [ ] J3.004 Classement par catégorie.
- [ ] J3.005 Attribution d’un identifiant unique.
- [ ] J3.006 Priorités : obligatoire, souhaitée, facultative.
- [ ] J3.007 Critères d’acceptation multiples.
- [ ] J3.008 Dépendances entre exigences.
- [ ] J3.009 Détection des exigences incompatibles.
- [ ] J3.010 Détection des doublons.
- [ ] J3.011 Association aux décisions correspondantes.
- [ ] J3.012 Association aux tâches de développement.
- [ ] J3.013 Association aux tests.
- [ ] J3.014 Association aux preuves de fonctionnement.
- [ ] J3.015 Historique des modifications.
- [ ] J3.016 Validation et verrouillage individuel.
- [ ] J3.017 Analyse d’impact lors d’une modification.
- [ ] J3.018 Suivi de l’avancement par exigence.
- [ ] J3.019 Blocage de la livraison si une exigence obligatoire échoue.

### 6.1. Registre des décisions
- [ ] J3.020 Enregistrement des décisions validées.
- [ ] J3.021 Conservation des propositions non validées.
- [ ] J3.022 Conservation des hypothèses.
- [ ] J3.023 Conservation des questions ouvertes.
- [ ] J3.024 Justification des décisions.
- [ ] J3.025 Conservation des alternatives rejetées.
- [ ] J3.026 Identification de l’auteur.
- [ ] J3.027 Historique chronologique.
- [ ] J3.028 Recherche dans les décisions.
- [ ] J3.029 Identification des décisions affectées par un changement.
- [ ] J3.030 Réouverture d’une décision.
- [ ] J3.031 Transmission des décisions pertinentes aux agents.

### 6.2. Boîte à idées
- [ ] J3.032 Ajout rapide avec `Ctrl + I`.
- [ ] J3.033 Capture d’une idée depuis n’importe quelle vue.
- [ ] J3.034 Classement automatique ou manuel.
- [ ] J3.035 Association à une fonctionnalité.
- [ ] J3.036 Ajout de fichiers et références.
- [ ] J3.037 Transformation d’une idée en exigence.
- [ ] J3.038 Soumission d’une idée à un agent pour étude.
- [ ] J3.039 Report à une version ultérieure.
- [ ] J3.040 Archivage des idées abandonnées.

### 6.3. Mémoire technique
- [ ] J3.041 Conservation des choix d’architecture.
- [ ] J3.042 Conservation des composants utilisés.
- [ ] J3.043 Conservation des erreurs rencontrées.
- [ ] J3.044 Conservation des solutions ayant fonctionné.
- [ ] J3.045 Conservation des tentatives infructueuses.
- [ ] J3.046 Conservation des procédures de reconstruction.
- [ ] J3.047 Synthèses automatiques de reprise.
- [ ] J3.048 Gestion de la taille du contexte transmis aux modèles.
- [ ] J3.049 Sélection des informations utiles à chaque agent.

### 7. Gestion des versions et des itérations
- [ ] J3.050 Création de versions immuables.
- [ ] J3.051 Création d’une nouvelle révision depuis une version validée.
- [ ] J3.052 Historique des versions.
- [ ] J3.053 Comparaison de deux versions.
- [ ] J3.054 Identification des ajouts, suppressions et modifications.
- [ ] J3.055 Restauration d’une ancienne version.
- [ ] J3.056 Création d’une variante expérimentale.
- [ ] J3.057 Duplication d’une configuration.
- [ ] J3.058 Abandon d’une expérimentation.
- [ ] J3.059 Fusion des modifications retenues.
- [ ] J3.060 Association d’une version à son code source.
- [ ] J3.061 Association d’une version à une image ISO.
- [ ] J3.062 Association d’une version à ses tests.
- [ ] J3.063 Identification des tests à rejouer après modification.
- [ ] J3.064 Génération d’un journal des changements.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J4 — Fournisseurs, profils et secours

Prérequis : J1.

**Recette obligatoire** : Simuler un quota en test isolé puis prouver la sélection du modèle réel, sans fuite de secrets.


### 8.1. Fournisseurs
- [ ] J4.001 [Partiel] Utilisation du fournisseur actuellement configuré dans Hermes.
- [ ] J4.002 Inventaire automatique des fournisseurs disponibles.
- [ ] J4.003 Ajout d’un fournisseur depuis l’interface.
- [ ] J4.004 Connexion et déconnexion.
- [ ] J4.005 Gestion sécurisée des authentifications.
- [ ] J4.006 Détection des modèles accessibles.
- [ ] J4.007 Test de connexion.
- [ ] J4.008 Test de disponibilité d’un modèle.
- [ ] J4.009 Affichage des capacités réellement disponibles.
- [ ] J4.010 Gestion des modèles locaux lorsque compatibles.

### 8.2. Configuration des modèles
- [ ] J4.011 [Partiel] Utilisation effective du modèle de cadrage.
- [ ] J4.012 Utilisation effective du modèle de pilotage.
- [ ] J4.013 Utilisation effective du modèle du relecteur.
- [ ] J4.014 Utilisation effective des modèles spécialisés.
- [ ] J4.015 Sélection du niveau de raisonnement par agent.
- [ ] J4.016 Configuration des limites de contexte.
- [ ] J4.017 Configuration des délais de réponse.
- [ ] J4.018 Configuration des modèles de secours.
- [ ] J4.019 Configuration globale et surcharge par projet.
- [ ] J4.020 Changement de modèle sans perdre le contexte de travail.

### 8.3. Quotas et consommation
- [ ] J4.021 Détection des erreurs de quota.
- [ ] J4.022 Détection des limitations temporaires.
- [ ] J4.023 Consultation des quotas réellement exposés.
- [ ] J4.024 Seuils de consommation configurables.
- [ ] J4.025 Bascule automatique vers un modèle de secours.
- [ ] J4.026 Retour au modèle principal lorsque disponible.
- [ ] J4.027 Journalisation des changements de modèle.
- [ ] J4.028 Suivi de la consommation par projet et par agent.
- [ ] J4.029 Estimation des coûts lorsque les données nécessaires existent.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J5 — Pilotage et suivi des tâches

Prérequis : J2, J3, J4.

**Recette obligatoire** : Reprendre après redémarrage un plan avec dépendances, blocages et tâches parallèles.


### 9.2. Chef de projet — orchestrateur
- [ ] J5.001 Lecture du cadrage validé.
- [ ] J5.002 Analyse de faisabilité.
- [ ] J5.003 Proposition d’une architecture technique.
- [ ] J5.004 Génération du plan de réalisation.
- [ ] J5.005 Découpage en tâches et sous-tâches.
- [ ] J5.006 Identification des dépendances.
- [ ] J5.007 Estimation de la complexité.
- [ ] J5.008 Identification des compétences nécessaires.
- [ ] J5.009 Affectation des agents.
- [ ] J5.010 Détermination des tâches parallélisables.
- [ ] J5.011 Supervision des travaux.
- [ ] J5.012 Arbitrage des conflits.
- [ ] J5.013 Réaffectation d’une tâche en échec.
- [ ] J5.014 Intégration des productions.
- [ ] J5.015 Réévaluation du plan après modification.
- [ ] J5.016 Gestion des blocages.
- [ ] J5.017 Transmission des demandes de décision à l’utilisateur.
- [ ] J5.018 Production d’un bilan de réalisation.

### 11. Gestion et suivi des tâches
- [ ] J5.019 Plan de développement consultable.
- [ ] J5.020 Vue par phase.
- [ ] J5.021 Vue par agent.
- [ ] J5.022 Vue par exigence.
- [ ] J5.023 Visualisation des dépendances.
- [ ] J5.024 Priorisation manuelle.
- [ ] J5.025 Modification du plan.
- [ ] J5.026 Consultation des fichiers modifiés.
- [ ] J5.027 Consultation des résultats.
- [ ] J5.028 Consultation des preuves.
- [ ] J5.029 Consultation des commentaires du relecteur.
- [ ] J5.030 Consultation des tentatives précédentes.
- [ ] J5.031 Historique du temps passé.
- [ ] J5.032 Filtrage des tâches bloquées.
- [ ] J5.033 Identification des actions nécessitant ton intervention.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J6 — Spécialistes, isolation et permissions

Prérequis : J4, J5.

**Recette obligatoire** : Démontrer le refus hors mandat et la reprise sans double exécution dans deux espaces distincts.


### 9.3. Agents spécialisés
- [ ] J6.001 Architecte système : Architecture générale de l’OS
- [ ] J6.002 Spécialiste Arch Linux : Distribution de base et paquets
- [ ] J6.003 Spécialiste noyau et matériel : Noyau, pilotes et compatibilité
- [ ] J6.004 Spécialiste démarrage : UEFI, BIOS et chargeur
- [ ] J6.005 Spécialiste installation : Installateur et partitionnement
- [ ] J6.006 Spécialiste environnement de bureau : KDE, GNOME ou autre environnement
- [ ] J6.007 Designer UI/UX : Conception graphique et ergonomie
- [ ] J6.008 Développeur d’interface : Implémentation de la personnalisation
- [ ] J6.009 Spécialiste logiciels : Applications et intégrations
- [ ] J6.010 Spécialiste réseau : Réseau et connectivité
- [ ] J6.011 Spécialiste sécurité défensive : Configuration et contrôles de sécurité
- [ ] J6.012 Spécialiste performances : Ressources et optimisation
- [ ] J6.013 Spécialiste compilation : Construction et génération des images
- [ ] J6.014 Spécialiste virtualisation : Machines virtuelles et environnements
- [ ] J6.015 Testeur fonctionnel : Vérification des fonctionnalités
- [ ] J6.016 Testeur graphique : Vérification visuelle et ergonomique
- [ ] J6.017 Documentaliste : Documentation technique et utilisateur
- [ ] J6.018 Responsable Git : Intégration et historique des changements

### 10. Moteur d’orchestration autonome
- [ ] J6.019 Création effective des instances d’agents.
- [ ] J6.020 Gestion des contextes isolés.
- [ ] J6.021 Communication entre agents.
- [ ] J6.022 Transmission structurée des résultats.
- [ ] J6.023 File d’attente des tâches.
- [ ] J6.024 Exécution séquentielle et parallèle.
- [ ] J6.025 Gestion des dépendances.
- [ ] J6.026 Limitation du nombre d’agents simultanés.
- [ ] J6.027 Gestion des ressources disponibles.
- [ ] J6.028 Gestion des délais d’exécution.
- [ ] J6.029 Détection des agents bloqués.
- [ ] J6.030 Détection des boucles improductives.
- [ ] J6.031 Limitation du nombre de tentatives.
- [ ] J6.032 Escalade vers le chef de projet.
- [ ] J6.033 Changement d’agent ou de modèle en cas d’échec.
- [ ] J6.034 Poursuite des tâches indépendantes malgré un blocage.
- [ ] J6.035 Mise en pause globale ou individuelle.
- [ ] J6.036 Annulation d’une tâche.
- [ ] J6.037 Reprise après fermeture du logiciel.
- [ ] J6.038 Reprise après redémarrage du PC.
- [ ] J6.039 Vérification qu’une opération déjà effectuée n’est pas exécutée deux fois.
- [ ] J6.040 Fonctionnement intégral en arrière-plan.
- [ ] J6.041 Journal des événements et des erreurs.

### 12. Gestion des outils et des skills
- [ ] J6.042 Inventaire des outils disponibles.
- [ ] J6.043 Inventaire des skills installés.
- [ ] J6.044 Association des skills aux rôles des agents.
- [ ] J6.045 Attribution dynamique selon la tâche.
- [ ] J6.046 Recherche de nouvelles compétences.
- [ ] J6.047 Proposition d’installation à l’utilisateur.
- [ ] J6.048 Vérification de l’origine et des dépendances.
- [ ] J6.049 Gestion des versions des skills.
- [ ] J6.050 Activation et désactivation.
- [ ] J6.051 Création de compétences propres à Brume.
- [ ] J6.052 Conservation des procédures apprises.
- [ ] J6.053 Vérification des compétences avant réutilisation.
- [ ] J6.054 Gestion des outils manquants ou incompatibles.

### 13. Sécurité et autorisations
- [ ] J6.055 Définition du périmètre d’action de chaque agent.
- [ ] J6.056 Autorisations d’accès aux fichiers.
- [ ] J6.057 Autorisations réseau.
- [ ] J6.058 Autorisations GitHub.
- [ ] J6.059 Autorisations d’exécution de commandes.
- [ ] J6.060 Autorisations d’utilisation des machines virtuelles.
- [ ] J6.061 Protection des fichiers personnels de l’utilisateur.
- [ ] J6.062 Isolation des projets entre eux.
- [ ] J6.063 Gestion sécurisée des secrets.
- [ ] J6.064 Masquage des informations sensibles dans les journaux.
- [ ] J6.065 Confirmation des opérations destructrices.
- [ ] J6.066 Présentation du mandat avant le premier lancement.
- [ ] J6.067 Nouvelle demande d’autorisation en cas de changement de périmètre.
- [ ] J6.068 Révocation des autorisations.
- [ ] J6.069 Arrêt d’urgence des agents.
- [ ] J6.070 Journal des actions effectuées.
- [ ] J6.071 Protection contre les instructions malveillantes contenues dans des documents externes.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J7 — Relecture et corrections bornées

Prérequis : J6.

**Recette obligatoire** : Provoquer un défaut, vérifier refus, correction, nouvelle preuve et arrêt à la limite.


### 9.4. Relecteur indépendant
- [ ] J7.001 Réception des productions de chaque agent.
- [ ] J7.002 Lecture des exigences correspondantes.
- [ ] J7.003 Analyse du code produit.
- [ ] J7.004 Vérification fonctionnelle.
- [ ] J7.005 Vérification graphique lorsque pertinente.
- [ ] J7.006 Vérification des preuves fournies.
- [ ] J7.007 Détection des régressions.
- [ ] J7.008 Détection des éléments incomplets.
- [ ] J7.009 Refus des résultats insuffisants.
- [ ] J7.010 Suggestions précises de correction.
- [ ] J7.011 Retour des remarques à l’agent responsable.
- [ ] J7.012 Nouvelle vérification après correction.
- [ ] J7.013 Réouverture d’une tâche précédemment validée.
- [ ] J7.014 Validation globale de la cohérence du projet.
- [ ] J7.015 Transmission des désaccords au chef de projet.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J8 — Git et GitHub par projet

Prérequis : J6, J7.

**Recette obligatoire** : Vérifier sur dépôt de test autorisé le lien tâche–commit–PR et le retour arrière.


### 14. Intégration Git et GitHub
- [ ] J8.001 Connexion GitHub depuis le logiciel.
- [ ] J8.002 Création d’un dépôt par OS.
- [ ] J8.003 Importation d’un dépôt existant.
- [ ] J8.004 Initialisation de l’arborescence du projet.
- [ ] J8.005 Gestion des branches.
- [ ] J8.006 Espaces de travail isolés par agent.
- [ ] J8.007 Création des commits.
- [ ] J8.008 Création des pull requests.
- [ ] J8.009 Revue des modifications.
- [ ] J8.010 Détection et résolution des conflits.
- [ ] J8.011 Fusion contrôlée.
- [ ] J8.012 Retour à une version précédente.
- [ ] J8.013 Gestion des tags.
- [ ] J8.014 Synchronisation locale et distante.
- [ ] J8.015 Gestion des releases.
- [ ] J8.016 Publication des artefacts.
- [ ] J8.017 Conservation du lien entre une tâche et les commits associés.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J9 — Environnement Linux et VM agent

Prérequis : J6.

**Recette obligatoire** : Recréer un environnement isolé et restaurer son instantané sans toucher au bureau actif.


### 17. Environnement de construction Linux
- [ ] J9.001 Diagnostic des prérequis matériels du PC.
- [ ] J9.002 Détection des capacités de virtualisation.
- [ ] J9.003 Choix et validation de la technologie de virtualisation.
- [ ] J9.004 Préparation de l’environnement Linux de construction.
- [ ] J9.005 Installation contrôlée des outils nécessaires.
- [ ] J9.006 Gestion des dépendances.
- [ ] J9.007 Gestion des ressources CPU, RAM et disque.
- [ ] J9.008 Gestion des caches de paquets.
- [ ] J9.009 Gestion des espaces de travail.
- [ ] J9.010 Synchronisation entre Windows et Linux.
- [ ] J9.011 Reconstruction reproductible de l’environnement.
- [ ] J9.012 Nettoyage des ressources temporaires.
- [ ] J9.013 Gestion des erreurs de construction.

### 19.1. VM de travail des agents
- [ ] J9.014 Création automatique.
- [ ] J9.015 Configuration du matériel virtuel.
- [ ] J9.016 Démarrage et arrêt.
- [ ] J9.017 Montage de l’ISO.
- [ ] J9.018 Installation automatisée.
- [ ] J9.019 Contrôle du clavier et de la souris.
- [ ] J9.020 Observation de l’écran.
- [ ] J9.021 Capture d’écran.
- [ ] J9.022 Exécution de scénarios.
- [ ] J9.023 Sauvegarde d’états.
- [ ] J9.024 Restauration après échec.
- [ ] J9.025 Réinitialisation à un état propre.
- [ ] J9.026 Exécution en arrière-plan sans perturber le bureau Windows.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J10 — Construction Arch et ISO

Prérequis : J8, J9.

**Recette obligatoire** : Reconstruire une ISO identifiée et vérifier en VM installation, redémarrage et persistance UEFI et BIOS.


### 18.1. Génération du système
- [ ] J10.001 Création du profil de construction Arch.
- [ ] J10.002 Gestion des paquets.
- [ ] J10.003 Gestion des dépôts logiciels.
- [ ] J10.004 Configuration du noyau.
- [ ] J10.005 Configuration des pilotes.
- [ ] J10.006 Configuration des services système.
- [ ] J10.007 Configuration des utilisateurs.
- [ ] J10.008 Configuration des langues.
- [ ] J10.009 Configuration du clavier.
- [ ] J10.010 Configuration des fuseaux horaires.
- [ ] J10.011 Configuration du réseau.
- [ ] J10.012 Configuration du son.
- [ ] J10.013 Configuration graphique.
- [ ] J10.014 Configuration de l’environnement de bureau.
- [ ] J10.015 Intégration des logiciels.
- [ ] J10.016 Intégration de l’identité graphique.
- [ ] J10.017 Configuration des mises à jour.
- [ ] J10.018 Gestion des licences et attributions.

### 18.2. Démarrage et installation
- [ ] J10.019 Démarrage UEFI.
- [ ] J10.020 Démarrage BIOS/Legacy.
- [ ] J10.021 Configuration du chargeur d’amorçage.
- [ ] J10.022 Création d’une session Live.
- [ ] J10.023 Intégration d’un installateur.
- [ ] J10.024 Gestion du partitionnement.
- [ ] J10.025 Installation sur disque virtuel.
- [ ] J10.026 Configuration du premier démarrage.
- [ ] J10.027 Vérification de la persistance après installation.
- [ ] J10.028 Gestion des erreurs d’installation.

### 18.3. Génération de l’image
- [ ] J10.029 Construction d’une image ISO.
- [ ] J10.030 Journalisation de la compilation.
- [ ] J10.031 Gestion des erreurs et reprise.
- [ ] J10.032 Identification de la version.
- [ ] J10.033 Vérification de l’intégrité.
- [ ] J10.034 Conservation des artefacts.
- [ ] J10.035 Association de l’ISO à sa configuration source.
- [ ] J10.036 Reconstruction d’une ancienne version.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J11 — Recette automatisée et preuves

Prérequis : J10, J7.

**Recette obligatoire** : Rejouer au clavier et à la souris, conserver captures et résultats datés, détecter une régression.


### 20.1. Tests techniques
- [ ] J11.001 Vérification du démarrage.
- [ ] J11.002 Vérification de l’installation.
- [ ] J11.003 Vérification des services.
- [ ] J11.004 Vérification du réseau.
- [ ] J11.005 Vérification du son.
- [ ] J11.006 Vérification des applications.
- [ ] J11.007 Vérification des dépendances.
- [ ] J11.008 Vérification des mises à jour.
- [ ] J11.009 Vérification du redémarrage.
- [ ] J11.010 Mesure du temps de démarrage.
- [ ] J11.011 Mesure de la consommation mémoire.
- [ ] J11.012 Mesure de la consommation CPU.
- [ ] J11.013 Vérification de l’espace disque.
- [ ] J11.014 Tests de non-régression.

### 20.2. Tests graphiques
- [ ] J11.015 Navigation réelle avec souris et clavier.
- [ ] J11.016 Ouverture et fermeture des applications.
- [ ] J11.017 Vérification des fenêtres.
- [ ] J11.018 Vérification des menus.
- [ ] J11.019 Vérification du dock.
- [ ] J11.020 Vérification des animations.
- [ ] J11.021 Vérification de plusieurs résolutions.
- [ ] J11.022 Vérification de la mise à l’échelle.
- [ ] J11.023 Analyse visuelle par un modèle compatible.
- [ ] J11.024 Détection des éléments tronqués.
- [ ] J11.025 Détection des défauts d’alignement.
- [ ] J11.026 Détection des incohérences graphiques.
- [ ] J11.027 Comparaison avec les références validées.
- [ ] J11.028 Nouvelle capture après correction.

### 20.3. Conservation des preuves
- [ ] J11.029 Captures d’écran horodatées.
- [ ] J11.030 Enregistrements vidéo lorsque pertinents.
- [ ] J11.031 Journaux d’exécution.
- [ ] J11.032 Étapes de reproduction.
- [ ] J11.033 Résultats attendus et obtenus.
- [ ] J11.034 Association aux exigences.
- [ ] J11.035 Rapport de vérification indépendant.
- [ ] J11.036 Conservation des échecs et des corrections.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J12 — Catalogue de composants

Prérequis : J3.

**Recette obligatoire** : Comparer des composants sourcés et refuser une dépendance incompatible.


### Catalogue à constituer
- [ ] J12.001 Environnements de bureau.
- [ ] J12.002 Gestionnaires de fenêtres.
- [ ] J12.003 Compositeurs graphiques.
- [ ] J12.004 Docks et panneaux.
- [ ] J12.005 Thèmes.
- [ ] J12.006 Packs d’icônes.
- [ ] J12.007 Polices.
- [ ] J12.008 Gestionnaires de connexion.
- [ ] J12.009 Gestionnaires de fichiers.
- [ ] J12.010 Navigateurs.
- [ ] J12.011 Suites bureautiques.
- [ ] J12.012 Applications multimédias.
- [ ] J12.013 Applications de création.
- [ ] J12.014 Outils de développement.
- [ ] J12.015 Gestionnaires de logiciels.
- [ ] J12.016 Services système.
- [ ] J12.017 Solutions de sauvegarde et restauration.

### Fonctionnalités du catalogue
- [ ] J12.018 Recherche.
- [ ] J12.019 Comparaison.
- [ ] J12.020 Présentation des avantages et inconvénients.
- [ ] J12.021 Vérification des dépendances.
- [ ] J12.022 Identification des incompatibilités.
- [ ] J12.023 Informations de licence.
- [ ] J12.024 Sources officielles.
- [ ] J12.025 Indication des composants réellement testés.
- [ ] J12.026 Recommandations adaptées au projet.
- [ ] J12.027 Ajout contrôlé au cahier des charges.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J13 — Design et itération visuelle

Prérequis : J11, J12.

**Recette obligatoire** : Relier une annotation à une reconstruction testée, comparer les captures et restaurer la version antérieure.


### 16. Conception graphique de l’OS
- [ ] J13.001 Bibliothèque de références graphiques.
- [ ] J13.002 Importation de captures d’écran.
- [ ] J13.003 Importation de maquettes.
- [ ] J13.004 Importation de palettes.
- [ ] J13.005 Importation de polices et d’icônes.
- [ ] J13.006 Annotation des images.
- [ ] J13.007 Sélection de zones précises à modifier.
- [ ] J13.008 Extraction des principes visuels d’une référence.
- [ ] J13.009 Définition d’une direction artistique.
- [ ] J13.010 Création d’un système de design.
- [ ] J13.011 Définition des couleurs et espacements.
- [ ] J13.012 Conception du bureau.
- [ ] J13.013 Conception des fenêtres.
- [ ] J13.014 Conception du dock.
- [ ] J13.015 Conception des menus.
- [ ] J13.016 Conception des notifications.
- [ ] J13.017 Conception de l’écran de connexion.
- [ ] J13.018 Conception du démarrage.
- [ ] J13.019 Conception de l’installateur.
- [ ] J13.020 Génération de plusieurs propositions.
- [ ] J13.021 Validation des maquettes par l’utilisateur.
- [ ] J13.022 Transformation des maquettes en composants réellement fonctionnels.

### 21. Boucle d’itération visuelle
- [ ] J13.023 1. Ouverture de l’OS dans sa VM.
- [ ] J13.024 2. Sélection d’une capture d’écran.
- [ ] J13.025 3. Annotation de la zone à modifier.
- [ ] J13.026 4. Description naturelle de la modification.
- [ ] J13.027 5. Analyse de la demande par le coordinateur.
- [ ] J13.028 6. Identification des composants affectés.
- [ ] J13.029 7. Analyse des conséquences.
- [ ] J13.030 8. Proposition de correction.
- [ ] J13.031 9. Autorisation selon le mandat défini.
- [ ] J13.032 10. Modification par les agents.
- [ ] J13.033 11. Reconstruction du système.
- [ ] J13.034 12. Nouveau test graphique.
- [ ] J13.035 13. Comparaison avant/après.
- [ ] J13.036 14. Avis du relecteur indépendant.
- [ ] J13.037 15. Acceptation, nouvelle correction ou restauration.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J14 — VM utilisateur et acceptation

Prérequis : J11, J13.

**Recette obligatoire** : Charger dans une VM distincte, refuser une candidate puis proposer la correction ; accord humain non simulé.


### 19.2. VM de recette utilisateur
- [ ] J14.001 Création indépendante de la VM agent.
- [ ] J14.002 Chargement de la candidate.
- [ ] J14.003 Démarrage depuis Brume.
- [ ] J14.004 Accès interactif à l’OS.
- [ ] J14.005 Possibilité de tester librement.
- [ ] J14.006 Capture des anomalies.
- [ ] J14.007 Transmission des remarques aux agents.
- [ ] J14.008 Conservation des résultats.
- [ ] J14.009 Acceptation ou refus de la candidate.
- [ ] J14.010 Remplacement par une nouvelle version corrigée.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J15 — Livraison contrôlée

Prérequis : J14.

**Recette obligatoire** : Prouver le blocage sans preuve ou accord, tester le parcours de publication à blanc. Aucune release réelle sans accord.


### 22. Livraison et publication
- [ ] J15.001 Génération d’une version candidate.
- [ ] J15.002 Contrôle de toutes les exigences obligatoires.
- [ ] J15.003 Vérification de la présence des preuves.
- [ ] J15.004 Blocage automatique en cas d’échec obligatoire.
- [ ] J15.005 Présentation des éventuelles limites restantes.
- [ ] J15.006 Génération du rapport de recette.
- [ ] J15.007 Validation par l’utilisateur.
- [ ] J15.008 Génération de la documentation utilisateur.
- [ ] J15.009 Génération des instructions d’installation.
- [ ] J15.010 Génération des notes de version.
- [ ] J15.011 Création du tag Git.
- [ ] J15.012 Publication de la release GitHub.
- [ ] J15.013 Publication des images ISO et informations d’intégrité.
- [ ] J15.014 Archivage de la version livrée.
- [ ] J15.015 Possibilité de repartir de cette version pour la suivante.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## J16 — Interface, bureau 3D et distribution Windows

Prérequis : J1 puis en parallèle ; intégration finale après J15.

**Recette obligatoire** : Vérifier installation propre, mise à niveau, désinstallation, accessibilité et rendu multi-DPI.


### 1.1. Fenêtre et identité graphique
- [ ] J16.001 [Partiel] Vérification visuelle définitive des coins arrondis.
- [ ] J16.002 [Partiel] Adaptation aux différentes résolutions et mises à l’échelle.
- [ ] J16.003 [Partiel] Vérification sur plusieurs écrans physiques.
- [ ] J16.004 Harmonisation complète des fenêtres secondaires.
- [ ] J16.005 Remplacement des boîtes de dialogue Windows génériques.
- [ ] J16.006 Transitions entre les vues.
- [ ] J16.007 Gestion des animations réduites.
- [ ] J16.008 Navigation complète au clavier.
- [ ] J16.009 Amélioration de l’accessibilité.
- [ ] J16.010 Modes de densité d’affichage.
- [ ] J16.011 Mode concentration.
- [ ] J16.012 Palette de commandes `Ctrl + K`.
- [ ] J16.013 Système de notifications non intrusives.

### 2. Bureau virtuel et représentation des agents
- [ ] J16.014 Réalisation de la scène de bureau 3D définitive.
- [ ] J16.015 Salle de coordination.
- [ ] J16.016 Bureaux des agents spécialisés.
- [ ] J16.017 Salle des serveurs et machines virtuelles.
- [ ] J16.018 Salle de pause.
- [ ] J16.019 Représentation visuelle des agents.
- [ ] J16.020 Gestion des agents présents, occupés, en attente ou inactifs.
- [ ] J16.021 Animation des déplacements entre les espaces.
- [ ] J16.022 Synchronisation avec les états réels des agents.
- [ ] J16.023 Consultation de la mission d’un agent.
- [ ] J16.024 Consultation du modèle actuellement utilisé.
- [ ] J16.025 Consultation de son activité et de ses éventuels blocages.
- [ ] J16.026 Gestion des performances graphiques.
- [ ] J16.027 Possibilité de réduire ou masquer la scène.

### 23. Industrialisation de Brume lui-même
- [ ] J16.028 Installateur Windows.
- [ ] J16.029 Gestion des dépendances .NET et Python.
- [ ] J16.030 Diagnostic du premier lancement.
- [ ] J16.031 Assistant de configuration initiale.
- [ ] J16.032 Détection de Hermes.
- [ ] J16.033 Diagnostic des problèmes de connexion.
- [ ] J16.034 Gestion propre des processus internes.
- [ ] J16.035 Mise à jour du logiciel.
- [ ] J16.036 Migration des données.
- [ ] J16.037 Désinstallation propre.
- [ ] J16.038 Gestion des journaux d’erreur.
- [ ] J16.039 Rapport de diagnostic exportable.
- [ ] J16.040 Tests automatisés dans GitHub Actions.
- [ ] J16.041 Tests d’installation sur une machine propre.
- [ ] J16.042 Documentation utilisateur.
- [ ] J16.043 Documentation technique.
- [ ] J16.044 Nettoyage de l’ancien prototype HTML.
- [ ] J16.045 Mise à jour des documents du dépôt devenus obsolètes.

Clôture : preuves par identifiant, tests, revue indépendante, recette graphique si applicable, SHA distant et PR vérifiés. Ne pas cocher un élément partiel ou bloqué.

## Hors V0
Ces éléments ne doivent pas retarder la première version capable de produire un OS fonctionnel.

- 🔵 Création d’OS serveur.
- 🔵 Prise en charge d’autres distributions Linux.
- 🔵 Prise en charge ARM.
- 🔵 Secure Boot.
- 🔵 Validation sur un parc de machines physiques.
- 🔵 Hébergement du moteur Brume sur ton serveur personnel.
- 🔵 Pilotage distant depuis un autre ordinateur.
- 🔵 Consultation et validation depuis un téléphone.
- 🔵 Construction distribuée sur plusieurs machines.
- 🔵 Gestion multi-utilisateur.
