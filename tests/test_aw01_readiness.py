"""AW-01 (independent authored-world gate 1954dc4): launch readiness recognizes supported authored ancestry packages
and refuses unavailable, unreviewed or tampered ones. Synthetic saves only."""
import json
from unittest import mock

import test_m8_ancestry_runtime as rt
from test_m61 import ready
from engine import ancestry, characters, kernel, scope, world


class AuthoredAncestryReadiness(rt.Runtime):
    """Runs only its own tests (the runtime base is imported as a module, so its tests are not collected twice)."""

    def origin_row(self, key, selection):
        row = kernel.lookup(self.db, "fixture.origin", 1)
        row.update(id=key, version=1)
        row["data"].update(places=[dict(id="a", version=1)], ancestries=[selection], spells=[])
        return row

    def install(self, selections):
        pack = ready()
        origins = [self.origin_row("test." + name, ref) for name, ref in selections.items()]
        world.install(self.db, pack, catalogue=origins)
        manifest = scope.digest(json.loads(self.db.execute("SELECT manifest FROM baseline").fetchone()[0]))
        return lambda name: scope.readiness(self.db, dict(edition=1, review=pack["review"], manifest=manifest,
                                                          origins=[dict(id="test." + name, version=1)]))

    def test_supported_authored_packages_are_ready(self):
        check = self.install({k.split(".")[1]: ancestry.ref(k) for k in ("ancestry.dwarf", "ancestry.orc",
                                                                      "ancestry.beastkin", "ancestry.mixed_heritage")})
        for name in ("dwarf", "orc", "beastkin", "mixed_heritage"):
            self.assertTrue(check(name)["ready"], name)

    @mock.patch.object(characters, "ANCESTRY_NATIVE_TRAITS", frozenset())   # the gate itself, with no consumer advertised
    def test_packages_with_unexecutable_traits_are_refused(self):
        blocked = ("ancestry.human", "ancestry.elf", "ancestry.halfling", "ancestry.draconic")
        check = self.install({k.split(".")[1]: ancestry.ref(k) for k in blocked})
        for key in blocked:
            with self.assertRaisesRegex(ValueError, "starting ancestry not yet executable"):
                check(key.split(".")[1])

    def test_the_legacy_fixture_ancestry_still_passes(self):
        check = self.install({"control": dict(id="fixture.ancestry", version=1)})
        self.assertTrue(check("control")["ready"])

    def alter(self, key, change):
        """Simulate a package altered before the world install, so the baseline pins the altered body."""
        body = kernel.lookup(self.db, key, 1)
        change(body["data"])
        self.db.execute("UPDATE content SET body=? WHERE id=? AND version=1", (json.dumps(body), key))

    def test_a_package_tampered_before_install_is_refused(self):
        def rename(data):
            source = json.loads(data["m6_source"])
            source["name"] += " (altered)"
            data["m6_source"] = json.dumps(source)
        self.alter("ancestry.dwarf", rename)
        check = self.install({"dwarf": ancestry.ref("ancestry.dwarf")})
        with self.assertRaisesRegex(ValueError, "unreviewed ancestry source"):
            check("dwarf")

    def test_a_reviewed_key_without_its_source_is_refused(self):
        self.alter("ancestry.dwarf", lambda data: data.pop("m6_source"))   # would otherwise look like a legacy fixture
        check = self.install({"dwarf": ancestry.ref("ancestry.dwarf")})
        with self.assertRaisesRegex(ValueError, "unreviewed ancestry source"):
            check("dwarf")

    def test_a_package_altered_after_install_is_refused_by_the_baseline(self):
        check = self.install({"dwarf": ancestry.ref("ancestry.dwarf")})
        self.assertTrue(check("dwarf")["ready"])
        self.alter("ancestry.dwarf", lambda data: data.update(m6_source=data["m6_source"] + " "))
        with self.assertRaisesRegex(ValueError, "altered catalogue pin"):
            check("dwarf")

    def test_mixed_heritage_needs_a_complete_reviewed_selection(self):
        for key in ancestry.HERITAGES:
            if not ancestry.blockers(key):               # leave only heritages that cannot supply the package
                self.alter(key, lambda data: data.update(m6_source=data["m6_source"] + " "))
        check = self.install({"mixed": ancestry.ref("ancestry.mixed_heritage")})
        with self.assertRaisesRegex(ValueError, "no complete mixed-heritage selection"):
            check("mixed")

for name in [n for n in vars(rt.Runtime) if n.startswith("test_")]:
    setattr(AuthoredAncestryReadiness, name, None)


if __name__ == "__main__":
    import unittest
    unittest.main()
