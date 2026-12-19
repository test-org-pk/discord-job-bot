import unittest, tempfile, json
from pathlib import Path
import alerts

class Alerts(unittest.TestCase):
    def test_new_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'seen.json'
            sent = []
            for jobs in [[1],[1,2],[1,2]]:
                alerts.check(path, [{'id':i} for i in jobs], sent.append)
            self.assertEqual(sent, [{'id':2}])

    def test_feed(self):
        row = dict(id='a', active=True, is_visible=True, url='https://example.org/job', date_posted=1)
        rows = [row, dict(row, active=False), dict(row, is_visible=False)]
        self.assertEqual(alerts.select(rows,'Internship'), [dict(row, kind='Internship')])

    def test_discord(self):
        job = dict(kind='New Grad', company_name='Example', title='Developer', locations=['NYC'],
                   category='Software', url='https://example.org/job',date_posted=100)
        req = alerts.request('https://discord.com/api/webhooks/123/test', job)
        self.assertTrue(req.full_url.endswith('?wait=true'))
        data = json.loads(req.data)
        self.assertEqual(data['allowed_mentions']['parse'], [])
        self.assertIn('New Grad',data['embeds'][0]['title'])
        self.assertEqual(data['embeds'][0]['url'],job['url'])

    def test_failed_send_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'seen.json'
            path.write_text('[]')
            sent = []
            def fail(job):
                raise OSError()
            with self.assertRaises(OSError):
                alerts.check(path,[{'id':1}],fail)
            alerts.check(path,[{'id':1}],sent.append)
            self.assertEqual(sent,[{'id':1}])

    def test_preview(self):
        from unittest.mock import patch
        with patch.object(alerts, 'fetch',return_value=[dict(title='Developer',company_name='Example')]), patch.object(alerts,'check') as check:
            alerts.cycle(None)
            check.assert_not_called()
    def test_cloud_requires_secret(self):
        import subprocess, sys
        result = subprocess.run([sys.executable, 'alerts.py', '--once'],
                                env=dict(alerts.os.environ, DISCORD_WEBHOOK_URL=''),
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Missing Discord secret', result.stderr)
    def test_us_eligibility(self):
        row = dict(locations=['Toronto, ON','Remote','Radnor, PA','Remote in USA','London, UK'])
        for status in ['No Sponsorship','Does Not Offer Sponsorship','U.S. Citizenship is Required']:
            self.assertEqual(alerts.eligible([dict(row,sponsorship=status)]), [])
        job = dict(row,sponsorship='Offers Sponsorship')
        self.assertEqual(alerts.eligible([job]), [dict(job,locations=['Radnor, PA','Remote in USA'])])
        self.assertEqual(alerts.eligible([dict(job,locations=['Vancouver, BC','Remote'])]), [])
        self.assertTrue(alerts.eligible([dict(job,locations=['NYC'],sponsorship='Open to Sponsorship')]))
    def test_routing(self):
        from unittest.mock import patch
        with patch.object(alerts, 'fetch', side_effect=lambda k:[dict(kind=k,id=k)]), patch.object(alerts,'check',side_effect=lambda path, jobs, send:send(jobs[0])), patch.object(alerts,'deliver') as send:
            alerts.cycle('intern','grad')
            self.assertEqual([c.args[0] for c in send.call_args_list],['intern','grad'])
            send.reset_mock()
            alerts.cycle('intern')
            self.assertEqual([c.args[0] for c in send.call_args_list],['intern'])
    def test_unspecified_sponsorship(self):
        for fields in [{}, {'sponsorship':None}, {'sponsorship':'Other'}, {'sponsorship':'Unknown'}]:
            job = dict(fields,locations=['NYC'],title='Engineer',company_name='Example',kind='Internship',url='https://example.org',category='Software',date_posted=1)
            selected = alerts.eligible([job])
            self.assertEqual(len(selected),1)
            data = json.loads(alerts.request('https://discord.com/api/webhooks/123/test', selected[0]).data)
            self.assertIn('Sponsorship not specified',data['embeds'][0]['description'])
