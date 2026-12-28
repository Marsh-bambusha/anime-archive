"""Exercise the actual shared Discover script in isolated Edge contexts."""
from pathlib import Path
from playwright.sync_api import sync_playwright

assert Path("index.html").read_bytes()==Path("website/index.html").read_bytes()
with sync_playwright() as p:
    browser=p.chromium.launch(channel="msedge",headless=True)
    for url,path in [("http://tauri.localhost/","website/index.html"),("https://marsh-bambusha.github.io/anime-archive/","index.html")]:
        page=browser.new_page()
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        def route(r):
            if r.request.url==url:
                return r.fulfill(path=path)
            if "graphql.anilist.co" in r.request.url:
                ids=r.request.post_data_json["variables"]["ids"]
                assert ids==[1,2,3]
                rows=[{"idMal":i,"relations":{"edges":[{"relationType":kind,"node":{"type":"ANIME"}}]}}
                      for i,kind in [(1,"PREQUEL"),(2,"SEQUEL")]]
                return r.fulfill(json={"data":{"Page":{"media":rows}}})
            r.abort()
        page.route("**/*",route)
        page.goto(url)
        assert not errors,errors
        flags=page.evaluate("""async()=>{
          const sample=(title,kind,type='ANIME')=>fromAniListMedia({title:{english:title},coverImage:{large:'demo'},
            relations:{edges:[{relationType:kind,node:{type}}]}})
          const list=[sample('Entirely different','PREQUEL'),sample('Season 2','SEQUEL'),
            sample('Side story','PARENT'),sample('Adaptation','PREQUEL','MANGA'),
            fromAniListMedia({title:{english:'Unknown'},coverImage:{large:'demo'}})]
          const fallback=[1,2,3].map(malId=>({malId}))
          await verifyFallbackRelations(fallback)
          prefs.hideSeq=true
          const allowed=()=>list.map(c=>isAllowedCandidate(c,new Set()))
          const filtered=allowed()
          prefs.hideSeq=false
          return [filtered,allowed(),fallback.map(c=>c.hasAnimePrequel)]
        }""")
        assert flags==[[False,True,True,True,False],[True]*5,[True,False,None]],flags
        print(path,"passed")
        page.close()
    browser.close()
