"""Chromium renders actual slide markup and generates both downloadable formats offline."""
from pathlib import Path
import re, json, base64, io, tempfile, zipfile, subprocess
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw
import cv2
import numpy as np
from pptx import Presentation
root=Path(__file__).resolve().parents[1]; public=root/'public'
html=re.sub(r'<script type="module"[^>]*></script>','',(public/'index.html').read_text())
source='\n'.join(re.sub(r'\bexport (?=(?:const|function)\b)','',(public/x).read_text()) for x in ['qr.js','presentation-theme.js'])+'\n'+re.sub(r'^import[^\n]+\n','',(public/'app.js').read_text(),flags=re.M)
source+='\nwindow.harness={set(s){state=s;render()},markup:exportSlideMarkup,exportDeck:downloadPresentation};'
boot='''({src,path})=>{const data=new Map();const store={getItem:k=>k==='jksAdmin'?'test':data.get(k)||null,setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)};const loc=new URL('https://test.example'+path);new Function('location','localStorage','sessionStorage','crypto','fetch','setInterval','setTimeout','WebSocket',src)(loc,store,store,{randomUUID:()=> 'participant-'+Math.random().toString(36).slice(2)+'-abcdef'},()=>new Promise(()=>{}),()=>0,()=>0,function(){});}'''
module=re.sub(r'\bexport (?=(?:async )?(?:const|function)\b)','',(public/'presentation-export.js').read_text())+'\nwindow.exporter={captureSlide,makePdf,makePowerPoint,exportPresentation};'
def data(im):
 b=io.BytesIO();im.save(b,format='PNG');return 'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()
bg=data(Image.new('RGB',(192,108),(100,142,177)));logo_img=Image.new('RGBA',(100,50),(220,183,117,255));logo=data(logo_img)
room='594e7ec5-48db-43dd-b28f-a593467b1359';types=['standard','join','competition','results','video','poll','rating','wordcloud','qa','countdown']
slides=[dict(id=t,type=t,title='Test '+t,subtitle='Subtitle',bg=bg,logo=logo,logoX=12,logoY=12,logoSize=12,color='#ffffff',size=70,background='#222222',font='Georgia',textEffect='shadow',textEffectColor='#000000',textEffectBlur=20,notes='PRIVATE NOTES',elements=[dict(id='a',type='text',text='Extra text',x=80,y=85,w=25,size=3,color='#ffffff',font='System')]) for t in types]
slides[3].update(resultsSource='competition',resultFormat='medals');slides[4]['videoUrl']='https://test.example/video.mp4';slides[2]['duration']=60
state=dict(title='Export test',slides=slides,rounds=[dict(id='1',name='Private group')],screens=[0,0],completed=[],ratingMax=7,revision=1,serverTime=0,timerEnd=0,pausedRemaining=0,open=False,voteEpoch=1,interaction=None,results=[dict(name='PRIVATE SCORE',average=7,count=9)])
with sync_playwright() as p, tempfile.TemporaryDirectory() as temp:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1366,'height':768});page.set_content(html);page.evaluate(boot,dict(src=source,path='/admin?p='+room));page.evaluate('s=>harness.set(s)',state);assert page.locator('[data-action="download-deck"]').count()==1
 page.add_script_tag(content=(public/'vendor/pptxgen.bundle.js').read_text());page.evaluate('()=>{'+module+'}');print('PowerPoint library:',page.evaluate('typeof PptxGenJS'))
 # compare computed markup and ensure neither hidden score nor notes are in the rendering.
 markups=page.evaluate('''({deck,id})=>deck.slides.map(s=>harness.markup(s,deck,id))''',dict(deck=state,id=room));assert all('PRIVATE SCORE' not in m and 'PRIVATE NOTES' not in m for m in markups);assert '?p='+room in markups[1];assert 'Ergebnisse werden live angezeigt.' in markups[3]
 images=page.evaluate('''async m=>{const images=[];for(const x of m)images.push(await exporter.captureSlide(x));return images}''',markups)
 for i,image in enumerate(images):
  im=Image.open(io.BytesIO(base64.b64decode(image.split(',')[1])));assert im.size==(1920,1080);assert np.std(np.array(im))>10,(i,'blank slide');assert max(abs(a-b) for a,b in zip(im.getpixel((50,50)),(100,142,177)))<15,(i,im.getpixel((50,50)))
  if i in [0,1,3]:im.save(Path(temp)/f'slide-{i}.jpg')
  if i==1:
   detector=cv2.QRCodeDetector();arr=np.array(im);expected='https://test.example/join?p='+room;qr=detector.detectAndDecode(arr)[0];assert qr==expected,(qr,expected)
 # Real encoded PDF and PowerPoint outputs, then open and validate page/slide count.
 for fmt in ['pdf','pptx']:
  result=page.evaluate('''async ({images,fmt})=>{const blob=fmt==='pdf'?exporter.makePdf(images):await exporter.makePowerPoint(images,'Export test');return Array.from(new Uint8Array(await blob.arrayBuffer()))}''',dict(images=images,fmt=fmt));path=Path(temp)/('export.'+fmt);path.write_bytes(bytes(result));
  if fmt=='pdf':
   info=subprocess.check_output(['pdfinfo',str(path)],text=True);assert re.search(r'Pages:\s+10',info);subprocess.run(['pdftoppm','-f','1','-l','1','-scale-to','960','-png',str(path),str(Path(temp)/'pdf')],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  else:
   deck=Presentation(path);assert len(deck.slides)==10;assert all(len(s.shapes)==1 for s in deck.slides);assert abs(deck.slide_width/deck.slide_height-16/9)<.001
 b.close()
print('Export passed: 10 slide types, full HD images, actual QR decoded, private data excluded, PDF and PPTX opened and slide counts/aspect ratio verified.')
