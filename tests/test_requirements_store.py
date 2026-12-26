import tempfile
import unittest
from pathlib import Path

from src.requirements_store import RequirementConflict, RequirementsStore
from src.server import ProjectStore


PROJECT = {
    "name": "Projet temporaire",
    "mission": "Vérifier le registre d’exigences sur une base jetable.",
    "base_distribution": "arch",
    "cpu_targets": ["intel_amd"],
    "boot_modes": ["uefi"],
    "requirements": [
        {
            "title": "Démarrage",
            "priority": "mandatory",
            "acceptance": "La session graphique démarre.",
        }
    ],
}


def requirement(title="Session graphique", **changes):
    payload = {
        "title": title,
        "category": "Démarrage",
        "description": "La session de travail doit être utilisable.",
        "priority": "mandatory",
        "acceptance_criteria": [
            "Le système affiche une session interactive.",
            "Le clavier répond dans la session.",
        ],
    }
    payload.update(changes)
    return payload


class RequirementsStoreTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.database_path = Path(temporary_directory.name) / "state.sqlite3"
        self.project_store = ProjectStore(self.database_path)
        self.project = self.project_store.create_project(PROJECT)
        self.other_project = self.project_store.create_project(
            {**PROJECT, "name": "Autre projet"}
        )
        self.store = RequirementsStore(self.database_path)

    def test_creates_identified_requirements_for_existing_projects(self):
        first = self.store.create_requirement(self.project["id"], requirement())
        second = self.store.create_requirement(
            self.project["id"], requirement("Mode BIOS", priority="wanted", acceptance_criteria=[])
        )
        same_title_in_other_project = self.store.create_requirement(
            self.other_project["id"], requirement()
        )

        self.assertNotEqual(first["id"], second["id"])
        self.assertNotEqual(first["id"], same_title_in_other_project["id"])
        self.assertEqual(first["project_id"], self.project["id"])
        self.assertEqual(first["acceptance_criteria"], requirement()["acceptance_criteria"])
        self.assertEqual(len(self.store.list_requirements(self.project["id"])), 2)
        self.assertEqual(self.project_store.get_project(self.project["id"]), self.project)

    def test_search_filters_by_text_and_priority_with_project_isolation(self):
        mandatory = self.store.create_requirement(
            self.project["id"],
            requirement("Session graphique", description="Le clavier reste réactif."),
        )
        optional = self.store.create_requirement(
            self.project["id"],
            requirement(
                "Thème facultatif",
                priority="optional",
                acceptance_criteria=["La palette est personnalisable."],
            ),
        )
        external = self.store.create_requirement(
            self.other_project["id"],
            requirement("Session graphique", description="Le clavier reste réactif."),
        )

        self.assertEqual(
            [item["id"] for item in self.store.search_requirements(
                self.project["id"], text="RÉACTIF"
            )],
            [mandatory["id"]],
        )
        self.assertEqual(
            [item["id"] for item in self.store.search_requirements(
                self.project["id"], text="personnalisable", priority="optional"
            )],
            [optional["id"]],
        )
        self.assertEqual(
            [item["id"] for item in self.store.search_requirements(
                self.project["id"], text="clavier", priority="optional"
            )],
            [],
        )
        self.assertEqual(
            [item["id"] for item in self.store.search_requirements(self.project["id"])],
            [mandatory["id"], optional["id"]],
        )
        self.assertEqual(
            [item["id"] for item in self.store.search_requirements(
                self.project["id"], text="   "
            )],
            [mandatory["id"], optional["id"]],
        )
        self.assertEqual(
            self.store.search_requirements(self.project["id"], text="absent"), []
        )
        self.assertNotIn(
            external["id"],
            [item["id"] for item in self.store.search_requirements(self.project["id"])],
        )

    def test_search_rejects_invalid_text_and_priority(self):
        with self.assertRaisesRegex(ValueError, "texte"):
            self.store.search_requirements(self.project["id"], text=12)
        with self.assertRaisesRegex(ValueError, "priorité"):
            self.store.search_requirements(self.project["id"], priority="later")

    def test_rejects_missing_projects_and_mandatory_requirements_without_criteria(self):
        with self.assertRaises(LookupError):
            self.store.create_requirement("missing-project", requirement())
        with self.assertRaisesRegex(ValueError, "critère"):
            self.store.create_requirement(
                self.project["id"], requirement(acceptance_criteria=[])
            )

    def test_rejects_duplicate_titles_after_unicode_and_whitespace_normalization(self):
        self.store.create_requirement(self.project["id"], requirement("  Écran   d’accueil "))

        with self.assertRaisesRegex(ValueError, "doublon"):
            self.store.create_requirement(self.project["id"], requirement("ÉCRAN d’accueil"))

        allowed = self.store.create_requirement(
            self.other_project["id"], requirement("ÉCRAN d’accueil")
        )
        self.assertEqual(allowed["title"], "ÉCRAN d’accueil")

    def test_update_cannot_turn_an_existing_requirement_into_a_duplicate(self):
        existing = self.store.create_requirement(self.project["id"], requirement("Écran d’accueil"))
        candidate = self.store.create_requirement(self.project["id"], requirement("Mode de démarrage"))

        with self.assertRaisesRegex(ValueError, "doublon"):
            self.store.update_requirement(
                self.project["id"], candidate["id"], requirement(" ÉCRAN   d’accueil "),
                expected_revision=candidate["revision"],
            )

        self.assertEqual(self.store.get_requirement(self.project["id"], candidate["id"]), candidate)
        self.assertEqual(len(self.store.list_history(self.project["id"], candidate["id"])), 1)
        self.assertNotEqual(existing["id"], candidate["id"])

    def test_updates_append_immutable_revisions_and_reject_stale_writes(self):
        created = self.store.create_requirement(self.project["id"], requirement())
        updated = self.store.update_requirement(
            self.project["id"],
            created["id"],
            requirement(
                priority="wanted",
                description="Une seule session suffit pour la recette.",
                acceptance_criteria=["Le bureau arrive sur une session interactive."],
            ),
            expected_revision=created["revision"],
            change_note="Réduction du périmètre de recette",
        )

        history = self.store.list_history(self.project["id"], created["id"])
        self.assertEqual(updated["revision"], 2)
        self.assertEqual([entry["action"] for entry in history], ["created", "updated"])
        self.assertEqual(history[0]["snapshot"]["priority"], "mandatory")
        self.assertEqual(history[1]["snapshot"]["priority"], "wanted")
        self.assertEqual(history[1]["change_note"], "Réduction du périmètre de recette")

        with self.assertRaises(RequirementConflict):
            self.store.update_requirement(
                self.project["id"], created["id"], requirement("Écran renommé"),
                expected_revision=1,
            )
        self.assertEqual(self.store.get_requirement(self.project["id"], created["id"]), updated)
        self.assertEqual(len(self.store.list_history(self.project["id"], created["id"])), 2)

    def test_requirements_and_history_survive_reopening_the_store(self):
        created = self.store.create_requirement(self.project["id"], requirement())
        updated = self.store.update_requirement(
            self.project["id"], created["id"],
            requirement(priority="wanted", acceptance_criteria=[]),
            expected_revision=created["revision"],
        )

        reopened = RequirementsStore(self.database_path)

        self.assertEqual(reopened.get_requirement(self.project["id"], created["id"]), updated)
        self.assertEqual(
            [entry["revision"] for entry in reopened.list_history(self.project["id"], created["id"])],
            [1, 2],
        )

    def test_validates_content_without_replacing_the_previous_revision(self):
        created = self.store.create_requirement(self.project["id"], requirement())
        invalid_payloads = [
            requirement(title="  "),
            requirement(category=" "),
            requirement(priority="later"),
            requirement(acceptance_criteria=["", "Critère valable"]),
            requirement(acceptance_criteria=["même critère", " MÊME CRITÈRE "]),
        ]
        for invalid in invalid_payloads:
            with self.subTest(payload=invalid), self.assertRaises(ValueError):
                self.store.update_requirement(
                    self.project["id"], created["id"], invalid, expected_revision=1
                )
        self.assertEqual(self.store.get_requirement(self.project["id"], created["id"]), created)
        self.assertEqual(len(self.store.list_history(self.project["id"], created["id"])), 1)

    def test_delete_is_soft_and_keeps_a_revision_and_history(self):
        created = self.store.create_requirement(self.project["id"], requirement())
        deleted = self.store.delete_requirement(
            self.project["id"], created["id"], expected_revision=1, change_note="Retirée"
        )

        self.assertIsNone(self.store.get_requirement(self.project["id"], created["id"]))
        self.assertEqual(self.store.get_requirement(
            self.project["id"], created["id"], include_deleted=True
        ), deleted)
        self.assertEqual(self.store.list_requirements(self.project["id"]), [])
        self.assertEqual([entry["action"] for entry in self.store.list_history(
            self.project["id"], created["id"]
        )], ["created", "deleted"])
        replacement = self.store.create_requirement(self.project["id"], requirement())
        self.assertNotEqual(replacement["id"], created["id"])

    def test_dependency_relations_are_unique_and_cycles_are_rejected(self):
        first = self.store.create_requirement(self.project["id"], requirement("Préparer le disque"))
        second = self.store.create_requirement(self.project["id"], requirement("Installer le système"))
        third = self.store.create_requirement(self.project["id"], requirement("Démarrer le bureau"))

        relation = self.store.add_relation(
            self.project["id"], second["id"], first["id"], "depends_on"
        )
        self.assertEqual(relation["source_requirement_id"], second["id"])
        self.assertEqual(relation["target_requirement_id"], first["id"])
        self.store.add_relation(self.project["id"], third["id"], second["id"], "depends_on")

        with self.assertRaisesRegex(ValueError, "doublon"):
            self.store.add_relation(self.project["id"], second["id"], first["id"], "depends_on")
        with self.assertRaisesRegex(ValueError, "cycle"):
            self.store.add_relation(self.project["id"], first["id"], third["id"], "depends_on")
        with self.assertRaisesRegex(ValueError, "elle-même"):
            self.store.add_relation(self.project["id"], first["id"], first["id"], "depends_on")

        self.assertEqual(len(self.store.list_relations(self.project["id"])), 2)

    def test_incompatibility_is_symmetric_and_cross_project_links_are_rejected(self):
        first = self.store.create_requirement(self.project["id"], requirement("Wayland"))
        second = self.store.create_requirement(self.project["id"], requirement("X11"))
        external = self.store.create_requirement(self.other_project["id"], requirement("Autre"))
        source_id, target_id = sorted((first["id"], second["id"]), reverse=True)

        relation = self.store.add_relation(
            self.project["id"], source_id, target_id, "incompatible_with"
        )
        with self.assertRaisesRegex(ValueError, "doublon"):
            self.store.add_relation(
                self.project["id"], target_id, source_id, "incompatible_with"
            )
        with self.assertRaisesRegex(LookupError, "projet"):
            self.store.add_relation(
                self.project["id"], first["id"], external["id"], "depends_on"
            )

        self.assertEqual(relation["relation_type"], "incompatible_with")
        self.assertEqual(len(self.store.list_relations(self.project["id"])), 1)
        self.assertEqual(self.store.get_requirement(self.project["id"], source_id)["revision"], 2)
        self.assertEqual(self.store.get_requirement(self.project["id"], target_id)["revision"], 2)
        target_history = self.store.list_history(self.project["id"], target_id)
        self.assertEqual(target_history[-1]["action"], "relation_added")
        self.assertEqual(len(target_history[-1]["snapshot"]["relations"]), 1)

    def test_relation_changes_advance_revisions_and_are_in_history(self):
        first = self.store.create_requirement(self.project["id"], requirement("A"))
        second = self.store.create_requirement(self.project["id"], requirement("B"))

        self.store.add_relation(self.project["id"], first["id"], second["id"], "depends_on")

        updated_first = self.store.get_requirement(self.project["id"], first["id"])
        history = self.store.list_history(self.project["id"], first["id"])
        self.assertEqual(updated_first["revision"], 2)
        self.assertEqual(history[-1]["action"], "relation_added")
        self.assertEqual(history[-1]["snapshot"]["relations"][0]["target_requirement_id"], second["id"])

    def test_dependency_relation_is_versioned_on_both_requirement_snapshots(self):
        source = self.store.create_requirement(self.project["id"], requirement("Source"))
        target = self.store.create_requirement(self.project["id"], requirement("Cible"))

        self.store.add_relation(
            self.project["id"], source["id"], target["id"], "depends_on"
        )

        for requirement_id in (source["id"], target["id"]):
            with self.subTest(requirement_id=requirement_id):
                current = self.store.get_requirement(self.project["id"], requirement_id)
                history = self.store.list_history(self.project["id"], requirement_id)
                self.assertEqual(current["revision"], 2)
                self.assertEqual(len(current["relations"]), 1)
                self.assertEqual(
                    [entry["action"] for entry in history],
                    ["created", "relation_added"],
                )
                self.assertEqual(history[-1]["revision"], 2)
                self.assertEqual(len(history[-1]["snapshot"]["relations"]), 1)
                self.assertEqual(
                    history[-1]["snapshot"]["relations"][0]["source_requirement_id"],
                    source["id"],
                )
                self.assertEqual(
                    history[-1]["snapshot"]["relations"][0]["target_requirement_id"],
                    target["id"],
                )

    def test_deleted_requirements_cannot_receive_new_relations(self):
        first = self.store.create_requirement(self.project["id"], requirement("Actif"))
        second = self.store.create_requirement(self.project["id"], requirement("Retiré"))
        self.store.delete_requirement(self.project["id"], second["id"], expected_revision=1)

        with self.assertRaises(LookupError):
            self.store.add_relation(self.project["id"], first["id"], second["id"], "depends_on")

    def test_validation_locks_content_and_records_the_validated_revision(self):
        created = self.store.create_requirement(self.project["id"], requirement())
        peer = self.store.create_requirement(self.project["id"], requirement("Dépendance"))

        validated = self.store.validate_requirement(
            self.project["id"], created["id"], expected_revision=1,
            change_note="Critères vérifiés par le pilote",
        )

        self.assertEqual(validated["revision"], 2)
        self.assertEqual(validated["validation_status"], "validated")
        self.assertEqual(validated["validated_revision"], 2)
        self.assertIsNotNone(validated["validated_at"])
        history = self.store.list_history(self.project["id"], created["id"])
        self.assertEqual([entry["action"] for entry in history], ["created", "validated"])
        self.assertEqual(history[0]["snapshot"]["validation_status"], "draft")
        self.assertEqual(history[1]["snapshot"], validated)

        with self.assertRaisesRegex(ValueError, "verrouillée"):
            self.store.update_requirement(
                self.project["id"], created["id"], requirement("Nouvelle version"),
                expected_revision=validated["revision"],
            )
        with self.assertRaisesRegex(ValueError, "verrouillée"):
            self.store.delete_requirement(
                self.project["id"], created["id"], expected_revision=validated["revision"]
            )
        with self.assertRaisesRegex(ValueError, "verrouillée"):
            self.store.add_relation(
                self.project["id"], peer["id"], created["id"], "depends_on"
            )

        self.assertEqual(self.store.get_requirement(self.project["id"], created["id"]), validated)
        self.assertEqual(len(self.store.list_history(self.project["id"], created["id"])), 2)

    def test_reopening_a_validated_requirement_is_explicit_and_versioned(self):
        created = self.store.create_requirement(self.project["id"], requirement())
        validated = self.store.validate_requirement(
            self.project["id"], created["id"], expected_revision=1
        )

        reopened = self.store.reopen_requirement(
            self.project["id"], created["id"], expected_revision=validated["revision"],
            change_note="Réouverture après revue",
        )
        updated = self.store.update_requirement(
            self.project["id"], created["id"], requirement("Critère révisé"),
            expected_revision=reopened["revision"],
        )

        self.assertEqual(reopened["revision"], 3)
        self.assertEqual(reopened["validation_status"], "draft")
        self.assertEqual(reopened["validated_revision"], validated["revision"])
        self.assertEqual(updated["revision"], 4)
        self.assertEqual(updated["title"], "Critère révisé")
        self.assertEqual(updated["validation_status"], "draft")
        self.assertEqual(updated["validated_revision"], validated["revision"])
        history = self.store.list_history(self.project["id"], created["id"])
        self.assertEqual(
            [entry["action"] for entry in history],
            ["created", "validated", "reopened", "updated"],
        )
        self.assertEqual(history[1]["snapshot"]["title"], created["title"])
        self.assertEqual(history[1]["snapshot"]["validation_status"], "validated")
        self.assertEqual(history[2]["change_note"], "Réouverture après revue")

        with self.assertRaises(RequirementConflict):
            self.store.reopen_requirement(
                self.project["id"], created["id"], expected_revision=validated["revision"]
            )

    def test_update_previews_and_records_dependent_and_incompatibility_impact(self):
        changed = self.store.create_requirement(self.project["id"], requirement("Base"))
        direct = self.store.create_requirement(self.project["id"], requirement("Direct"))
        transitive = self.store.create_requirement(
            self.project["id"], requirement("Transitive")
        )
        incompatible = self.store.create_requirement(
            self.project["id"], requirement("Alternative")
        )
        self.store.add_relation(
            self.project["id"], direct["id"], changed["id"], "depends_on"
        )
        self.store.add_relation(
            self.project["id"], transitive["id"], direct["id"], "depends_on"
        )
        self.store.add_relation(
            self.project["id"], changed["id"], incompatible["id"], "incompatible_with"
        )
        current = self.store.get_requirement(self.project["id"], changed["id"])
        proposed = requirement(
            "Base", description="Le comportement de référence vient d’être précisé."
        )

        impact = self.store.analyze_impact(
            self.project["id"], changed["id"], proposed,
            expected_revision=current["revision"],
        )

        self.assertEqual(self.store.get_requirement(self.project["id"], changed["id"]), current)
        self.assertEqual(impact["changed_fields"], ["description"])
        self.assertEqual(impact["revision_before"], current["revision"])
        self.assertEqual(
            [entry["id"] for entry in impact["direct_dependents"]], [direct["id"]]
        )
        self.assertEqual(
            [entry["id"] for entry in impact["transitive_dependents"]],
            [transitive["id"]],
        )
        self.assertEqual(
            [entry["id"] for entry in impact["incompatible_requirements"]],
            [incompatible["id"]],
        )

        self.store.update_requirement(
            self.project["id"], changed["id"], proposed,
            expected_revision=current["revision"],
        )
        history = self.store.list_history(self.project["id"], changed["id"])
        self.assertEqual(history[-1]["action"], "updated")
        self.assertEqual(history[-1]["impact"], impact)


if __name__ == "__main__":
    unittest.main()
