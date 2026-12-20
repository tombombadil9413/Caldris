"""Native M8D/creature interaction tests for the detached combined replay."""
import json
import unittest

from engine import catalogue_integration, characters, creatures, encounter, kernel, portable
import test_m8_enchantments as fixture


@unittest.skipUnless(hasattr(creatures, "zero_hp"), "requires Claude's R-M8-10 replay")
class TerminalBindings(unittest.TestCase):
    setUp = fixture.Enchantments.setUp
    make = fixture.Enchantments.make
    tx = fixture.Enchantments.tx
    arm = fixture.Enchantments.arm
    attack = fixture.Enchantments.attack
    spawn = fixture.Enchantments.spawn

    def test_terminal_targets_typed_damage_reward_and_retry(self):
        catalogue_integration.import_population(self.db, fixture.ROOT/"review/Caldris-Final-Catalogue-Additions-v0.1.zip")
        weapon = self.arm("consecrated_edge", "huntsman_s_point", quality="fine")
        structure = dict(fixture.HARM, wound="structural")
        for target, archetype, remains, damage, faces in (
            ("undead", "wraith", "destroyed", 3, [20, 1, 1, 20]),
            ("construct", "bronze_guard", "wreck", 4, [20, 4, 4, 20]),
        ):
            with self.subTest(target=target):
                self.spawn(target, archetype, "Synthetic terminal target")
                actor = characters.load(self.db, target)
                actor["resources"]["hp"] = 2
                encounter.save(self.db, target, actor)
                self.assertFalse(self.attack(weapon, [1], target=target, harm=structure)["hit"])
                result = self.attack(weapon, faces, target=target, harm=structure)
                self.assertEqual(result["damage"], damage)
                end = characters.load(self.db, target)
                self.assertEqual((end["life"], end["creature"]["remains"], end["resources"]["hp"]),
                                 ("dead", remains, 0))
                self.assertFalse(self.db.execute("SELECT 1 FROM survival WHERE actor=?", (target,)).fetchone())
                revision = kernel.state(self.db)["revision"]
                request, receipt = self.db.execute(
                    "SELECT request,result FROM transaction_log WHERE revision=?", (revision,)).fetchone()
                self.assertEqual(kernel.transact(self.db, json.loads(request)), json.loads(receipt))
                self.assertEqual(kernel.state(self.db)["revision"], revision)
                with self.assertRaisesRegex(ValueError, "irreversible"):
                    self.attack(weapon, [], target=target, harm=structure)
                self.assertEqual(kernel.state(self.db)["revision"], revision)

                row = dict(op="creature_reward", actor="pc", creature=target, amount=1, resolution="defeated",
                           challenge="Synthetic terminal control", basis="Synthetic encounter")
                req = dict(id=f"award-{target}", expected_revision=revision, actions=[row])
                awarded = kernel.transact(self.db, req, dm=True)
                self.assertEqual(kernel.transact(self.db, req, dm=True), awarded)
                with self.assertRaisesRegex(ValueError, "already"):
                    kernel.transact(self.db, dict(req, id=f"other-{target}", expected_revision=revision+1), dm=True)
                self.assertEqual(characters.load(self.db, target)["creature"]["rewarded"], 1)

        saved = self.root/"terminal.zip"
        receipt = portable.export(self.db, saved)
        slot = self.root/"terminal-restored"
        portable.verified_restore(saved, slot, receipt)
        restored = kernel.connect(slot/"state.sqlite")
        self.addCleanup(restored.close)
        self.assertEqual(characters.load(restored, "undead")["creature"]["remains"], "destroyed")
        self.assertEqual(characters.load(restored, "construct")["creature"]["remains"], "wreck")
        self.assertEqual(characters.load(restored, "pc")["xp"], 2)
