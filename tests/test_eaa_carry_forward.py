"""An empty EAA source keeps the last good data, labeled stale (2026-12-17 outage; Saul, 2026-12-18)."""
import json, tempfile, unittest
from pathlib import Path
from unittest import mock
from tools import eaa


class EaaCarryForwardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); d = Path(self.tmp.name)
        self.sites, self.conds = d / 'eaa-sites.json', d / 'eaa-conditions.json'
        self.sites.write_text(json.dumps({'retrieved_at': '2026-11-07T12:00:00+00:00',
                                          'sites': {'wells': [{'siteId': 'ANR602', 'siteStatus': 'Active'}], 'rain': [{'siteId': 'R1'}], 'streams': []}}))
        self.conds.write_text(json.dumps({'retrieved_at': '2026-11-07T12:00:00+00:00', 'summary': {'Comal Springs': {'today': 136}}}))
        self.p = [mock.patch.object(eaa, 'SITES', self.sites), mock.patch.object(eaa, 'CONDITIONS', self.conds), mock.patch.dict(eaa.CARRIED, clear=True)]
        for x in self.p: x.start()

    def tearDown(self):
        for x in self.p: x.stop()
        self.tmp.cleanup()

    def test_empty_list_keeps_last_good_sites_and_names_it(self):
        sites = eaa.carry_forward_sites({'wells': [], 'rain': [], 'streams': []})
        self.assertEqual([s['siteId'] for s in sites['wells']], ['ANR602'])
        self.assertEqual(eaa.CARRIED['wells']['since'], '2026-11-07T12:00:00+00:00')
        self.assertNotIn('streams', eaa.CARRIED)   # nothing to carry
        eaa.write_sites(sites, 1)
        rec = json.loads(self.sites.read_text())
        self.assertEqual(rec['counts']['wells']['listed'], 1); self.assertIn('wells', rec['carried_forward'])
        # a second empty day keeps the first stale date
        eaa.CARRIED.clear(); eaa.carry_forward_sites({'wells': [], 'rain': [], 'streams': []})
        self.assertEqual(eaa.CARRIED['wells']['since'], '2026-11-07T12:00:00+00:00')

    def test_a_real_list_replaces_the_old_one(self):
        sites = eaa.carry_forward_sites({'wells': [{'siteId': 'NEW1'}], 'rain': [{'siteId': 'R2'}], 'streams': []})
        self.assertEqual(sites['wells'], [{'siteId': 'NEW1'}]); self.assertEqual(eaa.CARRIED, {})

    def test_error_page_keeps_last_good_conditions(self):
        page = Path(self.tmp.name) / 'p.html'; page.write_text('<title>Oops! An error occurred.</title>')
        meta = {'status': 200, 'bytes': 40, 'retrieved_at': '2026-12-18T00:00:00+00:00', 'sha256': 'x'}
        with mock.patch.object(eaa, 'fetch', return_value=(page, meta)):
            eaa.conditions()
        rec = json.loads(self.conds.read_text())
        self.assertEqual(rec['summary'], {'Comal Springs': {'today': 136}})
        self.assertEqual(rec['stale']['since'], '2026-11-07T12:00:00+00:00'); self.assertEqual(rec['stale']['last_status'], 200)


if __name__ == '__main__':
    unittest.main()
