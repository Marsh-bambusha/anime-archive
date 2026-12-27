from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
 b=p.chromium.launch(channel='msedge',headless=True)
 page=b.new_page()
 page.on("pageerror", lambda e:print("error",str(e)[:100]))
 uploads=[]
 def route(r):
  u=r.request.url
  if u=='http://tauri.localhost/':return r.fulfill(path='website/index.html')
  if 'userinfo' in u:return r.fulfill(json={'sub':'demo'})
  if '/upload/' in u:
   uploads.append(r.request.post_data)
   return r.fulfill(json={'id':'new'})
  if 'alt=media' in u:return r.fulfill(json={'schema':1,'writer':'web','owner':'demo','rows':[['a',1,{'id':'a','title':'Example Title'}]]})
  if 'spaces=' in u:return r.fulfill(json={'files':[{'id':'a','version':'1'}]})
  r.abort()
 page.route('**/*',route)
 page.add_init_script("window.__TAURI__={core:{invoke:async(cmd,args)=>{if(cmd==='save_session')sessionStorage.setItem('saved',args.sub);if(cmd==='forget_session')sessionStorage.removeItem('saved');if(cmd==='resume_session'&&args.sub!==sessionStorage.saved)throw Error();return {access_token:'test',expires_in:3600,cached:cmd==='resume_session'}}}}")
 page.goto('http://tauri.localhost/')
 page.set_default_timeout(4000)
 page.click('#googleProfile')
 page.click('#googleSlot')
 page.wait_for_timeout(900)
 print(page.locator('#profileStatus').inner_text())
 assert 'Synced' in page.locator('#profileStatus').inner_text()
 assert not uploads
 page.evaluate("()=>{anime[0].rating=9;driveSave(anime)}")
 page.click('#driveSync')
 page.wait_for_timeout(1200)
 assert uploads and 'Example Title' in uploads[0] and '"rating":9' in uploads[0]
 print('Website to desktop download and desktop rating upload OK')
 page.reload()
 page.wait_for_function("document.getElementById('profileStatus').textContent.includes('Synced')")
 page.click('#googleProfile')
 page.click('#logoutGoogle')
 page.wait_for_timeout(500)
 assert page.evaluate("!sessionStorage.saved&&!localStorage.animeArchiveRememberedSub")
 page.click('#googleProfile')
 page.uncheck('#rememberDrive')
 page.click('#googleSlot')
 page.wait_for_function("document.getElementById('profileStatus').textContent.includes('Synced')")
 assert page.evaluate("!sessionStorage.saved&&!localStorage.animeArchiveRememberedSub")
 print('Reload, logout and optional persistence OK')
 b.close()
