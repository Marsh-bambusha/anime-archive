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

    def test_discover_exclusions(self):
        items=[dict(title="Gintama",status="watched",ep=0,malId="918",
                    seasons=[dict(name="Silver Soul",malId=42)]),
               dict(title="Silent Voice",japanese="聲の形",status="watchlist")]
        records=[dict(title="Other name",malId=918),dict(title="GINTAMA!"),
                 dict(title="Season alias",malId="42"),dict(title="A Silent Voice",japanese="聲の形"),
                 dict(title="Gintama: The Very Final"),dict(title="Example Season 2"),
                 dict(title="New",malId=10,tags=["Drama"]),dict(title="New!")]
        self.assertEqual([x["title"] for x in main.suggestions(records,items,flags={10:False})],["New"])
        self.assertEqual(len(main.suggestions(records,items,False)),3)
        self.assertFalse(main.suggestions(records,items,genre="Action"))

    def test_relationship_direction_and_missing_data(self):
        from unittest.mock import patch
        records=[dict(title="Unrelated name",malId=1),dict(title="Part 2",malId=2),
                 dict(title="Original",malId=3),dict(title="Unknown",malId=4)]
        def row(mid,relation,kind):
            return dict(idMal=mid,relations=dict(edges=[dict(relationType=relation,node=dict(type=kind))]))
        rows=[row(1,"PREQUEL","ANIME"),row(2,"SEQUEL","ANIME"),row(3,"PREQUEL","MANGA")]
        with patch.object(main.httpx,"post") as post:
            post.return_value.raise_for_status.return_value.json.return_value=dict(data=dict(Page=dict(media=rows)))
            flags=main.sequel_flags(records)
            self.assertEqual(post.call_args.kwargs["json"]["variables"],{"ids":[1,2,3,4]})
            self.assertEqual(flags,{1:True,2:False,3:False})
            self.assertEqual(main.suggestions(records,[],flags=flags),records[1:3])
            self.assertEqual(main.suggestions(records,[],False),records)
            post.side_effect=main.httpx.TimeoutException("offline")
            self.assertEqual(main.sequel_flags(records),{})

    def test_franchise_progress_and_order(self):
        library=[dict(title="One Piece"),dict(title="Gintama")]
        links={3:{"title:onepiece"},4:{"title:gintama"},5:{"malId4"}}
        rows=[dict(title=str(i),malId=i) for i in range(3,7)]
        for hide in (True,False):
            self.assertEqual(main.suggestions(rows,library,hide,flags=dict.fromkeys(range(3,7),False),links=links),rows[-1:])
        self.assertEqual(main.watched_count(dict(status="watched",eps=201,ep=0)),201)
        titles=[dict(title="Z",rating=9),dict(title="A",rating=4),dict(title="B",rating=0)]
        for order,expected in [("A–Z","ABZ"),("Rating high to low","ZAB"),("Rating low to high","AZB")]:
            self.assertEqual("".join(a["title"] for a in sorted(titles,key=lambda a:main.library_key(a,order))),expected)

    def test_views(self):
        from unittest.mock import patch
        async def exercise():
            class Page:
                platform=main.ft.PagePlatform.ANDROID
                width=320
                overlay=[]
                views=[None]
                def add(self,x): self.view=x
                def open(self,x): self.dialog=x
                def close(self,x): pass
                def update(self): pass
                def run_task(self,func,*args):
                    if func.__name__=="search":
                        self.pending=func,args
            p=Page()
            guest=Library(self.folder)
            self.addCleanup(guest.db.close)
            with patch.object(main,"Library",return_value=guest),patch.object(main.ft.GridView,"scroll_to"):
                def sample(n):
                    ids=[1,2] if n==1 else [2,3]
                    return ([dict(title=f"New {i}",malId=i,aniId=i) for i in ids],
                            dict.fromkeys(ids,False),{},n==1)
                with patch.object(main,"discover_page",side_effect=sample) as load:
                    await main.main(p)
                panel=p.view.content.controls[0].content
                nav=p.bottom_appbar.content
                panel.controls[0].controls[-1].on_click(None)
                editor=p.views[-1].controls[0].content.content
                editor.controls[-1].content.controls[0].content.value="Test"
                editor.controls[0].controls[-1].on_click(None)
                self.assertEqual(len(p.views),1)
                grid=panel.controls[-1].controls[0]
                self.assertEqual(len(grid.controls),1)
                self.assertEqual(grid.runs_count,2)
                p.width=390
                p.on_resized(True)
                self.assertEqual(grid.runs_count,3)
                for i in [2,3,0]:
                    nav.controls[i].on_click(None)
                guest.merge([dict(title=f"Series {n}") for n in range(85)])
                nav.controls[0].on_click(None)
                self.assertEqual(len(grid.controls),36)
                grid.on_scroll(Stub(pixels=1000,max_scroll_extent=1100))
                self.assertEqual(len(grid.controls),72)
                field=panel.controls[1].controls[0]
                field.value="Series"
                await field.on_change(None)
                old,args=p.pending
                field.value="Test"
                await field.on_submit(None)
                latest,new=p.pending
                await latest(*new)
                await old(*args)
                self.assertEqual(len(grid.controls),1)
                nav.controls[1].on_click(None)
                task,args=p.pending
                await task(*args)
                body=panel.controls[-1]
                self.assertEqual(len(grid.controls),2)
                self.assertEqual(body.controls[-1].text,"Load more recommendations")
                hide=grid.controls[0].content.controls[0].controls[-1].content
                self.assertEqual(hide.tooltip,"Not interested")
                hide.on_click(None)
                self.assertEqual(len(grid.controls),1)
                p.dialog.on_action(None)
                self.assertEqual(len(grid.controls),2)
                await body.controls[-1].on_click(None)
                self.assertEqual(len(grid.controls),3)
                self.assertEqual(body.controls,[grid])
                self.assertEqual(load.call_count,2)
                field.value="My search"
                await field.on_submit(None)
                task,args=p.pending
                with patch.object(main,"catalogue",return_value=[dict(title="Test")]):
                    await task(*args)
                self.assertIsNot(panel.controls[-1].controls[0],grid)
                nav.controls[0].on_click(None)
                grid.controls[0].on_click(None)
                self.assertEqual(p.views[-1].route,"/details")
                p.views[-1].controls[0].content.content.controls[0].controls[-1].on_click(None)
                self.assertEqual(p.views[-1].controls[0].content.content.controls[0].controls[1].value,"Edit title")
        with patch.dict(os.environ,AA_DATA=self.folder):
            asyncio.run(exercise())
if __name__=="__main__":
    unittest.main()
