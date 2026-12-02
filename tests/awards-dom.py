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

import time,copy
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);errors=[];checks=0
 for path,w,h in [('/tv/2',1920,1080),('/tv/2',1280,720),('/join',320,568),('/join',390,844),('/control',1366,768),('/admin',1366,768)]:
  page=browser.new_page(viewport={'width':w,'height':h});page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(html);page.evaluate(boot,dict(src=source,path=path));
  for format in ['podium','medals']:
   for n in [1,2,7,17]:
    st=copy.deepcopy(state(9));st['serverTime']=int(time.time()*1000);st['rounds']=[dict(id=str(i),name='Team '+str(i)) for i in range(1,n+1)];st['completed']=[r['id'] for r in st['rounds']];st['ledgerSlide']='competition';st['competitionSlide']='competition';st['slides'][2].update(resultFormat=format,title='Competition A',logo=logo,logoX=12,logoSize=50,bg=bg,color='#f5d69a');st['slides'][9].update(resultFormat='inherit',resultsSource='competition',logo=logo,logoX=88,logoSize=50,bg=bg,color='#f5d69a');st['publishedBySlide']={'results':dict(title='Competition A',source='competition',max=7,items=[dict(**r,count=5,average=7-i*.1) for i,r in enumerate(st['rounds'])],publishedAt=st['serverTime'],format=format)};page.evaluate('s=>harness.set(s)',st)
    if path=='/admin':
     page.locator('[data-action="select:9"]').click();page.locator('[data-action="section-content"]').click();page.locator('[data-prop="resultFormat"]').select_option(format);board=page.locator('#preview .fit-awards');assert page.locator('.slide-item.selected .fit-awards').count()==1
    else:board=page.locator('.production-preview .fit-awards' if path=='/control' else '.fit-awards').first
    assert board.is_visible(),(path,format,n);assert board.locator('.award-name').count() == (min(n,3) if format=='podium' else n) if path!='/admin' else board.locator('.award-name').count()>0
    assert board.locator('.fit-value,.fit-score-bar').count()==0
    metrics=board.evaluate("e=>{const b=e.getBoundingClientRect(),visible=[...e.querySelectorAll('.award-name,.award-medal,.podium-block,.medal-tier')].filter(x=>x.getClientRects().length),logo=e.closest('.results-stage')?.querySelector(':scope > img');return {fit:e.scrollHeight<=e.clientHeight+1&&e.scrollWidth<=e.clientWidth+1,inside:visible.every(x=>{const a=x.getBoundingClientRect();return a.left>=b.left-1&&a.right<=b.right+1&&a.top>=b.top-1&&a.bottom<=b.bottom+1&&(!logo||a.top>=logo.getBoundingClientRect().bottom-1)}),nameHeight:visible.filter(x=>x.classList.contains('award-name')).every(x=>x.scrollHeight<=x.clientHeight+1),phone:!e.closest('.phone-screen')||e.closest('.phone-screen').scrollHeight<=e.closest('.phone-screen').clientHeight+1}}");assert all(metrics.values()),(path,format,n,metrics)
    if n==7 and path=='/tv/2' and w==1920:page.screenshot(path='/mnt/data/JKS-Interactive-v3.0.14-'+format+'.png')
    checks+=1
  if path!='/admin':
   for format in ['podium','medals']:
    st['slides'][2]['resultFormat']=format;st['screens']=[2,2];st['showResults']=True;st['results']=[dict(name='Alpha',medal=1),dict(name='Beta',medal=2),dict(name='Gamma',medal=3)];st['publishedBySlide']={};page.evaluate('s=>harness.set(s)',st)
    board=page.locator('.production-preview .fit-awards' if path=='/control' else '.fit-awards').first;assert board.is_visible();assert board.locator('.award-name').count()==3;assert 'Alpha' in board.inner_text();assert board.locator('.fit-value').count()==0;checks+=1
   st['showResults']=False;st['roundResult']=dict(slide='competition',round='1',name='Team A',max=7,count=8,average=6.5,distribution=[0,0,1,0,0,3,4]);page.evaluate('s=>harness.set(s)',st);assert page.locator('.fit-group-result').count()==0
  page.close()
 assert not errors,errors;browser.close();print(f'{checks} Chromium award layout checks passed: TV, phone, controller and editor, no numerical ratings, bounds and logo safety.')
