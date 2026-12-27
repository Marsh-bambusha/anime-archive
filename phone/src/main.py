import os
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


def catalogue(query):
    path = "anime" if query else "top/anime"
    params = {"limit":20,"sfw":"true"}
    if query:
        params["q"]=query
    for base in ("https://api.tenrai.org/v1/", "https://api.jikan.moe/v4/"):
        try:
            payload=httpx.get(base+path,params=params,timeout=8).raise_for_status().json()
            if isinstance(payload.get("data"),list):
                break
        except (httpx.HTTPError,ValueError):
            pass
    else:
        raise ConnectionError("Catalogue unavailable")
    return [dict(title=x.get("title_english") or x["title"],malId=x["mal_id"],
                 japanese=x.get("title_japanese") or "",type=x.get("type") or "TV",
                 poster=x["images"]["jpg"].get("image_url") or "",eps=x.get("episodes") or 0,
                 tags=[g["name"] for g in x.get("genres",[])]) for x in payload["data"]]


async def main(page: ft.Page):
    page.title = "Anime Archive"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor=BG
    page.padding=0
    page.fonts={}
    page.theme=ft.Theme(color_scheme_seed=ACCENTS["Sakura"],use_material3=True)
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
    offset=0
    counter=ft.Text(color=MUTED,size=12)
    panel=ft.Column(expand=True,spacing=14)
    body=ft.Column(expand=True,spacing=12)
    query=ft.TextField(hint_text="Search your collection",prefix_icon=I.SEARCH_ROUNDED,border_radius=16,
                       bgcolor=PANEL,border_color="#383452",expand=True,dense=True)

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
        source=item or {}
        owner=lib
        title=ft.TextField(label="Title",value=source.get("title",""),autofocus=not item)
        status=ft.Dropdown(label="Status",value=source.get("status","watchlist"),
                           options=[ft.dropdown.Option(k,v) for k,v in STATUS.items()])
        ep=ft.TextField(label="Watched",value=str(source.get("ep",0)),expand=True,keyboard_type=ft.KeyboardType.NUMBER)
        count=ft.TextField(label="Total",value=str(source.get("eps",0)),expand=True,keyboard_type=ft.KeyboardType.NUMBER)
        rating=ft.Dropdown(label="Your rating",value=str(int(source.get("rating") or 0)),
                           options=[ft.dropdown.Option(str(i),str(i)+" / 10" if i else "Unrated") for i in range(11)])
        fav=ft.Checkbox(label="Favourite",value=bool(source.get("favorite")))
        notes=ft.TextField(label="Notes",value=source.get("notes",""),multiline=True,min_lines=2,max_lines=5)
        poster=ft.TextField(label="Poster URL (HTTPS)",value=source.get("poster",""))
        error=text("",12,PINK)
        def save(e):
            try:
                n,total=int(ep.value or 0),int(count.value or 0)
                if owner is not lib or not title.value.strip() or min(n,total)<0 or (total and n>total):
                    raise ValueError()
                if poster.value and not poster.value.startswith("https://") and poster.value!=source.get("poster"):
                    raise ValueError()
            except ValueError:
                error.value="Check the title, episode counts and poster URL."
                page.update()
                return
            if not existing and any(x["title"].casefold()==title.value.strip().casefold() for x in lib.items()):
                error.value="Already in your library."
                page.update()
                return
            complete=status.value=="watched"
            if complete and total:
                n=total
            now=int(time.time()*1000)
            history=list(source.get("history") or [])
            if n>source.get("ep",0):
                history.append({"at":now,"n":n-source.get("ep",0)})
            updated=dict(source,id=source.get("id") or uid(),title=title.value.strip(),ep=n,eps=total,
                         notes=notes.value,poster=poster.value,status=status.value,watched=complete,
                         favorite=fav.value,rating=int(rating.value),history=history,updated=now)
            if change(updated,source if existing else None):
                page.close(dialog)
                if not existing:
                    note("Added to your library")
        def remove(e):
            def yes(e):
                if lib is owner and change(None,source):
                    page.close(confirm)
                    page.close(dialog)
            confirm=ft.AlertDialog(title=text("Remove this title?",19,strong=True),content=text(source["title"]),
                    actions=[ft.TextButton("Cancel",on_click=lambda e:page.close(confirm)),button("Remove",yes)])
            page.open(confirm)
        fields=[title,status,ft.Row([ep,count]),rating,fav,notes,poster,error]
        dialog=ft.AlertDialog(bgcolor=PANEL,title=text("Edit title" if existing else "Add anime",21,strong=True),
                 content=ft.Column(fields,width=395,tight=True,scroll=ft.ScrollMode.AUTO),
                 actions=([ft.IconButton(I.DELETE_OUTLINE,on_click=remove,icon_color=PINK)] if existing else [])+
                 [ft.TextButton("Cancel",on_click=lambda e:page.close(dialog)),button("Save",save)])
        page.open(dialog)

    def card(a):
        known=active!=1
        status=STATUS.get(a.get("status"),"Watchlist") if known else "Add to library"
        poster=a.get("poster") or ""
        blank=ft.Container(ft.Icon(I.AUTO_AWESOME,color=accent,size=36),bgcolor="#30284B",alignment=ft.alignment.center,expand=True)
        art=ft.Image(src=poster,fit=ft.ImageFit.COVER,width=500,height=500,error_content=blank,cache_width=360) if poster.startswith("https://") else blank
        sub=f"{a.get('ep',0)} / {a.get('eps') or '—'} ep"
        if a.get("rating"):
            sub+="   ★ "+str(a["rating"])
        title=ft.Text(("♥  " if a.get("favorite") else "")+a["title"],weight="bold",max_lines=2,
                      overflow=ft.TextOverflow.ELLIPSIS,color=INK,size=14)
        badge=ft.Container(text(status,11,accent,True),bgcolor="#ED151328",padding=7,border_radius=10,left=8,bottom=8)
        cover=ft.Stack([ft.Container(art,left=0,right=0,top=0,bottom=0),badge],expand=True)
        details=ft.Container(ft.Column([title,text(sub,12,MUTED)],spacing=3),padding=10,height=84)
        return ft.Container(ft.Column([cover,details],spacing=0),border_radius=16,clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                            bgcolor=PANEL,on_click=lambda e:edit(a,known),ink=True)

    def browse(e=None):
        nonlocal offset
        if e:
            offset=0
        items=lib.items()
        if active==1:
            found=results
        else:
            key=query.value.strip().casefold() if query.value else ""
            found=[x for x in items if (state=="all" or (state=="fav" and x.get("favorite")) or x.get("status","watchlist")==state)
                   and key in (x["title"]+" "+str(x.get("japanese",""))+" "+" ".join(x.get("tags") or [])).casefold()]
        if offset>=len(found):
            offset=0
        if found:
            grid=ft.GridView(expand=True,max_extent=210,child_aspect_ratio=.58,spacing=12,run_spacing=12,
                             controls=[card(a) for a in found[offset:offset+48]])
            body.controls=[grid]
            if len(found)>48:
                def move(n):
                    nonlocal offset
                    offset+=n
                    browse()
                body.controls.append(ft.Row([ft.IconButton(I.CHEVRON_LEFT,disabled=offset==0,on_click=lambda e:move(-48)),
                    text(f"{offset+1}–{min(offset+48,len(found))} of {len(found)}",13,MUTED),
                    ft.IconButton(I.CHEVRON_RIGHT,disabled=offset+48>=len(found),on_click=lambda e:move(48))],
                    alignment=ft.MainAxisAlignment.CENTER))
        else:
            empty="Search the catalogue" if active==1 else "No matches" if items else "Start your collection"
            body.controls=[ft.Container(ft.Column([ft.Icon(I.AUTO_AWESOME,size=50,color=accent),text(empty,22,strong=True),
                   text("Try another search or add a title by hand.",13,MUTED),button("Add anime",lambda e:edit(),I.ADD)],
                   horizontal_alignment=ft.CrossAxisAlignment.CENTER,tight=True),alignment=ft.alignment.center,expand=True)]
        page.update()

    async def discover(e=None):
        nonlocal results
        q=query.value or ""
        body.controls=[ft.ProgressBar(color=accent),text("Searching the catalogue…",13,MUTED)]
        page.update()
        try:
            records=await asyncio.to_thread(catalogue,q)
            if active==1 and q==(query.value or ""):
                results=records
                browse()
        except Exception:
            if active==1:
                body.controls=[text("Catalogue unavailable. Check your connection."),button("Retry",discover)]
                page.update()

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

    def render():
        nonlocal state,accent
        items=lib.items()
        counter.value=message
        heading=["Your library","Discover","Statistics","Your space"][active]
        panel.controls=[ft.Row([text(heading,25,strong=True),ft.Container(expand=True),
                               button("Add",lambda e:edit(),I.ADD)])]
        if active in (0,1):
            query.hint_text="Find anime online" if active else "Search titles and genres"
            query.on_change=None if active else browse
            query.on_submit=discover if active else browse
            panel.controls.append(ft.Row([query]+([ft.IconButton(I.SEARCH,on_click=discover)] if active else [])))
            if active==0:
                def choose(e):
                    nonlocal state,offset
                    state=e.control.data
                    offset=0
                    render()
                panel.controls.append(ft.Row([ft.TextButton(name,data=k,on_click=choose,
                      style=ft.ButtonStyle(bgcolor=accent if state==k else PANEL,color=BG if state==k else INK))
                      for k,name in {"all":f"All · {len(items)}","fav":"♥ Favourites",**STATUS}.items()],scroll=ft.ScrollMode.AUTO))
            panel.controls.append(body)
            browse()
            return
        if active==2:
            scores=[float(a["rating"]) for a in items if a.get("rating")]
            total=sum(int(a.get("ep") or 0)+sum(int(s.get("ep") or 0) for s in a.get("seasons") or []) for a in items)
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

    def switch(e):
        nonlocal active,offset
        active=e.control.selected_index
        offset=0
        query.value=""
        render()
        if active==1 and not results:
            page.run_task(discover)

    page.navigation_bar=ft.NavigationBar(bgcolor=PANEL,indicator_color="#503A6C",selected_index=0,on_change=switch,
        destinations=[ft.NavigationBarDestination(icon=icon,label=name) for name,icon in [
            ("Library",I.VIDEO_LIBRARY_OUTLINED),("Discover",I.EXPLORE_OUTLINED),("Stats",I.BAR_CHART_ROUNDED),("Profile",I.PERSON_OUTLINE)]])
    header=ft.Row([ft.Icon(I.AUTO_AWESOME,color=PINK),text("ANIME ARCHIVE",13,INK,True),ft.Container(expand=True),counter])
    page.add(ft.SafeArea(ft.Container(ft.Column([header,panel],expand=True,spacing=18),padding=18,expand=True),expand=True))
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
