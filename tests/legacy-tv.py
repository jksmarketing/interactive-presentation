"""Chromium test of the classic-script player, mocked state API and WebSocket."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import re
p=Path(__file__).resolve().parents[1]/'public'
html=re.sub(r'<script[^>]*></script>','',(p/'legacy-tv.html').read_text())
qr=(p/'legacy-qr.js').read_text(); js=(p/'legacy-tv.js').read_text()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1280,'height':720});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(html)
 page.evaluate('''()=>{window.testState={revision:1,serverTime:Date.now(),screens:[0,1],slides:[{id:'a',title:'TV1',type:'standard'},{id:'b',title:'TV2 welcome',type:'standard',background:'#bbaabb',color:'#ffffff',size:64}],publishedBySlide:{}};window.calls=[];window.XMLHttpRequest=function(){this.open=(m,u)=>{this.url=u;this.method=m};this.setRequestHeader=()=>{};this.send=(body)=>{calls.push([this.url,body]);this.status=200;this.readyState=4;this.responseText=JSON.stringify(this.url.includes('presence')?{revision:testState.revision,serverTime:Date.now()}:testState);this.onreadystatechange()}};window.WebSocket=function(){window.testSocket=this;this.readyState=1;this.close=()=>{this.readyState=3;this.onclose()}};}''')
 page.add_script_tag(content=qr)
 page.evaluate('''src=>new Function('location',src)({search:'?screen=2&p=594e7ec5-48db-43dd-b28f-a593467b1359',protocol:'https:',host:'test.example'})''',js)
 assert page.locator('#stage').inner_text().strip()=='TV2 welcome'
 assert page.evaluate("calls.some(c=>c[0].includes('presence?p=')&&JSON.parse(c[1]).role==='tv2')")
 def update(s):page.evaluate('''s=>{Object.assign(testState,s);testState.revision++;testState.serverTime=Date.now();testSocket.onmessage({data:JSON.stringify({revision:testState.revision,invalidate:true})})}''',s)
 update({'slides':[{'id':'a','title':'TV1','type':'standard'},{'id':'b','title':'Join','type':'join'}]});assert page.locator('.qr svg').count()==1;assert '?p=594e7ec5' in page.locator('.qr-url').inner_text()
 update({'slides':[{'id':'a','title':'TV1','type':'standard'},{'id':'b','title':'Competition','type':'competition'}],'competitionSlide':'b','pausedRemaining':42000});assert page.locator('#legacy-timer').inner_text()=='00:42'
 update({'pausedRemaining':0,'open':True});assert 'Jetzt abstimmen!' in page.locator('#stage').inner_text()
 update({'open':False,'showResults':True,'results':[{'name':'A','count':90,'average':6.5}],'ratingMax':7});assert '6.50 / 7' in page.locator('#stage').inner_text()
 update({'slides':[{'id':'a','type':'standard'},{'id':'b','type':'results','title':'Medals'}],'publishedBySlide':{'b':{'title':'Medals','format':'medals','items':[{'name':'Team A','medal':1},{'name':'Team B','medal':2},{'name':'Team C','medal':3}]}}});assert page.locator('.award-col').count()==3;assert 'Team C' in page.locator('#stage').inner_text()
 update({'blackout':True});assert page.locator('#stage').inner_text()==''
 update({'blackout':False});assert 'Team A' in page.locator('#stage').inner_text()
 before=page.evaluate("calls.filter(c=>c[0].includes('state')).length");page.evaluate('window.WebSocket=null;testSocket.close()');page.wait_for_timeout(5700);assert page.evaluate("calls.filter(c=>c[0].includes('state')).length")>before
 assert not errors,errors
 b.close();print('Legacy TV Chromium smoke test passed: TV2 routing, room-specific QR, timer, voting, ranking, medals, blackout, reconnection.')
