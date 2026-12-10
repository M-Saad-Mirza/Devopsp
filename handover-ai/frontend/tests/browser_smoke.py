"""Optional real-browser acceptance check, with an isolated disposable SQLite database.

Prerequisites: frontend built; backend .venv installed; Python package playwright,
then `python -m playwright install chromium`. This never touches backend/.env/data.
Run from any directory: python frontend/tests/browser_smoke.py
Use --browser /path/to/chromium for an already installed browser.
AI services are intentionally unavailable in this check; AI failures must be visible.
"""
from __future__ import annotations
import argparse,json,os,re,secrets,subprocess,tempfile,time,urllib.request,wave
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[2]
PASSWORD='HandoverDemo!2026'

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser')
    parser.add_argument('--screenshots',default=str(Path(tempfile.gettempdir())/'handover-browser-checks'))
    parser.add_argument('--port',type=int,default=8765)
    args=parser.parse_args()
    screenshots=Path(args.screenshots);screenshots.mkdir(parents=True,exist_ok=True)
    python=ROOT/'backend'/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    if not python.exists():raise SystemExit('Install the backend virtual environment first.')
    if not (ROOT/'frontend'/'dist'/'index.html').exists():raise SystemExit('Run npm run build in frontend first.')
    completed=[];browser_errors=[]
    with tempfile.TemporaryDirectory(prefix='handover-ui-') as work:
        work=Path(work)
        env={**os.environ,'DATABASE_URL':f'sqlite:///{work / "checks.db"}','SECRET_KEY':secrets.token_urlsafe(40),'DATA_DIR':str(work/'data'),'OLLAMA_BASE_URL':'http://127.0.0.1:9','EMBEDDING_MODEL':str(work/'no-embedding-model'),'HF_HUB_OFFLINE':'1'}
        subprocess.run([str(python),'-m','app.bootstrap','--demo'],cwd=ROOT/'backend',env=env,check=True,capture_output=True)
        log=(work/'server.log').open('w+')
        server=subprocess.Popen([str(python),'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(args.port)],cwd=ROOT/'backend',env=env,stdout=log,stderr=subprocess.STDOUT)
        base=f'http://127.0.0.1:{args.port}'
        try:
            for _ in range(160):
                if server.poll() is not None:raise RuntimeError('Backend stopped before it became ready.')
                try:
                    urllib.request.urlopen(base,timeout=.5);break
                except Exception:time.sleep(.15)
            else:raise RuntimeError('Backend did not become ready.')
            with sync_playwright() as p:
                launch={'headless':True,'args':['--no-sandbox','--disable-dev-shm-usage']}
                if args.browser:launch['executable_path']=args.browser
                browser=p.chromium.launch(**launch)
                context=browser.new_context(viewport={'width':1440,'height':1000})
                page=context.new_page();page.set_default_timeout(15000)
                page.on('pageerror',lambda error:browser_errors.append(str(error)))
                def shot(name):
                    expect(page.locator('.toast')).to_have_count(0,timeout=9000)
                    page.screenshot(path=str(screenshots/f'{name}.png'),full_page=True,animations='disabled')
                def login(username):
                    page.goto(base)
                    page.get_by_label('Username',exact=True).fill(username)
                    page.get_by_label('Password',exact=True).fill(PASSWORD)
                    page.get_by_role('button',name='Sign in to workspace').click()
                    expect(page.get_by_role('heading',name=re.compile('Welcome back,'))).to_be_visible()
                def logout():
                    # Sidebar sign-out is available in desktop layout.
                    page.get_by_role('button',name='Sign out',exact=True).click()
                    expect(page.get_by_role('heading',name='Welcome back.')).to_be_visible()
                def go(path,heading):
                    page.goto(f'{base}/#{path}')
                    expect(page.get_by_role('heading',name=heading,exact=True).first).to_be_visible()
                    expect(page.locator('.loading')).to_have_count(0)
                def dialog():return page.get_by_role('dialog').last
                def close():dialog().get_by_role('button',name='Close dialog').click()
                def document_row():return page.locator('tbody tr').filter(has_text='Browser-check.txt')
                def open_doc():document_row().get_by_role('button',name='View',exact=True).click();expect(dialog().get_by_role('heading',name='Browser-check.txt',exact=True)).to_be_visible()
                page.goto(base);expect(page.get_by_role('heading',name='Welcome back.')).to_be_visible();shot('01-login')
                login('demo.employee');completed.append('Employee signs in and sees scoped dashboard')
                go('/documents','Documents')
                page.get_by_role('button',name='Upload document',exact=True).click()
                dialog().locator('input[type=file]').set_input_files({'name':'Browser-check.txt','mimeType':'text/plain','buffer':b'The browser acceptance test document is at version one. The original deadline is 14 December.'})
                dialog().get_by_role('button',name='Upload document',exact=True).click()
                expect(page.get_by_role('dialog')).to_have_count(0)
                expect(document_row()).to_be_visible();completed.append('Employee adds a document directly without approval')
                open_doc();expect(dialog().get_by_text('Version 1',exact=True)).to_be_visible()
                dialog().get_by_role('button',name='Request update',exact=True).click()
                dialog().locator('input[type=file]').set_input_files({'name':'Updated-browser-check.txt','mimeType':'text/plain','buffer':b'The browser acceptance test document is now version two. The approved deadline is 18 December.'})
                dialog().get_by_label('What changed?',exact=False).fill('Correct the release deadline to 18 December after review.')
                dialog().get_by_role('button',name='Submit request',exact=True).click()
                expect(dialog().get_by_text('A document change is awaiting review.',exact=False)).to_be_visible()
                expect(dialog().get_by_text('The browser acceptance test document is at version one.',exact=False)).to_be_visible()
                close();completed.append('Employee update stays pending; version one stays current')
                shot('02-employee-documents')
                go('/requests','My requests');expect(page.locator('tbody tr').filter(has_text='Browser-check.txt')).to_be_visible()
                logout();login('demo.pm');shot('03-manager-dashboard')
                go('/requests','Document approvals')
                page.locator('tbody tr').filter(has_text='Browser-check.txt').get_by_role('button',name='Review',exact=True).click()
                dialog().get_by_role('button',name='Preview proposed document').click()
                expect(dialog().get_by_text('The browser acceptance test document is now version two.',exact=False)).to_be_visible()
                shot('04-manager-review')
                dialog().get_by_label('Review note',exact=False).fill('Confirmed the new deadline against the project meeting.')
                dialog().get_by_role('button',name='Approve change',exact=True).click()
                dialog().get_by_role('button',name='Confirm approval',exact=True).click()
                expect(page.get_by_role('dialog')).to_have_count(0);completed.append('Assigned PM previews and approves the pending update')
                go('/documents','Documents');open_doc()
                expect(dialog().get_by_text('Version 2',exact=True)).to_be_visible()
                expect(dialog().get_by_text('The browser acceptance test document is now version two.',exact=False)).to_be_visible()
                dialog().get_by_role('button',name=re.compile('Version 1')).click()
                expect(dialog().get_by_text('The browser acceptance test document is at version one.',exact=False)).to_be_visible()
                close();completed.append('Approved update becomes version two; previous version remains viewable')
                go('/summaries','Handovers');page.get_by_role('button',name='Write a handover',exact=True).click()
                dialog().get_by_label('Handover title',exact=True).fill('Browser acceptance handover')
                dialog().get_by_label('Handover content',exact=False).fill('The release deadline is 18 December. Review the release checklist and confirm access with the project manager before continuing.')
                dialog().get_by_role('button',name='Save draft',exact=True).click()
                expect(dialog().get_by_role('heading',name='Browser acceptance handover',exact=True)).to_be_visible()
                dialog().get_by_role('button',name='Publish handover',exact=True).click()
                dialog().get_by_role('button',name='Confirm publication',exact=True).click()
                expect(dialog().get_by_text('Published',exact=True)).to_be_visible();close();completed.append('PM writes, reviews, and publishes a real handover summary')
                go('/meetings','Meetings')
                recording=work/'review.wav'
                with wave.open(str(recording),'wb') as wav:
                    wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(16000);wav.writeframes(b'\0\0'*32000)
                page.get_by_role('button',name='Upload recording',exact=True).click()
                dialog().get_by_label('Meeting title',exact=True).fill('Browser review meeting')
                dialog().locator('input[type=file]').set_input_files(str(recording))
                dialog().get_by_role('button',name='Upload recording',exact=True).click()
                expect(dialog().get_by_role('heading',name='Browser review meeting',exact=True)).to_be_visible()
                dialog().get_by_label('Transcript',exact=False).fill('This is a manual test transcript. The project manager approved a release target of 18 December and assigned the final checklist review to Hassan.')
                dialog().get_by_role('button',name='Add item',exact=True).click()
                dialog().get_by_label('Item 1 text',exact=True).fill('Complete the release checklist review.')
                dialog().get_by_label('Owner (if known)',exact=True).fill('Hassan Ali')
                dialog().get_by_role('button',name='Save draft',exact=True).click()
                expect(dialog().get_by_role('button',name='Approve meeting',exact=True)).to_be_enabled()
                dialog().get_by_role('button',name='Approve meeting',exact=True).click()
                dialog().get_by_role('button',name='Confirm approval',exact=True).click()
                expect(dialog().get_by_text('Approved',exact=True)).to_be_visible();close();completed.append('PM uploads audio, edits a manual review draft, adds an action, and approves it')
                go('/chat','Ask Handover')
                page.get_by_label('Your question',exact=True).fill('What is the release deadline?')
                page.get_by_role('button',name='Send question',exact=True).click()
                expect(page.get_by_role('alert')).to_be_visible(timeout=60000)
                expect(page.get_by_label('Your question',exact=True)).to_have_value('What is the release deadline?')
                completed.append('Unavailable local AI shows an actionable error and retains the question')
                for path,title in [('/projects','Projects'),('/activity','Activity'),('/notifications','Notifications'),('/settings','Settings')]:go(path,title)
                completed.append('Project, activity, notification, and settings pages render without runtime exceptions')
                go('/notifications','Notifications');page.get_by_role('button',name='Mark all as read').click()
                expect(page.get_by_role('button',name='Mark all as read')).to_be_disabled();completed.append('Notification read-all state persists')
                go('/','Welcome back, Ayesha.')
                page.set_viewport_size({'width':390,'height':844});shot('05-mobile-dashboard')
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'),'Mobile dashboard overflows horizontally'
                page.get_by_role('button',name='Open navigation').click();expect(page.get_by_role('link',name='Documents',exact=True)).to_be_visible()
                page.get_by_role('link',name='Documents',exact=True).click();expect(page.get_by_role('heading',name='Documents',exact=True)).to_be_visible()
                page.set_viewport_size({'width':1440,'height':1000});completed.append('Mobile dashboard fits viewport and navigation works')
                logout();login('demo.employee')
                go('/notifications','Notifications')
                page.locator('.notification-row').filter(has_text='approved').get_by_role('button',name='View request',exact=True).first.click()
                expect(dialog().get_by_role('heading',name='Update request',exact=True)).to_be_visible()
                expect(dialog().get_by_text('Approved',exact=True)).to_be_visible();close()
                completed.append('Decision notification opens its approved request directly')
                go('/summaries','Handovers');expect(page.get_by_role('button',name=re.compile('Browser acceptance handover'))).to_be_visible()
                expect(page.get_by_role('button',name='Generate draft',exact=True)).to_have_count(0)
                go('/documents','Documents');open_doc();dialog().get_by_role('button',name='Request deletion',exact=True).click()
                dialog().get_by_label('Why should this document be deleted?',exact=False).fill('Acceptance test complete; remove this temporary project document.')
                dialog().get_by_role('button',name='Submit request',exact=True).click()
                expect(dialog().get_by_text('A document change is awaiting review.',exact=False)).to_be_visible();close()
                expect(document_row()).to_be_visible();completed.append('Employee deletion request leaves the current document available')
                go('/users','Administrator access required');completed.append('Employee cannot use administrator user-management page')
                logout();login('demo.pm');go('/requests','Document approvals')
                page.locator('tbody tr').filter(has_text='Browser-check.txt').get_by_role('button',name='Review',exact=True).click()
                dialog().get_by_role('button',name='Approve change',exact=True).click()
                dialog().get_by_role('button',name='Confirm approval',exact=True).click()
                expect(page.get_by_role('dialog')).to_have_count(0)
                go('/documents','Documents');expect(document_row()).to_have_count(0);completed.append('PM-approved deletion removes the document from the active list')
                logout();login('demo.admin');go('/users','Team management')
                page.get_by_role('button',name='Add team member',exact=True).click()
                dialog().get_by_label('Full name',exact=True).fill('Browser Test User')
                dialog().get_by_label('Username',exact=True).fill('browser.user')
                dialog().get_by_label('Initial password',exact=False).fill('BrowserTestPassword!2026')
                dialog().get_by_role('button',name='Create account',exact=True).click()
                expect(page.get_by_role('dialog')).to_have_count(0);expect(page.locator('tbody tr').filter(has_text='browser.user')).to_be_visible()
                go('/documents','Documents');expect(page.get_by_role('button',name='Upload document',exact=True)).to_have_count(0)
                completed.append('Admin creates user accounts and sees document viewer controls only')
                if browser_errors:raise AssertionError(f'Browser runtime errors: {browser_errors}')
                browser.close()
            result={'status':'passed','checks':completed,'runtime_errors':browser_errors,'screenshots':str(screenshots),'database':'isolated temporary SQLite','ai':'intentionally unavailable to verify honest error handling; no generated answer or transcription test in this harness'}
            (screenshots/'browser-report.json').write_text(json.dumps(result,indent=2))
            print(json.dumps(result,indent=2))
        except Exception:
            try:shot('failure')
            except Exception:pass
            log.flush();log.seek(0);print(log.read()[-12000:])
            raise
        finally:
            server.terminate()
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:server.kill();server.wait()
            log.close()

if __name__=='__main__':main()
