"""Actual Chromium clicks against the native workspace, no mock API."""
import sys, pathlib, urllib.parse
from playwright.sync_api import sync_playwright, expect
url=sys.stdin.readline().strip()
out=pathlib.Path(sys.argv[1])
u=urllib.parse.urlsplit(url)
assert u.scheme=="http" and u.hostname=="127.0.0.1" and u.port and u.fragment.startswith("session=")
origin=f"http://127.0.0.1:{u.port}"
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,chromium_sandbox=True)
 print("CHROMIUM",browser.version,flush=True)
 context=browser.new_context(viewport={"width":1440,"height":900},device_scale_factor=1,locale="ru-RU")
 context.route("**/*",lambda route:route.continue_() if route.request.url.startswith(origin+"/") else route.abort())
 page=context.new_page()
 errors=[]
 page.on("pageerror",lambda e:errors.append(str(e)))
 page.goto(url,wait_until="domcontentloaded")
 def value(n):expect(page.locator(".widget-value")).to_have_text(str(n),timeout=15000)
 def status(t):expect(page.locator("#status")).to_contain_text(t,timeout=15000)
 value(0);status("Состояние получено из ядра")
 for i in range(1,4):
  page.get_by_role("button",name="Add",exact=True).click();value(i);status("Подтверждено:")
 page.locator("#recover").click();value(3);status("Квитанция:")
 page.locator("#roots").select_option("2");page.locator("#history").click()
 expect(page.locator("#historical")).to_have_text("HISTORY root=2 count=0")
 page.screenshot(path=str(out/"counter.png"),full_page=True,animations="disabled")
 print("PASS browser counter increment, exact replay, history",flush=True)
 page.get_by_role("button",name="Stock",exact=True).click();value(0)
 for i in range(1,6):
  page.get_by_role("button",name="Receive",exact=True).click();value(i);status("Подтверждено:")
 page.get_by_role("button",name="Receive",exact=True).click();status("Операция отклонена")
 value(5);page.locator("#roots").select_option("2");page.locator("#history").click()
 expect(page.locator("#historical")).to_have_text("HISTORY root=2 stock=0")
 page.screenshot(path=str(out/"stock.png"),full_page=True,animations="disabled")
 print("PASS stock capacity and history",flush=True)
 page.set_viewport_size({"width":390,"height":844})
 assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
 page.screenshot(path=str(out/"mobile.png"),full_page=True,animations="disabled")
 page.get_by_role("button",name="Ship",exact=True).click();value(4);status("Подтверждено:")
 page.locator("#revoke").click();status("Доступ отозван ядром")
 expect(page.locator(".widget-value")).to_have_count(0)
 expect(page.locator("#rights")).to_have_text("Доступ отозван")
 page.get_by_role("button",name="Counter",exact=True).click();value(3)
 print("PASS mobile viewport, real action, revoke and independent counter",flush=True)
 page.goto(url,wait_until="domcontentloaded");value(3);status("Состояние получено из ядра")
 assert not errors,errors
 print("PASS page reopen and no uncaught JS errors",flush=True)
 browser.close()
print("4 browser groups PASS",flush=True)
