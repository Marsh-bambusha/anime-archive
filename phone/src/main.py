import os
import hashlib
import json
import time
import asyncio
from pathlib import Path
import flet as ft
import httpx
from library import Library, Drive, uid, GUEST
from identity import desktop_token, android_token, protect, renew

BG, PANEL, INK, MUTED, PINK = "#100F20","#201E37","#F7F3FF","#B6AFCE","#FF91C7"
ACCENTS = {"Sakura":"#CEADFF","Lagoon":"#6DE8DC","Peach":"#FFB48F","Rose":"#FF91C7"}
STATUS = {"watchlist":"Watchlist","watching":"Watching","watched":"Completed","hold":"On hold","dropped":"Dropped"}
I = ft.Icons


import unicodedata
from urllib.parse import quote


def keys(a):
    for field in ("malId","aniId"):
        if a.get(field):
            yield field+str(a[field])
    for title in [a.get("title"),a.get("name"),a.get("japanese"),*(a.get("alt") or [])]:
        norm="".join(c for c in unicodedata.normalize("NFKC",str(title or "")).casefold() if c.isalnum())
        if norm:
            yield "title:"+norm


def index_library(items):
    return {k:a for a in items for part in [a,*(a.get("seasons") or [])] for k in keys(part)}


RELATIONS_QUERY = """
query($ids: [Int]) {
  Page(perPage: 50) {
    media(type: ANIME, idMal_in: $ids) {
      idMal
      relations { edges { relationType node { type id idMal title { english romaji native } } } }
    }
  }
}
"""


def record_edges(row,flags,links):
    edges=row["relations"]["edges"]
    if isinstance(edges,list):
        if links is not None:
            related=set()
            for edge in edges:
                node=edge["node"]
                if node["type"]=="ANIME" and edge["relationType"]!="CHARACTER":
                    related.update(keys(dict(malId=node.get("idMal"),aniId=node.get("id"),
                                     alt=list((node.get("title") or {}).values()))))
            links[int(row["idMal"])]=related
        flags[int(row["idMal"])]=any(
            edge["relationType"]=="PREQUEL" and edge["node"]["type"]=="ANIME"
            for edge in edges)


DISCOVER_QUERY = """
query($page:Int){
 Page(page:$page,perPage:40){
  pageInfo{hasNextPage}
  media(type:ANIME,isAdult:false,sort:[SCORE_DESC,ID]){
   id idMal title{english romaji native} coverImage{large} episodes format
   averageScore seasonYear genres
   relations{edges{relationType node{type id idMal title{english romaji native}}}}
  }
 }
}
"""


def fallback_page(number):
    links={}
    records=catalogue("",number)
    flags=sequel_flags(records,links)
    return records,flags,links,len(records)==25


def discover_page(number):
    flags,links={},{}
    try:
        data=httpx.post("https://graphql.anilist.co",timeout=6,json={
            "query":DISCOVER_QUERY,"variables":{"page":number}
        }).raise_for_status().json()["data"]["Page"]
        records=[]
        for row in data["media"]:
            t=row["title"]
            title=t.get("english") or t.get("romaji") or t.get("native")
            if not title or not row.get("idMal"):
                continue
            record_edges(row,flags,links)
            records.append(dict(title=title,alt=list(filter(None,t.values())),japanese=t.get("native") or "",
                aniId=row["id"],malId=row["idMal"],poster=row["coverImage"].get("large") or "",
                eps=row.get("episodes") or 0,type=row.get("format") or "TV",tags=row.get("genres") or [],
                year=row.get("seasonYear"),score=(row.get("averageScore") or 0)/10))
        return records,flags,links,data["pageInfo"]["hasNextPage"]
    except (httpx.HTTPError,KeyError,TypeError,ValueError,AttributeError):
        # Do not jump between providers with different pagination.
        if number!=1:
            raise
        return fallback_page(number)


def sequel_flags(records,links=None):
    # Only public catalogue IDs are sent. A PREQUEL edge points back from
    # the candidate to its predecessor. SEQUEL points in the other direction.
    ids=list(dict.fromkeys(int(a["malId"]) for a in records if str(a.get("malId","")).isdigit()))
    flags={}
    for start in range(0,len(ids),50):
        try:
            payload=httpx.post("https://graphql.anilist.co",timeout=8,json={
                "query":RELATIONS_QUERY,"variables":{"ids":ids[start:start+50]}
            }).raise_for_status().json()
            if payload.get("errors"):
                continue
            for row in payload["data"]["Page"]["media"]:
                try:
                    record_edges(row,flags,links)
                except (KeyError,TypeError,ValueError):
                    continue
        except (httpx.HTTPError,KeyError,ValueError,TypeError,AttributeError):
            break
    return flags


def suggestions(records,items,hide=True,genre="Any genre",order="Top rated",flags=None,links=None):
    library=set(index_library(items))
    seen=library.copy()
    # Follow catalogue links through other known candidates, even across pages.
    blocked=set(library)
    if links:
        pending=dict(links)
        while pending:
            linked=[mid for mid,related in pending.items()
                    if "malId"+str(mid) in blocked or not blocked.isdisjoint(related)]
            if not linked:
                break
            for mid in linked:
                blocked.add("malId"+str(mid))
                blocked.update(k for k in pending.pop(mid) if k.startswith(("malId","aniId")))
    flags=flags or {}
    out=[]
    for a in records:
        ids=set(keys(a))
        if seen & ids or (genre!="Any genre" and genre not in a.get("tags",[])):
            continue
        if not blocked.isdisjoint(ids):
            continue
        if hide and flags.get(a.get("malId")) is not False:
            continue
        out.append(a)
        seen.update(ids)
    if order=="Relevance":
        return out
    return sorted(out,key=lambda a:float(a.get("year" if order=="Newest" else "score") or 0),reverse=True)


def fetch(path,params=None):
    for base in ("https://api.tenrai.org/v1/", "https://api.jikan.moe/v4/"):
        try:
            data=httpx.get(base+path,params=params,timeout=7).raise_for_status().json()["data"]
            if data is not None:
                return data
        except (httpx.HTTPError,ValueError,KeyError,TypeError):
            pass
    raise ConnectionError("Catalogue unavailable")


def metadata(x):
    return dict(title=x.get("title_english") or x["title"],malId=x["mal_id"],
                japanese=x.get("title_japanese") or "",type=x.get("type") or "TV",
                alt=[x["title"],*(x.get("title_synonyms") or [])],
                poster=x["images"]["jpg"].get("image_url") or "",eps=x.get("episodes") or 0,
                score=x.get("score"),year=x.get("year") or (x.get("aired",{}).get("from") or "")[:4],
                studios=", ".join(g["name"] for g in x.get("studios",[])),
                synopsis=x.get("synopsis") or "",tags=[g["name"] for g in x.get("genres",[])])


def catalogue(query,page_number=1):
    params={"limit":25,"sfw":"true","page":page_number}
    if query:
        params["q"]=query
    return [metadata(x) for x in fetch("anime" if query else "top/anime",params)]


def rich_details(a):
    mid=a.get("malId")
    if not mid:
        matches=catalogue(a["title"])
        mid=next((x["malId"] for x in matches if set(keys(x)) & set(keys(a))),None)
    if not mid:
        return {}
    x=fetch(f"anime/{int(mid)}/full")
    info=metadata(x)
    info["related"]=[dict(name=y["name"],malId=y["mal_id"],relation=r["relation"])
                     for r in x.get("relations",[]) for y in r["entry"] if y["type"]=="anime"]
    return info


def library_key(item,order):
    title=item["title"].casefold()
    if not order.startswith("Rating"):
        return title
    rating=float(item.get("rating") or 0)
    return (not rating,-rating if order=="Rating high to low" else rating,title)


def watched_count(a):
    if a.get("status")=="watched" or a.get("watched"):
        return int(a.get("eps") or a.get("ep") or 0)
    return int(a.get("ep") or 0)


def aired_count(a):
    """Return a confirmed final total or latest aired episode, never a future episode."""
    if a.get("eps"):
        return int(a["eps"])
    field="id" if a.get("aniId") else "idMal" if a.get("malId") else "search"
    term=a.get("aniId") or a.get("malId") or a.get("title") or a.get("name")
    if not term:
        return 0
    kind="String" if field=="search" else "Int"
    query="query($v:"+kind+"){Media(type:ANIME,"+field+":$v){id episodes status title{english romaji native}}}"
    def request(q,v):
        return httpx.post("https://graphql.anilist.co",timeout=6,json={"query":q,"variables":v}).raise_for_status().json()["data"]
    try:
        media=request(query,{"v":term if field=="search" else int(term)})["Media"]
        if field=="search" and not set(keys(a)).intersection(keys(dict(alt=media["title"].values()))):
            return 0
        if media["status"]=="FINISHED" and media["episodes"]:
            return media["episodes"]
        result=request("query($id:Int,$now:Int){Page(perPage:1){airingSchedules(mediaId:$id,airingAt_lesser:$now,sort:TIME_DESC){episode}}}",
                       {"id":media["id"],"now":int(time.time())})
        return result["Page"]["airingSchedules"][0]["episode"]
    except (ValueError,TypeError,KeyError,IndexError,httpx.HTTPError):
        return 0


async def main(page: ft.Page):
    page.title = "Anime Archive"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor=BG
    page.padding=0
    page.fonts={}
    page.theme=ft.Theme(color_scheme_seed=ACCENTS["Sakura"],use_material3=True,
                        bottom_appbar_theme=ft.BottomAppBarTheme(height=52))
    # Flet 0.28.3 uses a different spelling for this key in the Flutter renderer.
    page.theme.bottom_app_bar_theme=page.theme.bottom_appbar_theme
    page.dark_theme=page.theme
    mobile=page.platform==ft.PagePlatform.ANDROID
    folder=Path(os.getenv("AA_DATA") or os.getenv("FLET_APP_STORAGE_DATA") or Path(os.getenv("LOCALAPPDATA",Path.home()))/"Anime Archive")
    folder.mkdir(parents=True,exist_ok=True)
    session=folder/"session.dat"
    remember=ft.Checkbox(label="Stay signed in on this device",value=True)
    guest=Library(folder)
    lib=guest
    cloud=None
    message="Guest · On this device"
    busy=False
    theme_file=folder/"accent.txt"
    accent=ACCENTS.get(theme_file.read_text() if theme_file.exists() else "",ACCENTS["Sakura"])
    active=0
    state="all"
    results=[]
    searches=["",""]
    generation=0
    cache={}
    details_cache={}
    relations={}
    links={}
    library_order="List order"
    episode_cache={}
    episode_lock=asyncio.Semaphore(2)
    async def resolve_episodes(a,control):
        async with episode_lock:
            count=await asyncio.to_thread(aired_count,a)
        episode_cache[a["id"]]=count
        if count and control.page:
            control.value=("Completed  ·  " if compact else "")+f"{count} ep watched"+("  ★ "+str(a["rating"]) if a.get("rating") else "")
            control.update()
    feed=[]
    next_page=1
    provider=discover_page
    loading=None
    dismissals={}
    def hidden():
        owner=lib.owner
        path=folder/("hidden-"+hashlib.sha256(owner.encode()).hexdigest()+".json")
        if owner not in dismissals:
            try:
                dismissals[owner]=set(json.loads(path.read_text()))
            except (OSError,ValueError,TypeError):
                dismissals[owner]=set()
        return path,dismissals[owner]

    def dismiss(a,undo=False):
        path,ids=hidden()
        key=a["malId"]
        updated=ids-{key} if undo else ids|{key}
        try:
            tmp=path.with_suffix(".tmp")
            tmp.write_text(json.dumps(sorted(updated)))
            tmp.replace(path)
        except OSError:
            return note("Could not save this preference.")
        dismissals[lib.owner]=updated
        if active==1 and not (query.value or "").strip():
            browse()
        if not undo:
            owner=lib
            page.open(ft.SnackBar(ft.Text("Hidden from Discover"),action="Undo",
                on_action=lambda e:dismiss(a,True) if lib is owner else None))

    genre="Any genre"
    order="Top rated"
    hide=True
    summary=ft.Text(size=11,color=MUTED)
    summary_link=ft.Container(summary)
    filters=ft.Row(scroll=ft.ScrollMode.AUTO,spacing=6)
    last_result=None
    counter=ft.Text(color=MUTED,size=11,expand=True,max_lines=1,overflow=ft.TextOverflow.ELLIPSIS,text_align=ft.TextAlign.RIGHT)
    panel=ft.Column(expand=True,spacing=6)
    body=ft.Column(expand=True,spacing=4)
    clear=ft.IconButton(I.CLOSE_ROUNDED,icon_size=17,tooltip="Clear search",visible=False)
    query=ft.TextField(hint_text="Search library",prefix_icon=ft.Icon(I.SEARCH_ROUNDED,size=19,color=MUTED),
                       border_radius=13,bgcolor=PANEL,border_color="#383452",expand=True,dense=True,
                       text_size=14,content_padding=ft.padding.symmetric(horizontal=10,vertical=10))
    nav=ft.Row(spacing=0)
    grid=ft.GridView(expand=True,spacing=8,run_spacing=8,build_controls_on_demand=True,
                     padding=ft.padding.only(top=2,bottom=8),on_scroll_interval=150)
    visible_items=[]

    def note(text):
        page.open(ft.SnackBar(ft.Text(text)))

    def text(s,size=14,color=INK,strong=False):
        return ft.Text(str(s),size=size,color=color,weight=ft.FontWeight.BOLD if strong else None)

    def button(label,fn,icon=None):
        return ft.FilledButton(label,icon=icon,on_click=fn,bgcolor=accent,color=BG)

    def box(content):
        return ft.Container(content,padding=16,bgcolor=PANEL,border_radius=18)

    def warning(e):
        note("Could not save. Check storage and reopen the library.")

    def change(item,old=None):
        if item and item.get("status")=="watched":
            item["watched"]=True
            item["ep"]=watched_count(item)
        if old and next((x for x in lib.items() if x["id"]==old["id"]),None)!=old:
            note("This title changed during sync. Open it again.")
            return False
        try:
            lib.edit({item["id"] if item else old["id"]:item})
        except Exception:
            warning(None)
            return False
        render()
        if cloud:
            page.run_task(sync)
        return True

    def edit(item=None,existing=False):
        if len(page.views)>1:
            return
        source=item or {}
        if not item and active in (0,1):
            source={"title":(query.value or "").strip()}
        owner=lib
        title=ft.TextField(label="Title",value=source.get("title",""),autofocus=not item)
        status=ft.Dropdown(label="Status",value=source.get("status","watchlist"),
                           options=[ft.dropdown.Option(k,v) for k,v in STATUS.items()])
        ep=ft.TextField(label="Watched",value=str((source.get("eps") or source.get("ep",0)) if source.get("status")=="watched" else source.get("ep",0)),expand=True,keyboard_type=ft.KeyboardType.NUMBER)
        count=ft.TextField(label="Total",value=str(source.get("eps",0)),expand=True,keyboard_type=ft.KeyboardType.NUMBER)
        rating=ft.Dropdown(label="Your rating",value=str(int(source.get("rating") or 0)),
                           options=[ft.dropdown.Option(str(i),str(i)+" / 10" if i else "Unrated") for i in range(11)])
        fav=ft.Checkbox(label="Favourite",value=bool(source.get("favorite")))
        notes=ft.TextField(label="Notes",value=source.get("notes",""),multiline=True,min_lines=2,max_lines=5)
        poster=ft.TextField(label="Poster URL (HTTPS)",value=source.get("poster",""))
        error=text("",12,PINK)
        error.visible=False
        for field in (title,status,ep,count,rating,notes,poster):
            field.dense=True
            field.text_size=14
            field.border_radius=12
            field.border_color="#494263"
            field.filled=True
            field.fill_color=PANEL
            field.content_padding=ft.padding.symmetric(horizontal=12,vertical=14)
        for dropdown in (status,rating):
            dropdown.width=max(220,(page.width or 360)-32)
            dropdown.menu_height=245
        def close_edit(e=None):
            if len(page.views)>1:
                page.views.pop()
                page.update()
        def invalid(reason):
            error.value=reason
            error.visible=True
            page.update()
        def update_count(e):
            if status.value=="watched" and count.value and count.value.isdigit() and int(count.value):
                ep.value=count.value
                page.update()
        status.on_change=count.on_change=update_count
        def save(e):
            try:
                n,total=int(ep.value or 0),int(count.value or 0)
                if owner is not lib or not title.value.strip() or min(n,total)<0 or (total and n>total and status.value!="watched"):
                    raise ValueError()
                if poster.value and not poster.value.startswith("https://") and poster.value!=source.get("poster"):
                    raise ValueError()
            except ValueError:
                invalid("Enter a title." if not title.value.strip() else "Use an HTTPS poster link." if poster.value and not poster.value.startswith("https://") else "Check watched and total episodes.")
                return
            if not existing and any(x["title"].casefold()==title.value.strip().casefold() for x in lib.items()):
                invalid("Already in your library.")
                return
            complete=status.value=="watched"
            if complete:
                n=total or max(n,aired_count(dict(source,title=title.value.strip())))
                if not n:
                    return invalid("Episode total unavailable. Enter the watched count.")
                if owner is not lib:
                    return
            now=int(time.time()*1000)
            history=list(source.get("history") or [])
            if n>source.get("ep",0):
                history.append({"at":now,"n":n-source.get("ep",0)})
            updated=dict(source,id=source.get("id") or uid(),title=title.value.strip(),ep=n,eps=total,
                         notes=notes.value,poster=poster.value,status=status.value,watched=complete,
                         favorite=fav.value,rating=int(rating.value),history=history,updated=now)
            if not existing:
                updated.pop("synopsis",None)
            if change(updated,source if existing else None):
                close_edit()
                if not existing:
                    note("Added to your library")
        def remove(e):
            def yes(e):
                if lib is owner and change(None,source):
                    page.close(confirm)
                    close_edit()
            confirm=ft.AlertDialog(title=text("Remove this title?",19,strong=True),content=text(source["title"]),
                    actions=[ft.TextButton("Cancel",on_click=lambda e:page.close(confirm)),button("Remove",yes)])
            page.open(confirm)
        title_bar=ft.Row([ft.IconButton(I.ARROW_BACK_ROUNDED,tooltip="Cancel",on_click=close_edit,icon_size=21),
                          ft.Text("Edit title" if existing else "Add anime",size=18,weight="bold",expand=True),
                          button("Save",save)],spacing=4)
        fields=[title,status,ft.Row([ep,count],spacing=10),rating,fav]
        if not item:
            def lookup(e):
                close_edit()
                open_search(title.value)
            title.on_submit=lookup
            fields.insert(1,ft.TextButton("Find details and cover",icon=I.SEARCH_ROUNDED,on_click=lookup))
        if existing:
            fields.extend([notes,poster,ft.TextButton("Remove from library",icon=I.DELETE_OUTLINE,
                                       style=ft.ButtonStyle(color=PINK),on_click=remove)])
        else:
            extra=ft.Column([notes,poster],spacing=14,visible=False)
            def toggle(e):
                extra.visible=not extra.visible
                page.update()
            fields.extend([ft.TextButton("Notes and poster",icon=I.EDIT_OUTLINED,on_click=toggle),extra])
        fields[0]=ft.Container(title,padding=ft.padding.only(top=9))
        form=ft.Column(fields,expand=True,spacing=15,scroll=ft.ScrollMode.AUTO,
                       horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        fields.append(ft.Container(height=8))
        page.views.append(ft.View("/edit",padding=0,bgcolor=BG,controls=[
            ft.SafeArea(ft.Container(ft.Column([title_bar,error,ft.Container(form,padding=ft.padding.only(left=6,right=6),expand=True)],spacing=6,expand=True),
                padding=ft.padding.symmetric(horizontal=10,vertical=4),expand=True),expand=True)]))
        page.on_view_pop=close_edit
        page.update()

    compact=False
    def layout_grid(e=None):
        width=max(220,(page.width or 360)-24)
        columns=max(2,min(8,int((width+8)/116)))
        cell=(width-8*(columns-1))/columns
        grid.runs_count=1 if compact else columns
        grid.child_aspect_ratio=width/72 if compact else cell/(cell*1.32+61)
        if e and grid in body.controls and active in (0,1):
            page.update()

    def details(a,known):
        if len(page.views)>1:
            return
        owner=lib
        key=(a.get("malId"),a["title"])
        content=ft.ListView(expand=True,spacing=12,padding=ft.padding.only(bottom=24))
        def close(e=None):
            if page.views[-1] is view:
                page.views.pop()
                page.update()
        def modify(e):
            if owner is not lib:
                return close()
            close()
            edit(a,known)
        def save_item(updated):
            if updated.get("status")=="watched" and not watched_count(updated):
                updated["ep"]=aired_count(updated)
                if not updated["ep"]:
                    note("Enter the episode count in Edit to complete this title.")
                    return
            if owner is not lib or page.views[-1] is not view:
                return
            if not known:
                if set(keys(a)) & set(index_library(lib.items())):
                    note("Already in your library")
                    return
                updated.pop("synopsis",None)
                updated.update(id=uid(),rating=0,history=[])
            updated["updated"]=int(time.time()*1000)
            if change(updated,a if known else None):
                close()
                if known:
                    details(updated,True)
                else:
                    note("Added to your library")
        def toggle(e):
            idx=e.control.data
            done=e.control.value
            updated=dict(a)
            if idx>=0:
                updated["seasons"]=[dict(x) for x in a["seasons"]]
                part=updated["seasons"][idx]
            else:
                part=updated
            if done and not part.get("eps"):
                part["ep"]=max(part.get("ep") or 0,aired_count(part))
                if not part["ep"]:
                    e.control.value=False
                    page.update()
                    note("Episode count unavailable. Try again online.")
                    return
            part.update(watched=done,status="watched" if done else "watchlist",
                        ep=(part.get("eps") or part.get("ep",0)) if done else 0)
            save_item(updated)
        def attach(part):
            name=part["name"].strip()
            if not name or set(keys(part)) & set(index_library(lib.items())):
                note("Enter a new season name")
                return
            season=dict(part,name=name,watched=False,status="watchlist",ep=0)
            save_item(dict(a,seasons=[*(a.get("seasons") or []),season]))
        def show_other(x):
            close()
            details(x,True)
        name=ft.TextField(hint_text="Season or sequel",dense=True,expand=True,text_size=14)
        def fill(info,loading=False):
            data={**a,**{k:v for k,v in info.items() if v}}
            mid=data.get("malId")
            aid=data.get("aniId")
            q=quote(a["title"],safe="")
            mal=f"https://myanimelist.net/anime/{mid}" if mid else "https://myanimelist.net/anime.php?q="+q
            ani=f"https://anilist.co/anime/{aid}" if aid else "https://anilist.co/search/anime?search="+q
            poster=a.get("poster") or data.get("poster") or ""
            meta=[text(a["title"],18,strong=True)]
            if data.get("japanese"):
                meta.append(text(data["japanese"],12,MUTED))
            if known:
                meta.append(text(STATUS.get(a.get("status"),"Watchlist")+"  ·  "+("★ "+str(a["rating"]) if a.get("rating") else "Unrated"),12,accent,True))
            line=[("★ "+str(data["score"])) if data.get("score") else "",str(data.get("year") or ""),
                  str(data.get("eps") or "—")+" ep",data.get("type") or ""]
            meta.append(text(" · ".join(filter(None,line)),12,MUTED))
            if data.get("studios"):
                meta.append(text(str(data["studios"]),12,MUTED))
            art=ft.Image(src=poster,width=95,height=140,fit=ft.ImageFit.COVER,error_content=ft.Icon(I.AUTO_AWESOME)) if poster.startswith("https://") else ft.Icon(I.AUTO_AWESOME,color=accent)
            rows=[ft.Row([ft.Container(art,width=95,height=140,border_radius=12,clip_behavior=ft.ClipBehavior.ANTI_ALIAS,bgcolor=PANEL),
                    ft.Column(meta,spacing=6,expand=True)],vertical_alignment=ft.CrossAxisAlignment.START)]
            tags=data.get("tags") or []
            if tags:
                rows.append(ft.Row([ft.Container(text(t,11,accent),bgcolor=PANEL,padding=7,border_radius=12) for t in tags],wrap=True,spacing=5,run_spacing=5))
            rows.append(ft.Row([ft.TextButton("MyAnimeList ↗",url=mal),ft.TextButton("AniList ↗",url=ani)],wrap=True))
            if not known:
                if mid and not compact:
                    def hide_title(e):
                        close()
                        if owner is lib:
                            dismiss(a)
                    rows.append(ft.TextButton("Not interested",on_click=hide_title))
                def add(done):
                    save_item(dict(a,status="watched" if done else "watchlist",watched=done,ep=(a.get("eps") or 0) if done else 0))
                rows.append(ft.Row([button("+ Watchlist",lambda e:add(False)),ft.TextButton("✓ Watched",on_click=lambda e:add(True))],wrap=True))
            rows.append(text(data.get("synopsis") or data.get("syn") or ("Loading synopsis…" if loading else "Synopsis unavailable. Try the catalogue links above."),14))
            if a.get("notes"):
                rows.extend([text("Your notes",13,accent,True),text(a["notes"])])
            similar=[x for x in lib.items() if x.get("id")!=a.get("id") and set(tags).intersection(x.get("tags") or [])]
            if similar:
                rows.extend([text("Similar by genre",14,accent,True),ft.Row([ft.TextButton(x["title"],on_click=lambda e,x=x:show_other(x)) for x in similar[:5]],scroll=ft.ScrollMode.AUTO)])
            if known:
                rows.append(text("Seasons & watch status",15,accent,True))
                for idx,part in enumerate([a,*(a.get("seasons") or [])]):
                    label="Main series" if not idx else part.get("name","Season")
                    rows.append(ft.Checkbox(label=label+" · "+str(part.get("eps") or "—")+" ep",
                        value=part.get("status")=="watched" or bool(part.get("watched")),data=idx-1,on_change=toggle))
                rows.append(ft.Row([name,button("Add",lambda e:attach({"name":name.value or ""}))]))
                existing=index_library(lib.items())
                related=[x for x in data.get("related",[]) if not set(keys(x)) & set(existing)]
                if related:
                    rows.append(text("Related anime & sequels",15,accent,True))
                    for x in related:
                        rows.append(ft.Row([ft.Text(x["name"]+" · "+x["relation"],size=13,expand=True),
                            ft.TextButton("+ Season",on_click=lambda e,x=x:attach(x))]))
            content.controls=rows
        header=ft.Row([ft.IconButton(I.ARROW_BACK_ROUNDED,on_click=close,tooltip="Back"),
                       ft.Text("Details",size=18,weight="bold",expand=True),button("Edit anime" if known else "Add & edit",modify)])
        view=ft.View("/details",padding=0,bgcolor=BG,controls=[ft.SafeArea(ft.Container(
            ft.Column([header,content],expand=True),padding=ft.padding.symmetric(horizontal=14,vertical=6),expand=True),expand=True)])
        fill(details_cache.get(key,{}),key not in details_cache)
        page.views.append(view)
        page.on_view_pop=close
        page.update()
        async def enrich():
            try:
                info=await asyncio.to_thread(rich_details,a)
            except Exception:
                info={}
            if page.views[-1] is view and owner is lib:
                if info:
                    if len(details_cache)>=50:
                        details_cache.pop(next(iter(details_cache)))
                    details_cache[key]=info
                fill(info)
                page.update()
        if key not in details_cache:
            page.run_task(enrich)

    def toggle_favourite(a):
        change(dict(a,favorite=not a.get("favorite"),updated=int(time.time()*1000)),a)

    def card(a,known=True):
        status=STATUS.get(a.get("status"),"Watchlist") if known else "+ Add"
        poster=a.get("poster") or ""
        blank=ft.Container(ft.Icon(I.AUTO_AWESOME,color=accent,size=23),bgcolor="#30284B",alignment=ft.alignment.center)
        art=ft.Image(src=poster,fit=ft.ImageFit.COVER,width=400,height=480,error_content=blank,cache_width=270) if poster.startswith("https://") else blank
        progress=(a.get("eps") or a.get("ep",0)) if a.get("status")=="watched" else a.get("ep",0)
        sub=f"{progress}/{a.get('eps') or '—'} ep" if known else f"{a.get('type') or 'TV'} · {a.get('eps') or '—'} ep"
        if a.get("rating"):
            sub+="  ★ "+str(a["rating"])
        if known and a.get("status")=="watched" and not a.get("eps"):
            sub=(f"{progress} ep watched" if progress else "Total unknown")+("  ★ "+str(a["rating"]) if a.get("rating") else "")
        missing=known and a.get("status")=="watched" and not progress
        if missing and episode_cache.get(a["id"]):
            sub=f'{episode_cache[a["id"]]} ep watched'+("  ★ "+str(a["rating"]) if a.get("rating") else "")
        progress_text=ft.Text((status+"  ·  " if known and compact else "")+sub,size=11,
                              color=accent if compact else MUTED,max_lines=1,overflow=ft.TextOverflow.ELLIPSIS)
        if missing and a["id"] not in episode_cache and (a.get("aniId") or a.get("malId")):
            episode_cache[a["id"]]=0
            page.run_task(resolve_episodes,a,progress_text)
        heart=ft.IconButton(I.FAVORITE if a.get("favorite") else I.FAVORITE_BORDER,
                            tooltip="Remove favourite" if a.get("favorite") else "Add to favourites",
                            icon_size=19,icon_color=PINK if a.get("favorite") else INK,bgcolor="#DA151328",
                            width=38,height=38,on_click=lambda e:toggle_favourite(a))
        title=ft.Text(a["title"],weight=ft.FontWeight.W_600,max_lines=2,
                      overflow=ft.TextOverflow.ELLIPSIS,color=INK,size=12)
        if compact:
            return ft.Container(ft.Row([
                ft.Container(art,width=49,height=66,border_radius=7,clip_behavior=ft.ClipBehavior.ANTI_ALIAS),
                ft.Column([title,progress_text],expand=True,spacing=3,alignment=ft.MainAxisAlignment.CENTER),
                heart if known else ft.Icon(I.ADD_ROUNDED,color=accent,size=19)
            ],spacing=10),padding=ft.padding.only(left=3,right=9),border_radius=10,bgcolor=PANEL,
                on_click=lambda e:details(a,known),ink=True)
        badge=ft.Container(text(status,10,accent,True),bgcolor="#F0151328",padding=ft.padding.symmetric(horizontal=6,vertical=3),
                           border_radius=6,left=5,bottom=5)
        cover=ft.Stack([ft.Container(art,left=0,right=0,top=0,bottom=0),badge],expand=True)
        if known:
            cover.controls.append(ft.Container(heart,right=3,top=3))
        else:
            cover.controls.append(ft.Container(ft.IconButton(I.REMOVE_CIRCLE_OUTLINE,
                tooltip="Not interested",icon_size=18,icon_color=INK,bgcolor="#DA151328",
                width=38,height=38,on_click=lambda e:dismiss(a)),right=3,top=3))
        caption=ft.Container(ft.Column([ft.Container(title,expand=True),progress_text],spacing=1),padding=ft.padding.symmetric(horizontal=7,vertical=5),height=61)
        return ft.Container(ft.Column([cover,caption],spacing=0),border_radius=12,clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                            bgcolor=PANEL,on_click=lambda e:details(a,known),ink=True)

    def more(e=None):
        start=len(grid.controls)
        if e and (e.pixels<e.max_scroll_extent-650 or start>=len(visible_items)):
            return
        grid.controls.extend(card(a,known) for a,known in visible_items[start:start+36])
        if e:
            page.update()

    def browse(reset=False):
        nonlocal compact
        items=lib.items()
        key=(query.value or "").strip().casefold()
        if active==1:
            fresh=suggestions(results,items,False,order="Relevance") if key else suggestions(results,items,hide,genre,order,relations,links)
            if not key:
                ids=hidden()[1]
                fresh=[a for a in fresh if a.get("malId") not in ids]
            visible_items[:]=[(a,False) for a in fresh]
            unknown=hide and not key and any(a.get("malId") not in relations for a in results)
            summary.value=(f"{len(fresh)} new · Unverified titles hidden. Tap to retry." if unknown
                           else f"{len(fresh)} new · Excludes your library and saved seasons")
            summary_link.on_click=retry_relations if unknown else None
        else:
            visible_items[:]=[(x,True) for x in items if (state=="all" or (state=="fav" and x.get("favorite")) or x.get("status","watchlist")==state)
                   and key in (x["title"]+" "+str(x.get("japanese") or "")+" "+" ".join(x.get("tags") or [])).casefold()]
            if library_order!="List order":
                visible_items.sort(key=lambda pair:library_key(pair[0],library_order))
                if library_order=="Z–A":
                    visible_items.reverse()
        compact=bool(key)
        layout_grid()
        paging=active==1 and not key and next_page is not None
        pending=loading==generation
        footer=ft.TextButton("Loading…" if pending else "Load more recommendations",
                             disabled=pending,on_click=next_batch)
        if visible_items:
            limit=36 if reset else max(36,len(grid.controls))
            grid.controls=[card(a,k) for a,k in visible_items[:limit]]
            body.controls=[grid,footer] if paging else [grid]
        else:
            grid.controls.clear()
            empty="No matches" if key else "Nothing here yet" if items else "Start your collection"
            actions=[text("No new matches" if active else empty,16,strong=True)]
            if paging:
                actions.append(footer)
            if active and key:
                actions.append(button("Search library",lambda e:library_search(query.value)))
            if active==0 and key:
                actions.append(button("Search online",lambda e:open_search(query.value),I.SEARCH_ROUNDED))
            actions.append(ft.TextButton("Add manually",on_click=lambda e:edit()))
            body.controls=[ft.ListView(actions,expand=True,spacing=6)]
        page.update()
        if reset and visible_items:
            grid.scroll_to(offset=0,duration=0)

    def library_search(value):
        nonlocal state
        state="all"
        searches[0]=value
        switch_to(0)

    async def retry_relations(e):
        ticket=generation
        missing=[a for a in feed if a.get("malId") not in relations]
        found={}
        flags=await asyncio.to_thread(sequel_flags,missing,found)
        if ticket==generation and active==1 and not (query.value or "").strip():
            relations.update(flags)
            links.update(found)
            browse()

    async def next_batch(e):
        if active==1 and not (query.value or "").strip() and next_page and loading!=generation:
            await search(generation,"",False,True)

    def filter_click(e):
        nonlocal hide,genre,order,last_result
        val=e.control.data
        if val=="sequel":
            hide=not hide
        elif val in ("Top rated","Newest"):
            order=val
        else:
            genre=val
        render()
        if visible_items:
            grid.scroll_to(offset=0,duration=0)

    def open_search(value):
        searches[1]=(value or "").strip()
        switch_to(1)

    async def search(ticket,q,delay,append=False):
        nonlocal results,last_result,next_page,loading,provider
        if delay:
            await asyncio.sleep(.42 if active else .12)
        if ticket!=generation or active>1:
            return
        if not active:
            browse(True)
            return
        if not q:
            if (not next_page or next_page>1) and not append:
                results=feed
                last_result=None
                browse(True)
                return
            if loading==ticket:
                return
            loading=ticket
            if append:
                browse()
            else:
                body.controls=[ft.ProgressBar(color=accent),text("Finding recommendations…",12,MUTED)]
                page.update()
            number=next_page
            try:
                rows,flags,found,has_more=await asyncio.to_thread(provider,number)
            except Exception:
                if ticket==generation:
                    loading=None
                    if append:
                        browse()
                        note("Could not load more. Tap again to retry.")
                    else:
                        body.controls=[button("Retry recommendations",submit)]
                        page.update()
                return
            if ticket!=generation:
                return
            loading=None
            relations.update(flags)
            links.update(found)
            if number==1 and rows and "aniId" not in rows[0]:
                provider=fallback_page
            seen={a["malId"] for a in feed}
            feed.extend(a for a in rows if a["malId"] not in seen)
            next_page=number+1 if has_more else None
            results=feed
            last_result=None
            browse(not append)
            return
        key=q.casefold()
        if key not in cache:
            body.controls=[ft.ProgressBar(color=accent),text("Searching the catalogue…",12,MUTED)]
            page.update()
            try:
                records=await asyncio.to_thread(catalogue,q)
            except Exception:
                if ticket==generation:
                    body.controls=[ft.ListView([text("Could not reach the catalogue."),button("Retry",submit),
                                   ft.TextButton("Add manually",on_click=lambda e:edit())],expand=True)]
                    page.update()
                return
            if ticket!=generation:
                return
            if len(cache)>=20:
                cache.pop(next(iter(cache)))
            cache[key]=records
        results=cache[key]
        last_result=key
        browse(True)

    def schedule(delay=False):
        nonlocal generation
        generation+=1
        searches[active]=query.value or ""
        if active:
            filters.visible=summary_link.visible=not searches[1].strip()
            if filters.visible:
                summary.value="Finding titles outside your library…"
        clear.visible=bool(query.value)
        page.update()
        page.run_task(search,generation,searches[active].strip(),delay)

    async def typed(e):
        if active in (0,1):
            schedule(True)

    async def submit(e):
        if active in (0,1):
            schedule()

    async def clear_search(e):
        query.value=""
        schedule()

    clear.on_click=clear_search
    query.on_change=typed
    query.on_submit=submit
    grid.on_scroll=more
    layout_grid()
    page.on_resized=layout_grid

    async def sync(e=None):
        nonlocal busy,message
        if busy or not cloud:
            return
        busy=True
        current=lib
        before=current.raw
        try:
            await asyncio.to_thread(current.sync,cloud)
            message="Synced · "+time.strftime("%H:%M")
        except httpx.HTTPStatusError as err:
            if err.response.status_code==401 and session.exists():
                try:
                    replacement=await asyncio.to_thread(restore)
                    if replacement.owner!=current.owner:
                        raise PermissionError()
                    cloud.http.close()
                    cloud.http=replacement.http
                    await asyncio.to_thread(current.sync,cloud)
                    message="Synced · "+time.strftime("%H:%M")
                except Exception:
                    message="Reconnect Google"
            else:
                message="Reconnect Google" if err.response.status_code in (401,403) else "Sync paused · retrying"
        except Exception:
            message="Sync paused · retrying"
        finally:
            busy=False
        if current is lib:
            counter.value=message
            if before!=lib.raw or active==3:
                render()
            else:
                page.update()

    def restore():
        saved=session.read_bytes()
        if mobile:
            owner=saved.decode()
            token=android_token(False)
        else:
            owner,refresh=json.loads(protect(saved,True))
            token=renew(refresh)
        drive=Drive(token)
        if drive.owner!=owner:
            drive.http.close()
            raise PermissionError()
        return drive

    async def login(e):
        nonlocal busy,message,lib,cloud
        if busy:
            return
        busy=True
        counter.value="Waiting for Google…"
        page.update()
        try:
            refresh=None
            if e is None:
                drive=await asyncio.to_thread(restore)
            else:
                if mobile:
                    token=await asyncio.to_thread(android_token)
                else:
                    token,refresh=await asyncio.to_thread(desktop_token,page.launch_url)
                drive=await asyncio.to_thread(Drive,token)
            if cloud and drive.owner!=lib.owner:
                raise ValueError()
            if e is not None:
                if remember.value and (mobile or refresh):
                    saved=drive.owner.encode() if mobile else protect(json.dumps([drive.owner,refresh]).encode())
                    temp=session.with_suffix(".tmp")
                    temp.write_bytes(saved)
                    temp.replace(session)
                else:
                    session.unlink(missing_ok=True)
            if not cloud:
                lib=Library(folder,drive.owner)
            else:
                cloud.http.close()
            cloud=drive
            message="Connecting to Drive…"
        except Exception:
            note("Google sign-in did not finish. Check your connection and account.")
        finally:
            busy=False
            render()
        await sync()

    def logout(e):
        nonlocal lib,cloud,message
        if busy:
            return note("Wait for the current sync to finish.")
        session.unlink(missing_ok=True)
        cloud.http.close()
        lib.db.close()
        lib,cloud,message=guest,None,"Guest · On this device"
        render()

    def merge(records):
        try:
            total=lib.merge(records)
            render()
            note(f"Added {total} titles. Existing titles kept.")
            if cloud:
                page.run_task(sync)
        except Exception:
            note("Could not merge. Check your Anime Archive JSON.")

    def imported(e):
        if e.files:
            try:
                merge(json.loads(Path(e.files[0].path).read_text(encoding="utf-8-sig")))
            except Exception:
                note("Could not open the selected file.")

    def exported(e):
        if e.path:
            try:
                Path(e.path).write_text(json.dumps(lib.items(),ensure_ascii=False),encoding="utf8")
                note("Export complete")
            except Exception:
                note("Export failed")
    picker=ft.FilePicker(on_result=imported)
    saver=ft.FilePicker(on_result=exported)
    page.overlay.extend([picker,saver])
    def export(e):
        if mobile:
            page.set_clipboard(json.dumps(lib.items(),ensure_ascii=False))
            note("Library JSON copied. Paste it into a private file.")
        else:
            saver.save_file(file_name="anime-archive.json")

    def sort_library(e):
        nonlocal library_order
        library_order=e.control.data
        browse(True)

    def render():
        nonlocal state,accent
        items=lib.items()
        counter.value=message
        heading=["Library","Discover","Statistics","Profile"][active]
        top=[text(heading,20,strong=True),counter]
        if active==1:
            top[0]=ft.Column([text("DISCOVER",10,accent,True),text("Find your next anime",16,strong=True)],tight=True,spacing=1)
        if active==0:
            top.append(ft.PopupMenuButton(icon=I.SORT_ROUNDED,tooltip="Sort library",items=[
                ft.PopupMenuItem(text=k,data=k,on_click=sort_library)
                for k in ["List order","A–Z","Z–A","Rating high to low","Rating low to high"]]))
        if active<2:
            top.append(ft.IconButton(I.ADD_ROUNDED,icon_color=BG,bgcolor=accent,icon_size=21,
                tooltip="Add anime",on_click=lambda e:edit(),width=40,height=40))
        panel.controls=[ft.Row(top,spacing=8,height=44)]
        nav.controls=[]
        for idx,(label,icon) in enumerate([("Library",I.VIDEO_LIBRARY_OUTLINED),("Discover",I.EXPLORE_OUTLINED),
                                            ("Stats",I.BAR_CHART_ROUNDED),("Profile",I.PERSON_OUTLINE)]):
            color=accent if active==idx else MUTED
            nav.controls.append(ft.Container(ft.Column([ft.Icon(icon,size=19,color=color),text(label,10,color,active==idx)],
                spacing=2,tight=True,horizontal_alignment=ft.CrossAxisAlignment.CENTER),height=52,expand=True,
                alignment=ft.alignment.center,on_click=lambda e,i=idx:switch_to(i)))
        if active in (0,1):
            query.hint_text="Search online" if active else "Search titles or genres"
            clear.visible=bool(query.value)
            panel.controls.append(ft.Row([query,clear],spacing=0))
            if active==0:
                def choose(e):
                    nonlocal state
                    state=e.control.data
                    render()
                    if visible_items:
                        grid.scroll_to(offset=0,duration=0)
                panel.controls.append(ft.Row([ft.Container(text(name,12,BG if state==k else INK,state==k),
                      padding=ft.padding.symmetric(horizontal=11,vertical=8),border_radius=18,
                      bgcolor=accent if state==k else PANEL,data=k,on_click=choose)
                      for k,name in {"all":f"All · {len(items)}","fav":"♥ Favourites",**STATUS}.items()],spacing=6,scroll=ft.ScrollMode.AUTO))
            if active:
                options=[("sequel","Hide sequels",hide),("Newest" if order=="Top rated" else "Top rated",order+" ⇅",False)]
                options.extend((g,g,g==genre) for g in ["Any genre","Action","Adventure","Comedy","Drama","Fantasy","Romance","Sci-Fi","Mystery","Sports","Supernatural","Slice of Life","Horror"])
                filters.controls=[
                    ft.Container(text(("✓ " if selected else "")+name,11,BG if selected else INK),data=k,
                        bgcolor=accent if selected else PANEL,padding=8,border_radius=12,on_click=filter_click)
                    for k,name,selected in options]
                filters.visible=summary_link.visible=not (query.value or "").strip()
                panel.controls.extend([summary_link,filters])
            panel.controls.append(body)
            if active and (last_result!=((query.value or "").strip().casefold() or None) or (not (query.value or "").strip() and next_page==1)):
                schedule()
            else:
                browse()
            return
        if active==2:
            scores=[float(a["rating"]) for a in items if a.get("rating")]
            total=sum(watched_count(a)+sum(watched_count(s) for s in a.get("seasons") or []) for a in items)
            stats=[box(ft.Row([ft.Column([text(n,24,accent,True),text(k,12,MUTED)],expand=True)
                   for k,n in [("Titles",len(items)),("Episodes",total),("Avg rating",round(sum(scores)/len(scores),1) if scores else "—")]]))]
            for k,label in STATUS.items():
                count=sum(a.get("status","watchlist")==k for a in items)
                stats.extend([text(f"{label}   ·   {count}",14,INK,True),ft.ProgressBar(value=count/max(1,len(items)),color=accent,bgcolor=PANEL,height=8)])
            panel.controls.append(ft.ListView(stats,expand=True,spacing=16))
        else:
            def theme(e):
                nonlocal accent
                accent=ACCENTS[e.control.data]
                theme_file.write_text(e.control.data)
                render()
            actions=[button("Sync now",sync,I.SYNC),ft.TextButton("Reconnect",on_click=login),ft.TextButton("Sign out",on_click=logout)] if cloud else [button("Sign in with Google",login,I.CLOUD_OUTLINED)]
            if cloud and guest.items():
                actions.append(ft.TextButton("Copy guest library to Drive",on_click=lambda e:merge(guest.items())))
            panel.controls.append(ft.ListView([
                box(ft.Column([text("Google Drive",19,strong=True),text(message,13,accent),
                  text("Your library syncs directly to your own private Drive app storage. We request an account ID and access to this app’s data only. Guest titles stay separate. Local copies remain on this device.",14,MUTED),
                  remember if not cloud else text("Private app storage",12,MUTED),ft.Row(actions,wrap=True)])),
                box(ft.Column([text("Library tools",18,strong=True),text("Import adds missing titles only. Exports include private notes.",13,MUTED),
                     ft.Row([ft.TextButton("Import JSON",on_click=lambda e:picker.pick_files(allow_multiple=False)),
                             ft.TextButton("Copy JSON" if mobile else "Export JSON",on_click=export)],wrap=True)])),
                box(ft.Column([text("Accent",18,strong=True),ft.Row([ft.TextButton(k,data=k,on_click=theme,style=ft.ButtonStyle(color=v)) for k,v in ACCENTS.items()],wrap=True)])),
                ft.TextButton("Open Anime Archive on the web",on_click=lambda e:page.launch_url("https://marsh-bambusha.github.io/anime-archive/"))
                ],expand=True,spacing=14))
        page.update()

    def switch_to(index):
        nonlocal active,generation
        generation+=1
        active=index
        query.value=searches[index] if index<2 else ""
        grid.controls.clear()
        render()
        if active<2 and grid in body.controls and grid.controls:
            grid.scroll_to(offset=0,duration=0)

    page.bottom_appbar=ft.BottomAppBar(content=nav,bgcolor=PANEL,padding=0,elevation=0)
    page.add(ft.SafeArea(ft.Column([
        ft.Container(panel,padding=ft.padding.only(left=12,right=12,top=4),expand=True),
        ],expand=True,spacing=0),expand=True,bottom=False))
    render()
    if os.environ.get("AA_SMOKE") and not mobile:
        (folder/"ready.txt").write_text("Library rendered")
        await asyncio.sleep(0.3)
        page.window.destroy()
        return
    if session.exists():
        await login(None)
    async def periodic():
        while True:
            await asyncio.sleep(45)
            await sync()
    page.run_task(periodic)


if __name__=="__main__":
    if os.getenv("AA_SMOKE"):
        import logging
        logging.basicConfig(filename=str(Path(os.environ["AA_DATA"]).parent/"smoke.log"),level=logging.ERROR)
    ft.app(target=main)
