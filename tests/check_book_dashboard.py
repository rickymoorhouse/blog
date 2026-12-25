import sys
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path

sys.path.insert(0, str(Path('scripts').resolve()))
import book_dashboard as d


class Books(unittest.TestCase):
    def setUp(self):
        self.key = '2026-my-book'
        self.work = dict(title="My Book", author="A Writer", hiveId="bk_1")
        self.event = dict(book="my-book", year=2026, posted="2026-12-25T03:42:53Z")
        self.uri = f"at://{d.DID}/{d.reading.BOOK}/123"
        self.old = dict(uri=self.uri, cid="abc", value=dict(hiveId="bk_1", title="My Book",
                        authors="A Writer", finishedAt="2019-01-01T12:00:00Z", review="Original"))
        self.records = [self.old]
        self.files = {d.reading.CAT:'{"my-book":{}}',d.reading.EVENTS:'{"2026-my-book":{}}'}
        item = SimpleNamespace(event_id=self.key, reading=(self.work,self.event))
        def mock(obj,key,value=None):
            return self.enterContext(patch.object(obj,key,return_value=value))
        mock(d.atmosphere_preview,'select_items',([item],self.files))
        mock(d.reading,'clean_targets')
        mock(d.site,'deployed',{})
        self.live=mock(d.site,'check_item','Live')
        mock(d.hive,'library',self.records)
        self.login=mock(d,'sign_in',SimpleNamespace(me=SimpleNamespace(did=d.DID)))
        self.find=mock(d.reading,'find_record')
        self.write=mock(d.reading,'write_record',self.uri)
        self.stage=mock(d.reading,'stage_metadata')

    def test_status(self):
        index=list(d.hive.index(self.records))
        self.assertEqual(d.state(self.work,self.event,index),'Not shared')
        self.assertEqual(d.state(self.work,dict(year=2019),index),'Matched')
        self.assertEqual(d.state(self.work,dict(year=2020),index),'Year only')
        self.assertEqual(d.state(self.work,dict(year=2026,status='unfinished'),index),'Not finished')
        self.assertEqual(d.state(self.work,self.event,None),'Unknown')

    def test_reread(self):
        preview=d.delivery(dict(event=self.key))
        self.login.assert_not_called()
        self.assertEqual(preview['previous'],self.old['value']['finishedAt'])
        old=d.reading.RemoteRecord(**self.old)
        def find(*args):
            if not self.write.called:
                return old
            return d.reading.RemoteRecord(self.uri,"updated",self.write.call_args.args[3])
        self.find.side_effect=find
        self.assertTrue(d.delivery(dict(event=self.key,confirm=True,token=preview['token']))['saved'])
        result=self.write.call_args.args[3]
        self.assertEqual(result['previousReads'],[{'finishedAt':preview['previous']}])
        self.assertEqual(result['review'],'Original')
        self.stage.assert_called_once()

    def test_stale_or_offline(self):
        preview=d.delivery(dict(event=self.key))
        self.old['cid']='new'
        with self.assertRaises(d.click.ClickException):
            d.delivery(dict(event=self.key,confirm=True,token=preview['token']))
        self.live.return_value='Changed'
        with self.assertRaises(d.click.ClickException):
            d.delivery(dict(event=self.key))
        self.write.assert_not_called()
        self.login.assert_not_called()

    def test_new_edition(self):
        self.records.clear()
        del self.work['hiveId']
        with patch.object(d,'candidates',return_value=[dict(id='bk_2')]):
            self.assertIn('choices',d.delivery(dict(event=self.key)))
            with self.assertRaises(d.click.ClickException):
                d.delivery(dict(event=self.key,hive='bk_3'))
            self.assertFalse(d.delivery(dict(event=self.key,hive='bk_2'))['updating'])
        self.login.assert_not_called()


if __name__=='__main__':
    unittest.main()
