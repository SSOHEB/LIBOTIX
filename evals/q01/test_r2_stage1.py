import unittest
import r2_stage1 as stage
import credential_client as r1


class StageTests(unittest.TestCase):
    def test_r1_unchanged_and_r2_no_solution(self):
        for role in ('investigator', 'recovery'):
            self.assertEqual(stage.prompt('r1', role), r1.role_prompt(role))
        self.assertNotIn('a minimal guard returns an empty string', stage.prompt('r2', 'recovery'))
        self.assertIn('def parse_empty(value):\n    return value.strip()', stage.prompt('r2', 'recovery'))

    def test_pair_settings_match(self):
        for model in stage.MODELS:
            for role in ('investigator', 'recovery'):
                a = stage.request(model, 'r1', role); b = stage.request(model, 'r2', role)
                a.pop('messages'); b.pop('messages')
                self.assertEqual(a, b)
        settings = stage.request('nemotron', 'r2', 'recovery')['provider']
        self.assertEqual(settings['max_price'], {'prompt': 0, 'completion': 0, 'request': 0})
        self.assertFalse(settings['allow_fallbacks'])

    def test_unverified_groq_fails_before_credential(self):
        with self.assertRaises(ValueError):
            stage.run('groq', 'r1', 'investigator')


if __name__ == '__main__':
    unittest.main()
