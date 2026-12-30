"""Optional real Chromium file-selection and download acceptance.

Set SPRITESLOT_CHROMIUM to a locally installed Chromium binary, or install
Playwright's supported browser. Starts an isolated loopback server.
"""
import io,json,os,pathlib,tempfile,threading,zipfile
from http.server import HTTPServer
from PIL import Image
from playwright.sync_api import sync_playwright,expect
from demo import make_demo
from server import Handler
from spriteslot import png

def main():
    srv=HTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
    url=f'http://127.0.0.1:{srv.server_port}/'
    try:
        with tempfile.TemporaryDirectory() as td, sync_playwright() as p:
            root=pathlib.Path(td);fixture=root/'frames';fixture.mkdir();spec,frames=make_demo(walk_frames=5)
            for (l,a,i),b in frames.items():(fixture/f'{l}__{a}__{i:03}.png').write_bytes(b)
            opts={'headless':True}
            if os.environ.get('SPRITESLOT_CHROMIUM'):opts['executable_path']=os.environ['SPRITESLOT_CHROMIUM']
            browser=p.chromium.launch(**opts)
            try:
                context=browser.new_context(viewport={'width':1450,'height':970},accept_downloads=True)
                page=context.new_page();errors=[];page.on('pageerror',lambda x:errors.append(str(x)))
                page.goto(url,wait_until='networkidle');page.get_by_role('button',name='Load sample').click()
                expect(page.locator('.cell:not(.missing):not(.reserve)')).to_have_count(9)
                expect(page.locator('.cell.reserve')).to_have_count(9)
                out=os.environ.get('SPRITESLOT_SCREENSHOTS')
                if out:
                    pathlib.Path(out).mkdir(parents=True,exist_ok=True);page.screenshot(path=str(pathlib.Path(out)/'desktop.png'),full_page=True)
                with page.expect_download() as dl:page.get_by_role('button',name='Export ZIP').click()
                dl.value.save_as(root/'first.zip')
                expect(page.locator('#revision')).to_have_text('Revision mode')
                with zipfile.ZipFile(root/'first.zip') as z:
                    (root/'layout.json').write_bytes(z.read('layout.json'));m1=json.loads(z.read('manifest.json'));first={n:z.read(n) for n in z.namelist()}
                page.locator('#import').set_input_files(root/'layout.json')
                page.locator('.action-row').nth(1).locator('input').nth(1).fill('5')
                page.locator('#upload').set_input_files(sorted(fixture.glob('*.png')))
                expect(page.locator('.cell:not(.missing):not(.reserve)')).to_have_count(10)
                with page.expect_download() as dl:page.get_by_role('button',name='Export ZIP').click()
                dl.value.save_as(root/'second.zip')
                with zipfile.ZipFile(root/'second.zip') as z:
                    second={n:z.read(n) for n in z.namelist()};m2=json.loads(second['manifest.json'])
                assert m1['contract_sha256']==m2['contract_sha256']
                for name,anim in m1['animations'].items():assert anim['frames']==m2['animations'][name]['frames'][:len(anim['frames'])]
                for f in ['body.png','jacket.png','composite.png']:
                    a=Image.open(io.BytesIO(first[f])).convert('RGBA');b=Image.open(io.BytesIO(second[f])).convert('RGBA')
                    for row in range(3):
                        for col in range(6):
                            if (row,col)==(1,4):continue
                            box=(col*64,row*64,(col+1)*64,(row+1)*64);assert a.crop(box).tobytes()==b.crop(box).tobytes()
                if out:
                    page.screenshot(path=str(pathlib.Path(out)/'revision.png'),full_page=True)
                    page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(pathlib.Path(out)/'mobile.png'),full_page=True)
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                    page.set_viewport_size({'width':1450,'height':970})
                # Same-session geometry mutation must fail without another import.
                page.locator('#columns').fill('7');page.get_by_role('button',name='Export ZIP').click()
                expect(page.locator('#status')).to_contain_text('Layout changed');page.locator('#columns').fill('6')
                # Removing the newly added frames still cannot decrease the latest baseline.
                page.locator('#file-details summary').click()
                page.get_by_role('button',name='Remove body walk 5',exact=True).click()
                page.get_by_role('button',name='Remove jacket walk 5',exact=True).click()
                page.locator('.action-row').nth(1).locator('input').nth(1).fill('4')
                page.get_by_role('button',name='Export ZIP').click()
                expect(page.locator('#status')).to_contain_text('decreased')
                # Intentional new contract from current and correct UI recovery.
                page.get_by_role('button',name='Start new layout from current').click()
                expect(page.locator('#revision')).to_have_text('New layout')
                # File-level validation.
                bad=root/'body__walk__004.png';bad.write_bytes(png(Image.new('RGBA',(32,32))))
                page.locator('#replace').check();page.locator('#upload').set_input_files(bad)
                expect(page.locator('#status')).to_contain_text('Wrong dimensions')
                expect(page.locator('.cell:not(.missing):not(.reserve)')).to_have_count(9)
                page.set_viewport_size({'width':390,'height':844})
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                if out:page.screenshot(path=str(pathlib.Path(out)/'mobile-invalid.png'),full_page=True)
                assert not errors,errors
                print('PASS browser: sample -> ZIP -> prior contract -> real input -> revised ZIP -> stable pixels/coords -> reject geometry and shrink -> new layout -> refuse bad dimensions; no page errors')
            finally:browser.close()
    finally:srv.shutdown();srv.server_close();thread.join()
if __name__=='__main__':main()
