from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome",headless=True)
    page = browser.new_page()
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:8787')
    page.locator('#metrics b').first.wait_for(timeout=5000)
    page.select_option('#route',label='全部')
    page.locator('summary').first.click(timeout=4000)
    assert page.locator('details[open]').count()==1
    page.get_by_text("按域名").click()
    page.set_viewport_size({'width':390,'height':800})
    page.select_option('#period','7d')
    page.wait_for_selector('#step:text("每 6 小时")',timeout=4000)
    assert page.evaluate('document.documentElement.scrollWidth<=390')
    assert not errors,errors
    print(page.locator('#metrics').inner_text())
    browser.close()
