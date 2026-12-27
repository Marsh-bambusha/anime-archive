import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Stub
sys.path.insert(0,str(Path(__file__).parent/"src"))
import main
from library import Library

class MockDrive:
    owner="demo"
    def __init__(self):
        self.docs={"website":dict(schema=1,writer="web",owner=self.owner,rows=[
            ["id1",1,dict(id="id1",title="Example",rating=7,ep=3,status="watching",seasons=[dict(name="OVA",ep=1)])],
            ["",1,["id1"]]])}
    def files(self):
        return list(self.docs.items())
    def put(self,fid,data):
        self.docs[fid or data["writer"]]=data

class Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.folder=t.name
        self.drive=MockDrive()
        self.lib=Library(t.name,"demo")
        self.addCleanup(self.lib.db.close)
        self.lib.sync(self.drive)

    def test_round_trip(self):
        title=self.lib.items()[0]
        self.lib.edit({"id1":dict(title, rating=9)})
        self.lib.sync(self.drive)
        row=self.drive.docs[self.lib.data["writer"]]["rows"][0]
        self.assertEqual(row[2]["rating"],9)
        self.assertEqual(row[2]["seasons"],title["seasons"])
        self.assertGreater(row[1],1)
        self.assertFalse(self.lib.data["pending"])
        self.lib.edit({"id1":None})
        self.lib.sync(self.drive)
        self.assertEqual(self.lib.items(),[])
        self.assertIn(["id1",self.lib.data["rows"]["id1"][0],None],self.drive.docs[self.lib.data["writer"]]["rows"])

    def test_conflict(self):
        self.lib.edit({"id1":dict(self.lib.items()[0],rating=6)})
        old=self.drive.docs["website"]["rows"][0]
        old[1]=10
        old[2]["rating"]=10
        self.lib.sync(self.drive)
        self.assertEqual(sorted(a["rating"] for a in self.lib.items()),[6,10])

    def test_import_and_guest(self):
        guest=Library(self.folder)
        self.addCleanup(guest.db.close)
        self.assertEqual(guest.items(),[])
        with self.assertRaises(ValueError):
            guest.sync(self.drive)
        self.assertEqual(guest.merge([dict(title="New"),dict(title="new")]),1)
        self.assertEqual(len(self.lib.items()),1)
        self.assertEqual(self.lib.items()[0]["rating"],7)

    def test_failure_and_restart(self):
        self.lib.merge([dict(title="Offline")])
        def fail(*args):
            raise OSError()
        self.drive.put=fail
        with self.assertRaises(OSError):
            self.lib.sync(self.drive)
        again=Library(self.folder,"demo")
        self.addCleanup(again.db.close)
        self.assertEqual(len(again.items()),2)
        self.assertTrue(again.data["pending"])

    def test_views(self):
        async def exercise():
            os.environ["AA_DATA"]=self.folder
            class Page:
                platform=main.ft.PagePlatform.WINDOWS
                client_storage={}
                overlay=[]
                def add(self,x): self.view=x
                def open(self,x): self.dialog=x
                def close(self,x): pass
                def update(self): pass
                def run_task(self,func): pass
            p=Page()
            await main.main(p)
            panel=p.view.content.content.controls[1]
            panel.controls[0].controls[-1].on_click(None)
            p.dialog.content.controls[0].value="Test"
            p.dialog.actions[-1].on_click(None)
            self.assertEqual(len(panel.controls[-1].controls[0].controls),1)
            for i in [2,3,0]:
                p.navigation_bar.on_change(Stub(control=Stub(selected_index=i)))
        asyncio.run(exercise())
        import gc
        gc.collect()

if __name__=="__main__":
    unittest.main()
