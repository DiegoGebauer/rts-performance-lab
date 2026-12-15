"""Evidencia sintética para cada rama del modelo de efectos."""

from dataclasses import FrozenInstanceError
import json
import unittest

from rtslab.knowledge.effects import Condition, Effect, Source, Targets, verification_status, weakest


class EffectsTests(unittest.TestCase):
    def test_verification_requires_independent_observation(self):
        first_dat = Source("dat", "extract one", 123, 10)
        other_dat = Source("dat", "extract two", 123, 10)
        strings = Source("strings", "description one", 123, 10)
        other_strings = Source("strings", "description two", 123, 10)
        observation = Source("observation", "control one", 123, 10.01)
        other_observation = Source("observation", "control two", 123, 10.01)
        self.assertEqual(verification_status([]), "unknown")
        self.assertEqual(verification_status([first_dat]), "base")
        self.assertEqual(verification_status([first_dat, other_dat]), "base")
        self.assertEqual(verification_status([strings]), "described")
        self.assertEqual(verification_status([strings, other_strings]), "described")
        self.assertEqual(verification_status([first_dat, strings]), "described")
        self.assertEqual(verification_status([observation]), "unknown")
        self.assertEqual(verification_status([observation, other_observation]), "unknown")
        self.assertEqual(verification_status([first_dat, observation]), "conflict")
        self.assertEqual(verification_status([first_dat, observation], tolerance=.02), "verified")
        self.assertEqual(verification_status([strings, observation], tolerance=.02), "verified")
        self.assertEqual(verification_status([strings, Source("observation", "older", 122, 10)]), "described")
        self.assertEqual(verification_status([strings, Source("observation", "pending", 123)]), "described")

    def test_conflict_overrides_agreement(self):
        sources = [Source("dat", "extract", 123, 10), Source("observation", "control", 123, 10),
                   Source("strings", "description", 123, 11)]
        self.assertEqual(verification_status(sources), "conflict")
        self.assertEqual(verification_status(reversed(sources)), "conflict")
        self.assertEqual(verification_status(sources[:1] + [Source("dat", "extract two", 123, 11)]), "conflict")

    def test_weakest(self):
        self.assertEqual(weakest(("verified", "base")), "base")
        self.assertEqual(weakest(("base", "described", "verified")), "described")
        self.assertEqual(weakest(("described", "unknown")), "unknown")

    def test_effect_is_immutable_and_serializable(self):
        values = {"Feudal Age": 10}
        effect = Effect("synthetic", "tech", 54, "attack", "add", values, Targets(unit_ids=(2, 1, 2)),
                        Condition(), "described", (Source("strings", "description", 123),), "Copper Guard +10 attack")
        values["Feudal Age"] = 5
        self.assertEqual(effect.values_by_age["Feudal Age"], 10)
        with self.assertRaises(FrozenInstanceError):
            setattr(effect, "id", "other")
        self.assertEqual(effect.targets.unit_ids, (1, 2))
        self.assertEqual(json.loads(json.dumps(effect.to_dict()))["values_by_age"], {"Feudal Age": 10})
