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
        ep=ft.TextField(label="Watched",value=str(source.get("ep",0)),expand=True,keyboard_type=ft.KeyboardType.NUMBER)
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
        def save(e):
            try:
                n,total=int(ep.value or 0),int(count.value or 0)
                if owner is not lib or not title.value.strip() or min(n,total)<0 or (total and n>total):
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

    def card(a,known=True):
        status=STATUS.get(a.get("status"),"Watchlist") if known else "+ Add"
        poster=a.get("poster") or ""
        blank=ft.Container(ft.Icon(I.AUTO_AWESOME,color=accent,size=23),bgcolor="#30284B",alignment=ft.alignment.center)
        art=ft.Image(src=poster,fit=ft.ImageFit.COVER,width=400,height=480,error_content=blank,cache_width=270) if poster.startswith("https://") else blank
        sub=f"{a.get('ep',0)}/{a.get('eps') or '—'} ep" if known else f"{a.get('type') or 'TV'} · {a.get('eps') or '—'} ep"
        if a.get("rating"):
            sub+="  ★ "+str(a["rating"])
        title=ft.Text(("♥ " if a.get("favorite") else "")+a["title"],weight=ft.FontWeight.W_600,max_lines=2,
                      overflow=ft.TextOverflow.ELLIPSIS,color=INK,size=12)
        if compact:
            return ft.Container(ft.Row([
                ft.Container(art,width=49,height=66,border_radius=7,clip_behavior=ft.ClipBehavior.ANTI_ALIAS),
                ft.Column([title,ft.Text((status+"  ·  " if known else "")+sub,size=11,color=accent,max_lines=1,
                          overflow=ft.TextOverflow.ELLIPSIS)],expand=True,spacing=3,alignment=ft.MainAxisAlignment.CENTER),
                ft.Icon(I.CHEVRON_RIGHT if known else I.ADD_ROUNDED,color=accent,size=19)
            ],spacing=10),padding=ft.padding.only(left=3,right=9),border_radius=10,bgcolor=PANEL,
                on_click=lambda e:edit(a,known),ink=True)
        badge=ft.Container(text(status,10,accent,True),bgcolor="#F0151328",padding=ft.padding.symmetric(horizontal=6,vertical=3),
                           border_radius=6,left=5,bottom=5)
        cover=ft.Stack([ft.Container(art,left=0,right=0,top=0,bottom=0),badge],expand=True)
        details=ft.Container(ft.Column([ft.Container(title,expand=True),ft.Text(sub,size=11,color=MUTED,max_lines=1,
                             overflow=ft.TextOverflow.ELLIPSIS)],spacing=1),padding=ft.padding.symmetric(horizontal=7,vertical=5),height=61)
        return ft.Container(ft.Column([cover,details],spacing=0),border_radius=12,clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                            bgcolor=PANEL,on_click=lambda e:edit(a,known),ink=True)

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
            titles={a["title"].casefold():a for a in items}
            ids={a["malId"]:a for a in items if a.get("malId")}
            visible_items.clear()
            for a in results:
                match=ids.get(a.get("malId")) or titles.get(a["title"].casefold())
                visible_items.append((match or a,bool(match)))
        else:
            visible_items[:]=[(x,True) for x in items if (state=="all" or (state=="fav" and x.get("favorite")) or x.get("status","watchlist")==state)
                   and key in (x["title"]+" "+str(x.get("japanese") or "")+" "+" ".join(x.get("tags") or [])).casefold()]
        compact=bool(key)
        layout_grid()
        if visible_items:
            limit=36 if reset else max(36,len(grid.controls))
            grid.controls=[card(a,k) for a,k in visible_items[:limit]]
            body.controls=[grid]
        else:
            empty="No matches" if key else "Nothing here yet" if items else "Start your collection"
            actions=[text(empty,16,strong=True)]
            if active==0 and key:
                actions.append(button("Search online",lambda e:open_search(query.value),I.SEARCH_ROUNDED))
            actions.append(ft.TextButton("Add manually",on_click=lambda e:edit()))
            body.controls=[ft.ListView(actions,expand=True,spacing=6)]
        page.update()
        if reset and visible_items:
            grid.scroll_to(offset=0,duration=0)

    def open_search(value):
        searches[1]=(value or "").strip()
        switch_to(1)

    async def search(ticket,q,delay):
        nonlocal results,last_result
        if delay:
            await asyncio.sleep(.42 if active else .12)
        if ticket!=generation or active>1:
            return
        if not active:
            browse(True)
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

    def render():
        nonlocal state,accent
        items=lib.items()
        counter.value=message
        heading=["Library","Discover","Statistics","Profile"][active]
        top=[text(heading,20,strong=True),counter]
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
            panel.controls.append(body)
            if active and last_result!=(query.value or "").strip().casefold():
                schedule()
            else:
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
