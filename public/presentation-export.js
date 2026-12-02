// Client-side static presentation export. No live state, votes or external render service.
export const WIDTH=1920,HEIGHT=1080;
const encoder=new TextEncoder();
const bytes=s=>encoder.encode(s);
const jpegBytes=s=>Uint8Array.from(atob(s.split(',')[1]),c=>c.charCodeAt(0));
export function makePdf(images){
 const chunks=[],offsets=[0];let size=0;
 const push=x=>{const b=typeof x==='string'?bytes(x):x;chunks.push(b);size+=b.length;};
 const object=(id,body,stream)=>{offsets[id]=size;push(`${id} 0 obj\n${body}`);if(stream){push('\nstream\n');push(stream);push('\nendstream');}push('\nendobj\n');};
 push('%PDF-1.4\n%');push(new Uint8Array([226,227,207,211,10]));
 object(1,'<< /Type /Catalog /Pages 2 0 R >>');
 object(2,`<< /Type /Pages /Count ${images.length} /Kids [${images.map((_,i)=>`${3+i*3} 0 R`).join(' ')}] >>`);
 images.forEach((image,i)=>{const id=3+i*3,jpg=jpegBytes(image),cmd=bytes('q\n960 0 0 540 0 0 cm\n/Im0 Do\nQ\n');object(id,`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 960 540] /Resources << /XObject << /Im0 ${id+1} 0 R >> >> /Contents ${id+2} 0 R >>`);object(id+1,`<< /Type /XObject /Subtype /Image /Width ${WIDTH} /Height ${HEIGHT} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpg.length} >>`,jpg);object(id+2,`<< /Length ${cmd.length} >>`,cmd);});
 const xref=size;push(`xref\n0 ${offsets.length}\n0000000000 65535 f \n`);for(let i=1;i<offsets.length;i++)push(`${String(offsets[i]).padStart(10,'0')} 00000 n \n`);push(`trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);return new Blob(chunks,{type:'application/pdf'});
}
let libraryPromise;
function powerpointLibrary(){if(globalThis.PptxGenJS)return Promise.resolve(globalThis.PptxGenJS);if(!libraryPromise)libraryPromise=new Promise((resolve,reject)=>{const script=document.createElement('script');script.src='/vendor/pptxgen.bundle.js?v=4.0.0';script.onload=()=>globalThis.PptxGenJS?resolve(globalThis.PptxGenJS):reject(Error('PowerPoint library did not initialise'));script.onerror=()=>reject(Error('Could not load PowerPoint exporter'));document.head.append(script);}).catch(e=>{libraryPromise=null;throw e;});return libraryPromise;}
export async function makePowerPoint(images,title){const PptxGenJS=await powerpointLibrary();const pptx=new PptxGenJS();pptx.layout='LAYOUT_WIDE';pptx.title=title;pptx.author='JKS Interactive';pptx.subject='Static presentation export';for(const image of images){const s=pptx.addSlide();s.addImage({data:image,x:0,y:0,w:40/3,h:7.5,altText:'Presentation slide'});}return await pptx.write({outputType:'blob'});}
// Freeze browser-computed layout (including container units) at full HD. SVG foreignObject
// uses the same browser text/layout engine, with all styles and images embedded locally.
function snapshotNode(node){const clone=node.cloneNode(true);const original=[node,...node.querySelectorAll('*')],cloned=[clone,...clone.querySelectorAll('*')];for(let i=0;i<original.length;i++){const a=original[i],b=cloned[i];if(a.namespaceURI!=='http://www.w3.org/1999/xhtml')continue;const cs=getComputedStyle(a);b.removeAttribute('style');for(const key of cs){if(!key.startsWith('--')&&key!=='content'&&!key.startsWith('animation')&&!key.startsWith('transition'))b.style.setProperty(key,cs.getPropertyValue(key));}b.style.setProperty('animation','none');b.style.setProperty('transition','none');}return clone;}
function imageReady(img){return img.decode?img.decode():new Promise((resolve,reject)=>{if(img.complete)return img.naturalWidth?resolve():reject(Error('Image unavailable'));img.onload=resolve;img.onerror=reject;});}
export async function captureSlide(markup,fonts=[]){
 const wrapper=document.createElement('div');wrapper.style.cssText=`position:fixed;left:-${WIDTH+100}px;top:0;width:${WIDTH}px;height:${HEIGHT}px;pointer-events:none;overflow:hidden;`;wrapper.setAttribute('aria-hidden','true');wrapper.innerHTML=markup;const slide=wrapper.firstElementChild;if(!slide)throw Error('Missing slide');Object.assign(slide.style,{width:WIDTH+'px',height:HEIGHT+'px',maxWidth:'none',maxHeight:'none',borderRadius:'0',boxShadow:'none',margin:'0',flex:'none'});document.body.append(wrapper);
 try{
  await Promise.all([...slide.querySelectorAll('img')].map(imageReady));if(document.fonts)await document.fonts.ready;
  const clone=snapshotNode(slide);if(slide.classList.contains('results-stage')){const scrim=document.createElement('div');scrim.style.cssText=`position:absolute;inset:0;z-index:60;background:${getComputedStyle(slide).getPropertyValue('--result-scrim')};`;clone.prepend(scrim);}
  clone.style.cssText+=';position:relative;left:0;top:0;transform:none;border-radius:0;box-shadow:none;';
  const rules=fonts.filter(f=>/^custom-[a-z0-9-]{1,80}$/.test(f.id)&&/^data:font\/woff2;base64,[A-Za-z0-9+/=]+$/.test(f.data)).map(f=>`@font-face{font-family:${f.id};src:url(${f.data}) format('woff2');font-weight:100 900;}`).join('');
  if(rules){const style=document.createElement('style');style.textContent=rules;clone.prepend(style);}
  const xml=new XMLSerializer().serializeToString(clone);const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="${WIDTH}" height="${HEIGHT}" viewBox="0 0 ${WIDTH} ${HEIGHT}"><foreignObject width="100%" height="100%">${xml}</foreignObject></svg>`;
  const img=new Image();img.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg);await imageReady(img);const canvas=document.createElement('canvas');canvas.width=WIDTH;canvas.height=HEIGHT;const ctx=canvas.getContext('2d',{alpha:false});ctx.fillStyle='#ffffff';ctx.fillRect(0,0,WIDTH,HEIGHT);ctx.drawImage(img,0,0);return canvas.toDataURL('image/jpeg',.95);
 }finally{wrapper.remove();}
}
async function prepareExportFonts(fonts){if(!document.fonts||typeof FontFace==='undefined')return [];const added=[];try{for(const f of fonts){if(!/^custom-[a-z0-9-]{1,80}$/.test(f.id)||!/^data:font\/woff2;base64,[A-Za-z0-9+/=]+$/.test(f.data))continue;const face=await new FontFace(f.id,`url(${f.data})`).load();document.fonts.add(face);added.push(face);}return added;}catch(e){for(const face of added)document.fonts.delete(face);throw Error('Could not load a custom presentation font.');}}
export async function exportPresentation({deck,format,render,progress}){const images=[];if(!deck.slides.length)throw Error('No slides to export');const faces=await prepareExportFonts(deck.customFonts||[]);try{for(const [i,slide] of deck.slides.entries()){progress?.(i+1,deck.slides.length);await new Promise(resolve=>requestAnimationFrame(()=>resolve()));try{images.push(await captureSlide(render(slide,deck),deck.customFonts||[]));}catch(e){throw Error(`Slide ${i+1}: ${e.message}`);}}return format==='pdf'?makePdf(images):await makePowerPoint(images,deck.title);}finally{for(const face of faces)document.fonts.delete(face);}}
