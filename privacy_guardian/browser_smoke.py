"""Offline browser runtime smoke test; no external traffic or personal data."""
def run():
    from playwright.sync_api import sync_playwright
    from .playwright_assist import prefill
    from .browser_evidence import capture
    import sys
    url='https://example.invalid/form'
    options={'headless':True,'chromium_sandbox':True}
    if sys.platform=='win32':options['channel']='msedge'
    with sync_playwright() as p:
        browser=p.chromium.launch(**options)
        try:
            context=browser.new_context(accept_downloads=False,service_workers='block')
            try:
                def handle(route):
                    if route.request.url==url:
                        route.fulfill(status=200,content_type='text/html',body='<html><body><input type="email"><p id="fixture">Synthetic Person test@example.invalid 555-555-0100</p></body></html>')
                    else:route.abort()
                context.route('**/*',handle)
                page=context.new_page();page.goto(url)
                assert prefill(page,url,'synthetic@example.invalid',confirmed=True)=='prefilled_not_submitted'
                assert page.locator('input').input_value()=='synthetic@example.invalid'
                page.evaluate("() => { const r=document.createRange(); r.selectNodeContents(document.getElementById('fixture')); const s=window.getSelection(); s.removeAllRanges(); s.addRange(r); }")
                assert capture(page,url)=='Synthetic Person test@example.invalid 555-555-0100'
            finally:context.close()
        finally:browser.close()
