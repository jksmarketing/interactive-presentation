"""Real Chromium layout and DOM interaction test, offline harness with mocked API (no network navigation)."""
from pathlib import Path
import re, json, base64, io
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw
root=Path(__file__).resolve().parents[1]; public=root/'public'
html=re.sub(r'<script type="module"[^>]*></script>','',(public/'index.html').read_text())
source='\n'.join(re.sub(r'\bexport (?=(?:const|function)\b)','',(public/x).read_text()) for x in ['qr.js','presentation-theme.js'])+'\n'+re.sub(r'^import[^\n]+\n','',(public/'app.js').read_text(),flags=re.M)
source+='\nwindow.harness={set(s){state=s;phoneLastSync=Date.now();phoneSyncFailed=false;render()},get(){return state},setApi(f){api=f},render,phone,activityPhone,tick,selection(){return activityChoice},getDraft(){return activityDraft},deck(){return draft}};'
# about:blank navigation is not needed. Actual app renderer and event listeners run in a browser with a fake location and API.
boot='''({src,path})=>{const data=new Map();const store={getItem:k=>k==='jksAdmin'&&path!=='/join'?'test':data.get(k)||null,setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)};const loc=new URL('https://test.example'+path);const c={randomUUID:()=> 'participant-'+Math.random().toString(36).slice(2)+'-abcdef'};new Function('location','localStorage','sessionStorage','crypto','fetch','setInterval','setTimeout','WebSocket',src)(loc,store,store,c,()=>new Promise(()=>{}),()=>0,()=>0,function(){});}'''
img=Image.new('RGB',(24,24),(103,142,177));buf=io.BytesIO();img.save(buf,format='PNG');bg='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
logo_img=Image.new('RGBA',(300,120),(0,0,0,0));draw=ImageDraw.Draw(logo_img);draw.rounded_rectangle((2,2,298,118),radius=12,fill='#dcb775');draw.text((25,35),'TEST LOGO',fill='#16191e',font_size=40);logo_buf=io.BytesIO();logo_img.save(logo_buf,format='PNG');logo='data:image/png;base64,'+base64.b64encode(logo_buf.getvalue()).decode()
slides=[dict(id=t,type=t,title={'join':'Join the session','rating':'Rate the presentation','competition':'Competition A','wordcloud':'One word','qa':'Questions','video':'Video','standard':'Welcome','poll':'Choose an option','countdown':'Countdown','results':'Results'}[t],mobileBg=bg,mobileColor='#111111',votePanel='#f4f3f2',ratingMax=10 if t=='rating' else 7,options='Yes\nNo',mobileQuestion='What do you think?') for t in ['standard','join','competition','rating','wordcloud','qa','video','poll','countdown','results']]
base=dict(title='Example presentation',slides=slides,rounds=[dict(id='1',name='Team A')],screens=[0,0],completed=[],ratingMax=7,revision=1,serverTime=0,timerEnd=0,pausedRemaining=0,open=False,voteEpoch=1,interaction=None)
def state(i,phase=None):
 import time
 s=dict(base,screens=[i,i],serverTime=int(time.time()*1000),revision=i+2)
 if i in [3,4,5,7,8]:s['interaction']=dict(slide=slides[i]['id'],token='token-'+str(i),open=True,end=s['serverTime']+42000)
 if i==2:s.update(competitionSlide='competition',active='1',open=phase=='voting',timerEnd=s['serverTime']+42000 if phase=='countdown' else 0)
 if phase=='finished':s['phoneEnded']=True
 if i==9:s['publishedBySlide']={'results':dict(title='Contest A',source='competition',max=7,items=[dict(name='Team A',average=6,count=4)])}
 return s


with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);errors=[]
 def make(path,w=1600,h=900):
  page=browser.new_page(viewport={'width':w,'height':h});page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(html);page.evaluate(boot,dict(src=source,path=path));return page
 st=state(9);st['rounds']=[dict(id=str(i),name='Team '+str(i)) for i in range(1,9)];st['slides'][9].update(bg=bg,logo=logo,logoX=12,color='#f5d69a',font='Georgia',resultsSource='competition');st['slides'][2].update(bg=bg,logo=logo,logoX=12,color='#f5d69a',font='Georgia');st['publishedBySlide']['results']['items']=[dict(**r,count=3,average=6-i*.4) for i,r in enumerate(st['rounds'])]
 page=make('/admin');page.evaluate('s=>harness.set(s)',st);page.locator('[data-action="select:9"]').click();thumb=page.locator('.slide-item.selected .slide-thumb');preview=page.locator('#preview');
 def check_thumb():
  assert thumb.locator('.fit-score-row').count()==preview.locator('.fit-score-row').count()==8
  assert thumb.locator('.fit-scoreboard').inner_text()==preview.locator('.fit-scoreboard').inner_text()
  assert thumb.locator('.fit-scoreboard').evaluate('e=>e.scrollHeight<=e.clientHeight+1 && e.scrollWidth<=e.clientWidth+1')
 def scrim(scope):return scope.locator('.results-stage').evaluate("e=>getComputedStyle(e,'::before').backgroundColor")
 check_thumb();assert scrim(preview)==scrim(thumb)=='rgba(0, 0, 0, 0)';page.locator('[data-action="section-appearance"]').click();page.locator('[data-number="resultsShade"]').fill('25');check_thumb();assert scrim(preview)==scrim(thumb)=='rgba(0, 0, 0, 0.25)';assert page.evaluate('harness.deck().slides[9].resultsShade')==25
 page.locator('[data-number="resultsShade"]').fill('0');assert scrim(preview)=='rgba(0, 0, 0, 0)';page.locator('[data-action="design"]').click();page.locator('[data-theme-results]').check();page.locator('[data-theme-key="resultsShade"]').fill('35');assert scrim(page.locator('[data-theme-tv]'))=='rgba(0, 0, 0, 0.35)';page.locator('[data-theme-save]').click();assert page.evaluate('harness.deck().theme.resultsShade')==35
 page.locator('[data-action="select:2"]').click();page.locator('#phone-phase').select_option('results');check_thumb();assert scrim(preview)=='rgba(0, 0, 0, 0)';page.locator('#phone-phase').select_option('waiting');assert not thumb.locator('.fit-scoreboard').count();
 tv=make('/tv/2',1920,1080);tv.evaluate('s=>harness.set(s)',st);assert scrim(tv.locator('#app'))=='rgba(0, 0, 0, 0)';st['slides'][9]['resultsShade']=22;tv.evaluate('s=>harness.set(s)',st);assert scrim(tv.locator('#app'))=='rgba(0, 0, 0, 0.22)';st['slides'][9]['color']='#111111';tv.evaluate('s=>harness.set(s)',st);assert scrim(tv.locator('#app'))=='rgba(255, 255, 255, 0.22)';assert not errors,errors
 browser.close();print('Chromium: results thumbnail matches editor sample, numeric shade updates both, theme preview and saved value, phase changes and live TV shade verified.')
