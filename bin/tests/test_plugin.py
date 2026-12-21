"""Plugin packaging: plugin.json, skill front matter, and the area contract of every handler."""
import glob
import json
import os
import re
import unittest

from lib import areas, config

PLUGIN_JSON = os.path.join(config.PLUGIN, '.claude-plugin', 'plugin.json')


def front_matter(path):
    text = open(path, encoding='utf-8').read()
    match = re.match(r'---\n(.*?)\n---\n', text, re.S)
    return dict(re.findall(r'^(\w+):\s*(.*)$', match.group(1), re.M)) if match else {}


def skills():
    return {os.path.basename(os.path.dirname(p)): front_matter(p) for p in glob.glob(os.path.join(config.PLUGIN, 'skills', '*', 'SKILL.md'))}


class Plugin(unittest.TestCase):
    def test_plugin_json_valid(self):
        data = json.load(open(PLUGIN_JSON))
        self.assertEqual(data['name'], 'orca-mission-control')
        self.assertEqual(data['license'], 'MIT')
        self.assertRegex(data['version'], r'^\d+\.\d+\.\d+$')
        self.assertTrue(data['description'])
        self.assertTrue(open(os.path.join(config.PLUGIN, 'LICENSE')).read().startswith('MIT License'))

    def test_every_skill_has_name_and_description(self):
        found = skills()
        self.assertGreaterEqual(len(found), 14)
        for folder, meta in found.items():
            self.assertEqual(meta.get('name'), folder)
            self.assertGreater(len(meta.get('description', '')), 20, folder)

    def test_every_handler_declares_area_and_contract(self):
        handlers = {k: v for k, v in skills().items() if k not in ('mission-control', 'mission-control-setup')}
        for folder, meta in handlers.items():
            self.assertIn(meta.get('area'), config.AREAS, folder)
            self.assertEqual(meta.get('contract'), str(areas.CONTRACT), folder)
            if os.path.exists(os.path.join(config.PLUGIN, 'skills', folder, 'adapter')):
                self.assertTrue(areas.COMMANDS.get(meta['area']), f'{folder} has an adapter, but its area has no commands')
        self.assertEqual({m['area'] for m in handlers.values()}, set(config.AREAS))


if __name__ == '__main__':
    unittest.main()
